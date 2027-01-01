"""/stats, and the pages under /admin: what is there, which feeds to read and how often, and removing articles"""
import hmac
from datetime import datetime, timedelta, timezone
from html import escape
from http.cookies import CookieError, SimpleCookie
from urllib.parse import parse_qs, urlsplit

from . import CATEGORIES, TIME_FORMAT, Reply, auth
from .ingest import KEEP_DAYS, SKIP_DAYS, USAGE_DAYS, ingest, next_read, utc, web_address
from .usage import PLATFORMS

MOST_FORM = 10_000
MOST_BY_HAND = 15
LEAST_HOURS, MOST_HOURS = 1, 48
ACTIVE_MINUTES = 15
PERIODS = (1, 7, 30, USAGE_DAYS)
MOST_CLIENTS = 200

STYLE = """
:root { color-scheme: light dark; --line: #8884; --soft: #70707a; --good: #1a7f37; --bad: #c62828 }
body { font: 15px/1.45 system-ui, sans-serif; max-width: 78rem; margin: 2rem auto; padding: 0 1rem;
  color: #1b1b1f; background: #fff }
h1 { font-size: 1.5rem; margin: 0 } h2 { font-size: 1.15rem; margin: 2.5rem 0 .5rem }
small { color: var(--soft); font-size: .85em; overflow-wrap: anywhere }
.wide { overflow-x: auto }
table { border-collapse: collapse; width: 100% }
th, td { text-align: left; padding: .4rem .9rem .4rem 0; border-bottom: 1px solid var(--line);
  vertical-align: top; font-variant-numeric: tabular-nums }
th { font-weight: 600; color: var(--soft); white-space: nowrap }
.feeds td:nth-child(n+3) { white-space: nowrap }
.feeds td:first-child { min-width: 16rem }
form { display: inline } input, select, button { font: inherit; padding: .2rem .6rem }
input[type=url] { width: 24rem; max-width: 100% } input[type=number] { width: 3.2rem; padding-right: .1rem }
meter { width: 12rem }
.tiles { display: grid; grid-template-columns: repeat(auto-fit, minmax(12rem, 1fr)); gap: .8rem }
.tiles div { border: 1px solid var(--line); border-radius: .5rem; padding: .7rem .9rem }
.tiles dt { color: var(--soft) } .tiles dd { margin: 0; font-size: 1.5rem }
.tiles small { display: block; font-size: .85rem }
.good { color: var(--good) } .bad { color: var(--bad) } .off { color: var(--soft) }
.note { padding: .6rem 1rem; border-left: 4px solid #2b5fd9; background: #2b5fd91a }
.bar { display: flex; justify-content: space-between; align-items: end }
@media (prefers-color-scheme: dark) { :root { --soft: #a0a0aa; --good: #5fd17a; --bad: #ff8a80 }
  body { color: #e8e8ec; background: #17171a } a { color: #8ab0ff } }
"""

HEADERS = {
    "Content-Type": "text/html; charset=UTF-8",
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; style-src 'self'; form-action 'self'; "
                               "base-uri 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "X-Robots-Tag": "noindex",
}


def page(title, body, status=200, headers=None):
    return Reply(f"<!DOCTYPE html><html lang=en><meta charset=UTF-8><title>{escape(title)}</title>"
                 "<meta name=viewport content='width=device-width'>"
                 f"<link rel=stylesheet href='/admin/style.css'>{body}</html>",
                 status, {**HEADERS, **(headers or {})})


class Request:
    """What entry.py has to give"""
    def __init__(self, method, url, headers, body=""):
        self.method, self.headers, self.body = method, headers, body
        self.parts = urlsplit(url)

    def same_site(self):
        """A form on another site can't send ours: browsers say where it was"""
        return self.headers.get("origin") == f"{self.parts.scheme}://{self.parts.netloc}"

    def is_local(self):
        return self.parts.scheme == "http" and self.parts.hostname in ("localhost", "127.0.0.1")


def cookie_name(request):
    return "fujinews" if request.is_local() else "__Host-fujinews"


def cookie(request, value, seconds):
    return (f"{cookie_name(request)}={value}; Path=/; HttpOnly; SameSite=Strict; Max-Age={seconds}" +
            ("" if request.is_local() else "; Secure"))


