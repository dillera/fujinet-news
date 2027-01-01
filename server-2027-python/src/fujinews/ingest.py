"""Get new articles from the feeds"""
import asyncio
import re
import time
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

from . import TIME_FORMAT
from .extract import article_text
from .text import one_line

KEEP_DAYS = 30
SKIP_DAYS = 14
USAGE_DAYS = 90
MOST_NEW = 90                   # articles in one run
MOST_OF_FEED = 15
AT_ONCE = 5
TITLE_MOST = 250
CRON_MINUTE = 7                 # as in wrangler.jsonc
SLACK = timedelta(minutes=30)   # a run can be a bit early, or the one before it late
SQL_VALUES = 90                 # D1 takes 100 of them


class FetchError(Exception):
    pass


def utc(moment):
    return moment.astimezone(timezone.utc).strftime(TIME_FORMAT)


def web_address(link):
    """It without the fragment, or "" if it isn't http or https"""
    try:
        parts = urlsplit(link.strip())
    except ValueError:
        return ""
    if parts.scheme not in ("http", "https") or not parts.hostname or parts.username:
        return ""
    return parts._replace(fragment="").geturl()


def when(text, now):
    """RSS and Atom have different kinds of dates. Never later than now."""
    for parse in (parsedate_to_datetime, lambda t: datetime.fromisoformat(t.replace("Z", "+00:00"))):
        try:
            moment = parse(text.strip())
        except (ValueError, TypeError):
            continue
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=timezone.utc)
        return min(moment, now)
    return now


def read_feed(xml, url, now):
    """Its title, and [(link, title, date)], of an RSS or Atom feed"""
    if re.search(r"<!(DOCTYPE|ENTITY)", xml[:5000], re.I):      # those can blow up
        raise FetchError("has a DOCTYPE")
    try:
        root = ElementTree.fromstring(xml.encode() if isinstance(xml, str) else xml)
    except (ElementTree.ParseError, ValueError, LookupError):
        raise FetchError("isn't a feed") from None
    found = []
    called = next((child.text for parent in (root.find("channel"), root) if parent is not None
                   for child in parent if child.tag.rpartition("}")[2] == "title"), "")
    for item in root.iter():
        if item.tag.rpartition("}")[2] not in ("item", "entry"):
            continue
        fields = {}
        for child in item:
            name = child.tag.rpartition("}")[2]
            text = "".join(child.itertext())
            if name == "link" and child.get("href"):
                if child.get("rel", "alternate") != "alternate":
                    continue
                text = child.get("href")
            fields.setdefault(name, text)
        link = web_address(urljoin(url, fields.get("link", "").strip()))
        title = one_line(re.sub(r"<[^>]+>", "", fields.get("title", "")))[:TITLE_MOST]
        date = fields.get("pubDate") or fields.get("published") or fields.get("updated") or \
            fields.get("date") or ""
        if link and title:
            found.append((link, title, when(date, now)))
    found.sort(key=lambda entry: entry[2], reverse=True)
    return one_line(called or "")[:TITLE_MOST], found[:MOST_OF_FEED]


def next_read(feed, now):
    """The run that will read it: there is one in each hour"""
    due = now
    if feed["read_at"]:
        last = datetime.strptime(feed["read_at"], TIME_FORMAT).replace(tzinfo=timezone.utc)
        due = max(now, last + timedelta(hours=feed["hours"]) - SLACK)
    run = due.replace(minute=CRON_MINUTE, second=0, microsecond=0)
    return run if run >= due else run + timedelta(hours=1)


async def known(db, table, columns, links):
    links, rows = list(links), []
    for at in range(0, len(links), SQL_VALUES):
        part = links[at:at + SQL_VALUES]
        rows += await db.all(f"SELECT {columns} FROM {table} WHERE link IN ({', '.join('?' * len(part))})",
                             *part)
    return {row["link"]: row for row in rows}