def go(where, **headers):
    return Reply("", 303, {**HEADERS, "Location": where, **headers})


def login_page(message="", status=200, to="/admin"):
    return page("FujiNet News admin", "<h1>FujiNet News admin</h1>" +
                (f"<p class=note>{escape(message)}</p>" if message else "") +
                f"<form method=post action='/admin/login'><input type=hidden name=to value='{to}'><p><label>Password <input type=password "
                "name=password autocomplete=current-password required autofocus></label> "
                "<button>Log in</button></form>", status)


async def admin(db, request, secret, pbkdf2, fetch, now=None):
    now = now or datetime.now(timezone.utc)
    path = request.parts.path.rstrip("/")
    if path == "/admin/style.css":
        return Reply(STYLE, 200, {**HEADERS, "Content-Type": "text/css"})
    if not request.is_local() and request.parts.scheme != "https":
        return page("FujiNet News admin", "<p>Only over https.", 403)
    if not auth.stored_hash(secret):
        return page("FujiNet News admin", "<p>There is no admin password yet: run ./deploy.sh password", 503)
    if request.method not in ("GET", "HEAD", "POST"):
        return page("FujiNet News admin", "<p>Not allowed", 405)

    form = {}
    if request.method == "POST":
        if not request.same_site():
            return page("FujiNet News admin", "<p>This form came from another site.", 403)
        if len(request.body) > MOST_FORM:
            return page("FujiNet News admin", "<p>Too long", 413)
        form = {name: values[0] for name, values in parse_qs(request.body).items()}

    if path == "/admin/login" and request.method == "POST":
        token, problem = await auth.log_in(db, pbkdf2, secret, form.get("password", ""),
                                           request.headers.get("cf-connecting-ip", ""), now)
        to = "/stats" if form.get("to") == "/stats" else "/admin"
        if problem:
            return login_page(problem, 429 if problem.startswith("Too many") else 403, to)
        return go(to, **{"Set-Cookie": cookie(request, token, auth.SESSION_HOURS * 3600)})

    try:
        cookies = SimpleCookie(request.headers.get("cookie", ""))
    except CookieError:
        cookies = {}
    name = cookie_name(request)
    session = await auth.session(db, secret, cookies[name].value if name in cookies else "", now)
    if not session:
        return login_page(to="/stats" if path == "/stats" else "/admin") \
            if path in ("/admin", "/admin/login", "/stats") and request.method != "POST" else go("/admin")
    if request.method != "POST":
        show = {"/admin": overview, "/admin/feed": feed_page, "/stats": stats_page}.get(path)
        return await show(db, session, parse_qs(request.parts.query), now) if show else \
            page("FujiNet News admin", "<p>There is no such page. <a href='/admin'>Back</a>", 404)
    if not hmac.compare_digest(form.get("csrf", "").encode(), session["csrf"].encode()):
        return page("FujiNet News admin", "<p>That form is out of date. <a href='/admin'>Back</a>", 403)
    return await change(db, request, session, path, form, fetch, now)


def form_number(text):
    return int(text) if text.isascii() and text.isdigit() and len(text) < 16 else 0


async def change(db, request, session, path, form, fetch, now):
    number = form_number(form.get("id", ""))
    if path == "/admin/logout":
        await auth.log_out(db, session)
        return go("/admin", **{"Set-Cookie": cookie(request, "", 0)})
    if path == "/admin/feeds/add":
        url = web_address(form.get("url", "")[:500])
        if not url or form.get("category") not in CATEGORIES:
            return go("/admin?said=bad")
        await db.batch([("INSERT OR IGNORE INTO feeds (category, url) VALUES (?, ?)",
                         form["category"], url)])
        return go("/admin?said=saved")
    if path == "/admin/feeds/switch":
        await db.batch([("UPDATE feeds SET enabled = 1 - enabled WHERE id = ?", number)])
        return go("/admin?said=saved")
    if path == "/admin/feeds/hours":
        hours = form_number(form.get("hours", ""))
        if not LEAST_HOURS <= hours <= MOST_HOURS:
            return go("/admin?said=hours")
        await db.batch([("UPDATE feeds SET hours = ? WHERE id = ?", hours, number)])
        return go("/admin?said=saved")
    if path == "/admin/feeds/remove":
        await db.batch([("DELETE FROM feeds WHERE id = ?", number)])
        return go("/admin?said=saved")
    if path == "/admin/feeds/read" and number:
        await ingest(db, fetch, now, MOST_BY_HAND, number)
        return go("/admin?said=read")
    if path == "/admin/feeds/all":
        await ingest(db, fetch, now, everything=True)
        return go("/admin?said=read")
    if path == "/admin/articles/remove":
        # Remember the link, or the next run would bring it back
        await db.batch([
            ("INSERT OR REPLACE INTO skipped (link, at, reason, feed_id)"
             " SELECT link, '9999-12-31 00:00:00', 'removed by hand', feed_id FROM articles WHERE id = ?", number),
            ("DELETE FROM article_categories WHERE article_id = ?", number),
            ("DELETE FROM articles WHERE id = ?", number)])
        return go("/admin?said=saved")
    return page("FujiNet News admin", "<p>There is no such page. <a href='/admin'>Back</a>", 404)


SAID = {"saved": "Saved.", "read": "Done: see the result below.",
        "bad": "That needs a category, and an address that starts with https:// or http://",
        "hours": f"A feed can be read every {LEAST_HOURS} to {MOST_HOURS} hours."}


def ago(text, now):
    """How long it is, from now, to a time of the database or of Python"""
    if not text:
        return "never"
    moment = datetime.strptime(text, TIME_FORMAT).replace(tzinfo=timezone.utc) \
        if isinstance(text, str) else text
    minutes = round((now - moment).total_seconds() / 60)
    size = abs(minutes)
    long = f"{size} min" if size < 60 else f"{round(size / 60)} h" if size < 48 * 60 else \
        f"{round(size / 1440)} days"
    words = f"{long} ago" if minutes > 0 else f"in {long}" if minutes < 0 else "now"
    return f"<time title='{moment:%Y-%m-%d %H:%M} UTC'>{words}</time>"


def count(number, word=""):
    return f"{number:,}" + (f" {word}{'' if number == 1 else 's'}" if word else "")


def table(names, rows, kind=""):
    return (f"<div class=wide><table class='{kind}'><thead><tr>" +
            "".join(f"<th>{name}" for name in names) + "<tbody>" +
            "".join("<tr>" + "".join(f"<td>{cell}" for cell in row) for row in rows) + "</table></div>")


def tiles(all_of_them):
    return "<dl class=tiles>" + "".join(f"<div><dt>{name}<dd>{value}<small>{more}</small></div>"
                                        for name, value, more in all_of_them) + "</dl>"


def meter(value, most):
    return f"<meter max={max(most, 1)} value={value}></meter>"


def size(number):
    for unit in ("bytes", "KB", "MB"):
        if number < 1000:
            break
        number /= 1000
    else:
        unit = "GB"
    return f"{number} {unit}" if isinstance(number, int) else f"{number:.1f} {unit}"


def button(session, action, label, number="", inside=""):
    return (f"<form method=post action='/admin/{action}'><input type=hidden name=csrf "
            f"value='{escape(session['csrf'])}'><input type=hidden name=id value='{number}'>"
            f"{inside}<button>{label}</button></form>")


def article_table(session, articles):
    return table(["Date (UTC)", "Title", "Size", ""],
                 [(a["pubdate"], f"<a href='{escape(a['link'])}' rel=noreferrer>{escape(a['title'])}</a><br>"
                   f"<small>{escape(a['source'])}</small>", count(a["size"]),
                   button(session, "articles/remove", "Remove", a["id"])) for a in articles])


def feed_state(feed):
    if not feed["enabled"]:
        return "<b class=off>Off</b>"
    if not feed["read_at"]:
        return "<b class=off>Not read yet</b>"
    if feed["failures"]:
        return f"<b class=bad>Fails</b> {count(feed['failures'], 'time')}<br><small>" \
            f"{escape(feed['error'])}</small>"
    return f"<b class=good>Works</b><br><small>{count(feed['entries'], 'entry').replace('entrys', 'entries')}" \
        "</small>"