async def ingest(db, fetch, now=None, most=MOST_NEW, feed=None, everything=False):
    """Read the feeds whose time it is, or all that are on, or the one with this id, and get the articles
    that are new. fetch(url) returns the text."""
    now = now or datetime.now(timezone.utc)
    started = time.monotonic()
    oldest = now - timedelta(days=KEEP_DAYS)
    turn = asyncio.Semaphore(AT_ONCE)

    async def read(row):
        async with turn:
            try:
                return *read_feed(await fetch(row["url"]), row["url"], now), None
            except FetchError as error:
                return "", [], str(error)

    feeds = await db.all("SELECT id, category, url FROM feeds WHERE id = ?", feed) if feed else \
        await db.all("SELECT id, category, url FROM feeds WHERE enabled = 1 AND"
                     " (? OR read_at = '' OR datetime(read_at, '+' || hours || ' hours') <= ?) ORDER BY id",
                     int(everything), utc(now + SLACK))
    results = await asyncio.gather(*map(read, feeds))

    # One from each feed in turn, so that all get some if there are too many
    wanted = {}                 # link -> (title, date, categories, feed)
    for place in range(MOST_OF_FEED):
        for row, (_, entries, _) in zip(feeds, results):
            if place < len(entries) and entries[place][2] >= oldest:
                link, title, date = entries[place]
                wanted.setdefault(link, (title, date, set(), row["id"]))[2].add(row["category"])
    stored = await known(db, "articles", "id, link, pubdate", wanted)
    skipped = await known(db, "skipped", "link", wanted)
    add_category = "INSERT OR IGNORE INTO article_categories (category, pubdate, article_id) "
    await db.batch([(add_category + "VALUES (?, ?, ?)", category, stored[link]["pubdate"],
                     stored[link]["id"])
                    for link, (_, _, categories, _) in wanted.items() if link in stored
                    for category in sorted(categories)])

    async def get(link):
        title, date, categories, feed_id = wanted[link]
        async with turn:
            try:
                text = article_text(await fetch(link))
                reason = "" if text else "no article in it"
            except FetchError as error:
                text, reason = "", str(error)
            if not text:
                await db.batch([("INSERT OR REPLACE INTO skipped (link, at, reason, feed_id)"
                                 " VALUES (?, ?, ?, ?)", link, utc(now), reason, feed_id)])
                return False
            source = urlsplit(link).hostname.removeprefix("www.")
            await db.batch(
                [("INSERT OR IGNORE INTO articles (link, title, source, pubdate, content, feed_id)"
                  " VALUES (?, ?, ?, ?, ?, ?)", link, title, one_line(source), utc(date), text, feed_id)] +
                [(add_category + "SELECT ?, pubdate, id FROM articles WHERE link = ?", category, link)
                 for category in sorted(categories)])
            return True

    new = [link for link in wanted if link not in stored and link not in skipped][:most]
    got = await asyncio.gather(*map(get, new))
    added = sum(got)
    await db.batch(
        [("UPDATE feeds SET read_at = ?, error = ?, failures = failures + 1 WHERE id = ?",
          utc(now), error, row["id"]) if error else
         ("UPDATE feeds SET read_at = ?, worked_at = ?, error = '', failures = 0, title = ?,"
          " entries = ? WHERE id = ?", utc(now), utc(now), title, len(entries), row["id"])
         for row, (title, entries, error) in zip(feeds, results)] +
        [("INSERT INTO runs (at, feeds, added, skipped, seconds) VALUES (?, ?, ?, ?, ?)", utc(now),
          len(feeds), added, len(got) - added, round(time.monotonic() - started))])
    return added, len(got) - added


async def clean_up(db, now=None):
    now = now or datetime.now(timezone.utc)
    old = utc(now - timedelta(days=KEEP_DAYS))
    await db.batch([
        ("DELETE FROM article_categories WHERE article_id IN (SELECT id FROM articles WHERE pubdate < ?)",
         old),
        ("DELETE FROM articles WHERE pubdate < ?", old),
        ("DELETE FROM skipped WHERE at < ?", utc(now - timedelta(days=SKIP_DAYS))),
        ("DELETE FROM usage WHERE day < ?", utc(now - timedelta(days=USAGE_DAYS))[:10]),
        ("DELETE FROM runs WHERE id <= (SELECT MAX(id) FROM runs) - ?", 100),
        ("DELETE FROM sessions WHERE expires < ?", utc(now)),
        ("DELETE FROM login_attempts WHERE at < ?", utc(now - timedelta(days=1)))])