def feed_controls(session, feed):
    hours = (f"<label>every <input type=number name=hours min={LEAST_HOURS} max={MOST_HOURS} "
             f"value={feed['hours']} required> h</label> ")
    return (button(session, "feeds/hours", "Set", feed["id"], hours),
            button(session, "feeds/switch", "Disable" if feed["enabled"] else "Enable", feed["id"]) + " " +
            button(session, "feeds/read", "Read now", feed["id"]))


FEEDS = ("SELECT f.*, (SELECT COUNT(*) FROM articles WHERE feed_id = f.id) AS articles,"
         " (SELECT MAX(pubdate) FROM articles WHERE feed_id = f.id) AS newest,"
         " (SELECT COUNT(*) FROM skipped WHERE feed_id = f.id) AS skipped FROM feeds f")
ARTICLES = "SELECT a.id, a.pubdate, a.source, a.title, a.link, LENGTH(a.content) AS size FROM "


async def overview(db, session, query, now):
    category = query.get("c", ["top"])[0]
    category = category if category in CATEGORIES else "top"
    tables = ("articles", "article_categories", "feeds", "skipped", "runs", "usage", "sessions",
              "login_attempts")
    rows = (await db.all("SELECT " + ", ".join(f"(SELECT COUNT(*) FROM {name}) AS {name}"
                                               for name in tables)))[0]
    span = (await db.all("SELECT MIN(pubdate) AS oldest, MAX(pubdate) AS newest,"
                         " COALESCE(SUM(pubdate > ?), 0) AS day, COALESCE(SUM(pubdate > ?), 0) AS week"
                         " FROM articles", utc(now - timedelta(days=1)), utc(now - timedelta(days=7))))[0]
    counts = {row["category"]: row for row in await db.all(
        "SELECT category, COUNT(*) AS n, MAX(pubdate) AS newest FROM article_categories GROUP BY category")}
    most = max([row["n"] for row in counts.values()], default=1)
    feeds = await db.all(FEEDS + " ORDER BY f.category, f.url")
    runs = await db.all("SELECT * FROM runs ORDER BY id DESC LIMIT 12")
    articles = await db.all(
        ARTICLES + "article_categories c JOIN articles a ON a.id = c.article_id"
        " WHERE c.category = ? ORDER BY c.pubdate DESC LIMIT 30", category)
    on = [feed for feed in feeds if feed["enabled"]]
    bad = sum(1 for feed in on if feed["failures"])
    said = SAID.get(query.get("said", [""])[0])
    body = (
        f"<div class=bar><h1>FujiNet News admin</h1><div><a href='/stats'>Stats</a> "
        f"{button(session, 'logout', 'Log out')}</div></div>" +
        (f"<p class=note>{said}</p>" if said else "") +
        tiles((
            ("Articles", count(rows["articles"]), f"{count(span['day'])} of the last day, "
                                                  f"{count(span['week'])} of the last week"),
            ("Newest", ago(span["newest"], now), f"oldest: {ago(span['oldest'], now)}"),
            ("Feeds on", f"{len(on)} of {len(feeds)}", f"{bad} of them {'fails' if bad == 1 else 'fail'}"),
            ("Last run", ago(runs[0]["at"] if runs else "", now),
             f"{count(runs[0]['added'])} new" if runs else ""),
            ("Database", f"{await db.size() / 1e6:.1f} MB", f"{count(sum(rows.values()))} rows"))) +
        f"<div class=bar><h2>Feeds</h2>{button(session, 'feeds/all', 'Read all that are on now')}</div>" +
        table(["Feed", "State", "Last read", "Next", "Articles", "Newest", "Frequency", ""],
              [(f"<small>{feed['category']}</small><br><a href='/admin/feed?id={feed['id']}'>"
                f"{escape(feed['title'] or feed['url'])}</a><br><small>{escape(feed['url'])}</small>",
                feed_state(feed), ago(feed["read_at"], now),
                ago(next_read(feed, now), now) if feed["enabled"] else "",
                count(feed["articles"]), ago(feed["newest"], now) if feed["newest"] else "",
                *feed_controls(session, feed)) for feed in feeds], "feeds") +
        "<p><form method=post action='/admin/feeds/add'><input type=hidden name=csrf "
        f"value='{escape(session['csrf'])}'><select name=category aria-label=Category>" +
        "".join(f"<option>{name}" for name in CATEGORIES) +
        "</select> <input type=url name=url placeholder='https://... (RSS or Atom)' "
        "aria-label=Address required> <button>Add a feed</button></form>" +
        "<h2>Categories</h2>" +
        table(["Category", "Articles", "", "Newest"],
              [(f"<a href='/admin?c={name}#articles'>{name}</a>", count(counts.get(name, {}).get("n", 0)),
                meter(counts.get(name, {}).get("n", 0), most),
                ago(counts.get(name, {}).get("newest"), now)) for name in CATEGORIES]) +
        "<h2>Tables of the database</h2>" +
        table(["Table", "Rows", "What is in it"],
              [(name, count(rows[name]), WHAT[name]) for name in tables]) +
        "<h2>Last runs</h2>" +
        table(["Started", "Feeds read", "New articles", "Pages without one", "Seconds"],
              [(ago(r["at"], now), r["feeds"], r["added"], r["skipped"], r["seconds"]) for r in runs]) +
        f"<h2 id=articles>Newest in {category}</h2>" + article_table(session, articles))
    return page("FujiNet News admin", body)


WHAT = {
    "articles": f"the news, for {KEEP_DAYS} days",
    "article_categories": "which article is in which category",
    "feeds": "the list above",
    "skipped": f"pages without an article, not tried again for {SKIP_DAYS} days",
    "runs": "the last 100 times that feeds were read",
    "usage": f"what /stats shows, for {USAGE_DAYS} days",
    "sessions": "who is logged in here",
    "login_attempts": "wrong passwords of the last day"}


async def feed_page(db, session, query, now):
    number = form_number(query.get("id", [""])[0])
    found = await db.all(FEEDS + " WHERE f.id = ?", number)
    if not found:
        return page("FujiNet News admin", "<p>There is no such feed. <a href='/admin'>Back</a>", 404)
    feed = found[0]
    articles = await db.all(ARTICLES + "articles a WHERE a.feed_id = ? ORDER BY a.pubdate DESC LIMIT 30",
                            number)
    skipped = await db.all("SELECT link, at, reason FROM skipped WHERE feed_id = ? ORDER BY at DESC LIMIT 30",
                           number)
    name = escape(feed["title"] or feed["url"])
    body = (
        f"<p><a href='/admin'>All feeds</a><h1>{name}</h1>" +
        table(["", ""], [
            ("Address", f"<a href='{escape(feed['url'])}' rel=noreferrer>{escape(feed['url'])}</a>"),
            ("Category", feed["category"]),
            ("State", feed_state(feed)),
            ("Last read", ago(feed["read_at"], now)),
            ("Last time it worked", ago(feed["worked_at"], now)),
            ("Next", ago(next_read(feed, now), now) if feed["enabled"] else "not while it is off"),
            ("Articles from it", count(feed["articles"])),
            ("Pages without an article", count(feed["skipped"]))]) +
        "<p>" + " ".join(feed_controls(session, feed)) + " " +
        button(session, "feeds/remove", "Remove this feed", number) +
        "<h2>Newest articles</h2><p>One that is in more feeds counts for the first that had it.</p>" +
        article_table(session, articles) +
        "<h2>Pages without an article</h2>" +
        table(["Tried", "Page", "Why"],
              [(ago(s["at"], now) if s["at"] < "9999" else "", f"<a href='{escape(s['link'])}' rel=noreferrer>"
                f"{escape(s['link'])}</a>", escape(s["reason"])) for s in skipped]))
    return page("FujiNet News admin", body)


async def stats_page(db, session, query, now):
    days = form_number(query.get("days", ["7"])[0])
    days = days if days in PERIODS else 7
    since = utc(now - timedelta(days=days - 1))[:10]
    today = utc(now)[:10]
    # One that says what it is and one that doesn't can have the same address: those are two
    sums = ("COUNT(DISTINCT client || platform) AS clients, COALESCE(SUM(lists), 0) AS lists,"
            " COALESCE(SUM(articles), 0) AS articles, COALESCE(SUM(bytes), 0) AS bytes")
    active = (await db.all("SELECT COUNT(DISTINCT client || platform) AS n FROM usage WHERE last_at > ?",
                           utc(now - timedelta(minutes=ACTIVE_MINUTES))))[0]["n"]
    whole = (await db.all(f"SELECT {sums} FROM usage WHERE day >= ?", since))[0]
    this_day = (await db.all(f"SELECT {sums} FROM usage WHERE day = ?", today))[0]
    platforms = await db.all(f"SELECT platform, {sums}, MAX(last_at) AS last_at FROM usage WHERE day >= ?"
                             " GROUP BY platform ORDER BY bytes DESC", since)
    by_day = {row["day"]: row for row in await db.all(
        f"SELECT day, {sums} FROM usage WHERE day >= ? GROUP BY day", since)}
    # What can change is of the last day: a day takes 10 characters
    clients = await db.all(
        "SELECT client, platform, SUBSTR(MAX(day || version), 11) AS version,"
        " SUBSTR(MAX(day || country), 11) AS country, SUBSTR(MAX(day || agent), 11) AS agent,"
        " SUM(lists) AS lists, SUM(articles) AS articles,"
        " SUM(bytes) AS bytes, MIN(first_at) AS first_at, MAX(last_at) AS last_at FROM usage WHERE day >= ?"
        " GROUP BY client, platform ORDER BY last_at DESC LIMIT ?", since, MOST_CLIENTS)

    def name(platform):
        return PLATFORMS.get(platform, "<span class=off>Unknown</span>")

    nothing = {"clients": 0, "lists": 0, "articles": 0, "bytes": 0}
    dates = [utc(now - timedelta(days=back))[:10] for back in range(days)]
    most_bytes = max([row["bytes"] for row in platforms], default=0)
    most_of_day = max([row["bytes"] for row in by_day.values()], default=0)
    body = (
        "<div class=bar><h1>FujiNet News stats</h1><div><a href='/admin'>Admin</a> " +
        button(session, "logout", "Log out") + "</div></div>" +
        "<p>" + " &middot; ".join(
            f"<b>{'Today' if period == 1 else f'{period} days'}</b>" if period == days else
            f"<a href='/stats?days={period}'>{'Today' if period == 1 else f'{period} days'}</a>"
            for period in PERIODS) +
        tiles((
            ("Active now", count(active), f"in the last {ACTIVE_MINUTES} minutes"),
            ("Clients today", count(this_day["clients"]), size(this_day["bytes"]) + " downloaded"),
            (f"Clients in {count(days, 'day')}", count(whole["clients"]), "different ones"),
            ("Downloaded", size(whole["bytes"]), f"in {count(days, 'day')}"),
            ("Requests", count(whole["lists"] + whole["articles"]),
             f"{count(whole['lists'])} of lists, {count(whole['articles'])} of articles"))) +
        "<h2>Platforms</h2>" +
        table(["Platform", "Clients", "Lists", "Articles", "Downloaded", "", "Last seen"],
              [(name(p["platform"]), count(p["clients"]), count(p["lists"]), count(p["articles"]),
                size(p["bytes"]), meter(p["bytes"], most_bytes), ago(p["last_at"], now))
               for p in platforms]) +
        "<h2>Days (UTC)</h2>" +
        table(["Day", "Clients", "Lists", "Articles", "Downloaded", ""],
              [(day, count(row["clients"]), count(row["lists"]), count(row["articles"]), size(row["bytes"]),
                meter(row["bytes"], most_of_day)) for day in dates for row in [by_day.get(day, nothing)]]) +
        "<h2>Clients</h2><p>A client is an internet address and a platform: two of the same kind in one "
        "house count as one. The address itself isn't stored, only a code made from it. Articles are the "
        f"pages or parts that were asked for. The last {MOST_CLIENTS} are here." +
        table(["Client", "Platform", "Version", "Country", "First seen", "Last seen", "Lists", "Articles",
               "Downloaded"],
              [(f"<code>{escape(c['client'])}</code>",
                name(c["platform"]) + ("" if c["platform"] else f"<br><small>{escape(c['agent'])}</small>"),
                escape(c["version"]), escape(c["country"]), ago(c["first_at"], now), ago(c["last_at"], now),
                count(c["lists"]), count(c["articles"]), size(c["bytes"])) for c in clients]))
    return page("FujiNet News stats", body)
