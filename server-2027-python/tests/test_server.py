#!/usr/bin/env python3
"""python3 tests/test_server.py : all but what needs Cloudflare"""
import asyncio
import hashlib
import unittest
from datetime import datetime, timedelta, timezone

from database import Sqlite
from fujinews import auth, usage
from fujinews.admin import Request, admin
from fujinews.api import answer
from fujinews.extract import article_text
from fujinews.ingest import FetchError, clean_up, ingest, next_read, read_feed, utc, web_address
from fujinews.text import ascii_text, lines

NOW = datetime(2027, 1, 1, 12, tzinfo=timezone.utc)
SITE = "https://news.example"
SALT = "00" * 16
PASSWORD = "correct horse battery"
SECRET = "pbkdf2-sha256$1000$" + SALT + "$" + hashlib.pbkdf2_hmac(
    "sha256", PASSWORD.encode(), bytes.fromhex(SALT), 1000).hex()
STORY = "<article>" + "<p>It was a bright cold day in April, and the clocks were striking 13.</p>" \
    "<p>The second paragraph isn't the same as the first, and it is a little longer.</p>" + \
    "".join(f"<p>Paragraph number {n} has some more of this story in it, as you can see.</p>"
            for n in range(6)) + "</article>"


async def pbkdf2(password, salt, iterations):
    return hashlib.pbkdf2_hmac("sha256", password, salt, iterations)


def feed(*items):
    return "<rss><channel><title>The \u201cFeed\u201d</title>" + "".join(
        f"<item><title>{title}</title><link>{link}</link><pubDate>{date}</pubDate></item>"
        for title, link, date in items) + "</channel></rss>"


class Site:
    """Pages instead of the web"""
    def __init__(self, **pages):
        self.pages, self.asked = pages, []

    async def __call__(self, url):
        self.asked.append(url)
        if url.rpartition("/")[2] not in self.pages:
            raise FetchError("HTTP 404")
        return self.pages[url.rpartition("/")[2]]


class Text(unittest.TestCase):
    def test_ascii(self):
        self.assertEqual(ascii_text("k\u0101k\u0101riki \u2018a\u2019 \u20ac5\u00a0m \U0001f600caf\u00e9\x00\x9b"),
                         "kakariki 'a' EUR 5 m cafe")

    def test_lines(self):
        self.assertEqual(lines("aaa bbb\n\nccccccc d", 5, "\n"), ["aaa", "bbb", "ccccc", "cc d"])

    def test_article(self):
        page = "<nav><p>" + "menu " * 300 + "</p></nav><div class=x-withSidebar>" + STORY + \
            "</div><script>'<p>no</p>'</script><footer><p>Copyright</p></footer>"
        text = article_text(page)
        self.assertTrue(text.startswith("It was a bright cold day in April, and the clocks were "
                                        "striking 13.\n\nThe second"))
        self.assertNotIn("menu", text)
        # In two boxes, with the smaller one first
        text = article_text("<main><div><p>This is how it starts, in a box of its own, before an "
                            "advertisement.</p></div><div>Buy!</div><div>" + STORY + "</div></main>")
        self.assertTrue(text.startswith("This is how it starts"))
        self.assertNotIn("Buy", text)
        self.assertEqual(article_text("<p>HTTP ERROR 406</p>"), "")
        article_text("<p></div></p><li><b><" * 50)          # whatever it is, it must not fail

    def test_addresses(self):
        self.assertEqual(web_address(" https://a.example/x#y "), "https://a.example/x")
        for bad in ("javascript:alert(1)", "file:///etc/passwd", "//a", "https://", "http://[",
                    "https://user:pw@a.example/"):
            self.assertEqual(web_address(bad), "", bad)

    def test_bombs(self):
        with self.assertRaises(FetchError):
            read_feed("<!DOCTYPE x [<!ENTITY a 'aaa'>]><rss>&a;</rss>", SITE, NOW)


class Server(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = Sqlite()

    async def fill(self):
        for category in ("top", "world"):
            await self.db.batch([("INSERT INTO feeds (category, url) VALUES (?, ?)", category,
                                  f"{SITE}/{category}")])
        self.site = Site(top=feed(("One | \u201cquoted\u201d", SITE + "/1", "Fri, 01 Jan 2027 10:00:00 GMT"),
                                  ("Gone", SITE + "/2", "Fri, 01 Jan 2027 09:00:00 GMT"),
                                  ("Old", SITE + "/3", "Fri, 01 Jan 2021 09:00:00 GMT")),
                         world=feed(("One", SITE + "/1", "Fri, 01 Jan 2027 10:00:00 GMT")), **{"1": STORY})
        return await ingest(self.db, self.site, NOW)

    async def ask(self, **query):
        return (await answer(self.db, query)).body.decode("latin-1")

    async def test_ingest(self):
        self.assertEqual(await self.fill(), (1, 1))
        self.assertEqual(await self.ask(t="lf", c="top"),
                         '1/1\n1|2027-01-01 10:00:00|One | "quoted"\n')
        self.assertTrue((await self.ask(t="lf", c="world")).startswith("1/1\n1|"))
        self.assertEqual(await ingest(self.db, self.site, NOW, everything=True), (0, 0))        # not again
        self.assertEqual(self.site.asked.count(SITE + "/1"), 1)
        self.assertEqual(self.site.asked.count(SITE + "/2"), 1)
        self.assertNotIn(SITE + "/3", self.site.asked)
        text = await self.ask(t="cr", a="1", ps="2400x1")
        self.assertIn("1/1\rIt was", text)
        self.assertIn(" 13.\n\nThe", text)
        await clean_up(self.db, NOW + timedelta(days=31))
        self.assertEqual(await self.ask(t="lf", c="top"), "ERROR: page 1 of 0 out of range\n")

    async def test_how_often(self):
        await self.fill()
        await self.db.batch([("UPDATE feeds SET hours = 48 WHERE id = 2",),
                             ("INSERT INTO feeds (category, url) VALUES ('top', ?)", SITE + "/gone"),
                             ("INSERT INTO feeds (category, url, enabled) VALUES ('top', ?, 0)", SITE + "/off")])
        start = NOW.replace(minute=7)
        said = []
        for hour in range(1, 100):
            self.site.asked.clear()
            now = start + timedelta(hours=hour, seconds=hour % 3 * 20 - 20)     # not quite on time
            said += [feed["id"] for feed in await self.db.all("SELECT * FROM feeds WHERE enabled = 1")
                     if abs(next_read(feed, now - timedelta(minutes=5)) - now) < timedelta(minutes=2)
                     and feed["id"] == 2]
            await ingest(self.db, self.site, now)
            self.assertIn(SITE + "/top", self.site.asked)
            self.assertEqual(SITE + "/world" in self.site.asked, hour in (48, 96), hour)
            self.assertEqual(SITE + "/gone" in self.site.asked, True)
            self.assertNotIn(SITE + "/off", self.site.asked)
        self.assertEqual(said, [2, 2])
        top, world, gone, off = await self.db.all("SELECT * FROM feeds ORDER BY id")
        self.assertEqual((top["title"], top["entries"], top["failures"]), ('The "Feed"', 3, 0))
        self.assertEqual((gone["failures"], gone["error"], gone["worked_at"]), (99, "HTTP 404", ""))
        self.assertEqual(world["read_at"], utc(start + timedelta(hours=96, seconds=-20)))
        self.assertEqual(off["read_at"], "")

    async def test_odd_questions(self):
        await self.fill()
        for query in ({"a": "0' UNION SELECT 1,2,3,4 --"}, {"a": "1;DROP TABLE articles"}, {"a": "\u0661"}):
            self.assertEqual(await self.ask(t="lf", **query), "ERROR: Article not found\n")
        for size in ("39", "39x0", "0x22", "x", "9" * 50 + "x1", "-1x5"):
            self.assertIn("It was", await self.ask(t="lf", a="1", ps=size))
        for limit in ("0", "-1", "abc", "9" * 99):
            self.assertIn("One", await self.ask(t="lf", l=limit))
        self.assertNotIn("<", await self.ask(t="lf", c="<script>alert(1)</script>"))
        self.assertNotIn("<", await self.ask(t="lf", a="1", p="<b>"))
        self.assertIn("ERROR", await self.ask(t="lf", p="9" * 400))

    async def go(self, method, path, body="", cookie="", origin=SITE, address="192.0.2.1", now=NOW,
                 secret=SECRET, site=SITE):
        return await admin(self.db, Request(method, site + path, {
            "origin": origin, "cookie": cookie, "cf-connecting-ip": address}, body),
            secret, pbkdf2, Site(), now)

    async def log_in(self):
        reply = await self.go("POST", "/admin/login", "password=" + PASSWORD.replace(" ", "+"))
        self.assertEqual(reply.status, 303)
        cookie = reply.headers["Set-Cookie"]
        for part in ("__Host-", "HttpOnly", "Secure", "SameSite=Strict"):
            self.assertIn(part, cookie)
        cookie = cookie.partition(";")[0]
        session = await auth.session(self.db, SECRET, cookie.partition("=")[2], NOW)
        return cookie, session["csrf"]

    async def test_login(self):
        self.assertIn("Password", (await self.go("GET", "/admin")).body)
        cookie, _ = await self.log_in()
        page = await self.go("GET", "/admin", cookie=cookie)
        self.assertIn("Log out", page.body)
        self.assertIn("default-src 'none'", page.headers["Content-Security-Policy"])
        self.assertNotIn(cookie.partition("=")[2], str(await self.db.all("SELECT * FROM sessions")))
        for other in ({"now": NOW + timedelta(hours=13)}, {"cookie": "__Host-fujinews=x"},
                      {"secret": SECRET[:-1] + ("0" if SECRET[-1] != "0" else "1")}):
            self.assertNotIn("Log out", (await self.go("GET", "/admin", **{"cookie": cookie, **other})).body)

    async def test_no_login(self):
        self.assertEqual((await self.go("GET", "/admin", secret="")).status, 503)
        self.assertEqual((await self.go("GET", "/admin", site="http://news.example")).status, 403)
        for path in ("feeds/add", "feeds/remove", "feeds/read", "feeds/all", "feeds/hours", "feeds/switch",
                     "articles/remove", "logout"):
            reply = await self.go("POST", "/admin/" + path, "id=1&category=top&url=https://x.example/")
            self.assertEqual(reply.headers["Location"], "/admin")
        self.assertEqual(await self.db.all("SELECT * FROM feeds"), [])

    async def test_guessing(self):
        replies = [await self.go("POST", "/admin/login", f"password={n}") for n in range(7)]
        self.assertEqual([r.status for r in replies], [403] * 5 + [429] * 2)
        right = "password=" + PASSWORD.replace(" ", "+")
        self.assertEqual((await self.go("POST", "/admin/login", right)).status, 429)
        self.assertEqual((await self.go("POST", "/admin/login", right, address="192.0.2.9")).status, 303)
        self.assertEqual((await self.go("POST", "/admin/login", right,
                                        now=NOW + timedelta(minutes=16))).status, 303)
        self.assertEqual(auth.who("2001:db8::1"), auth.who("2001:db8::ffff:2"))

    async def test_stats(self):
        usage.key = None
        async def seen(address, size, now=NOW, agent="", **query):
            await usage.record(self.db, query, address, "US", agent, size, now)
        await seen("192.0.2.1", 1000, NOW - timedelta(days=3), m="atari-1.2")
        await seen("192.0.2.1", 500, NOW - timedelta(hours=1), m="atari-1.5")
        await seen("192.0.2.1", 700, m="atari-1.5", a="1")
        await seen("192.0.2.1", 50, m="c64-1.5")
        await seen("2001:db8::1", 30, agent="<b>bot\x00", m="<script>-1")
        rows = await self.db.all("SELECT * FROM usage ORDER BY day, platform")
        self.assertEqual([(r["platform"], r["version"], r["lists"], r["articles"], r["bytes"]) for r in rows],
                         [("atari", "1.2", 1, 0, 1000), ("", "", 1, 0, 30), ("atari", "1.5", 1, 1, 1200),
                          ("c64", "1.5", 1, 0, 50)])
        self.assertNotIn("192.0.2.1", str(rows))
        self.assertEqual(len({r["client"] for r in rows}), 2)

        self.assertIn("name=to value='/stats'", (await self.go("GET", "/stats")).body)
        self.assertNotIn("CoCo", (await self.go("GET", "/stats")).body)
        reply = await self.go("POST", "/admin/login", "to=/stats&password=" + PASSWORD.replace(" ", "+"))
        self.assertEqual(reply.headers["Location"], "/stats")
        bad = await self.go("POST", "/admin/login", "to=//evil.example&password=" + PASSWORD.replace(" ", "+"))
        self.assertEqual(bad.headers["Location"], "/admin")
        cookie = reply.headers["Set-Cookie"].partition(";")[0]
        page = (await self.go("GET", "/stats", cookie=cookie)).body
        for part in ("<dt>Active now<dd>3<", "<dt>Clients in 7 days<dd>3<", "<dt>Downloaded<dd>2.3 KB<",
                     "<td>Atari<td>1<td>2<td>1<td>2.2 KB", "&lt;b&gt;bot<", "<td>Atari<td>1.5<td>US<td>"):
            self.assertIn(part, page)
        self.assertIn("<dt>Downloaded<dd>1.3 KB<", (await self.go("GET", "/stats?days=1", cookie=cookie)).body)
        for days in ("x", "-1", "9999999999"):
            self.assertEqual((await self.go("GET", "/stats?days=" + days, cookie=cookie)).status, 200)
        await clean_up(self.db, NOW + timedelta(days=88))
        self.assertEqual(len(await self.db.all("SELECT * FROM usage")), 3)

    async def test_changes(self):
        cookie, csrf = await self.log_in()
        add = "category=top&url=https://x.example/%3Cb%3E&csrf="
        self.assertEqual((await self.go("POST", "/admin/feeds/add", add + csrf, cookie,
                                        origin="https://evil.example")).status, 403)
        self.assertEqual((await self.go("POST", "/admin/feeds/add", add + "x", cookie)).status, 403)
        self.assertEqual((await self.go("POST", "/admin/feeds/add", add + csrf, cookie)).status, 303)
        self.assertEqual(len(await self.db.all("SELECT * FROM feeds")), 1)
        self.assertNotIn("<b>", (await self.go("GET", "/admin", cookie=cookie)).body)
        bad = await self.go("POST", "/admin/feeds/add", "category=top&url=javascript:x&csrf=" + csrf, cookie)
        self.assertIn("bad", bad.headers["Location"])
        for hours, saved in (("0", 1), ("49", 1), ("-5", 1), ("x", 1), ("48", 48), ("1", 1), ("12", 12)):
            await self.go("POST", "/admin/feeds/hours", f"id=1&hours={hours}&csrf={csrf}", cookie)
            self.assertEqual((await self.db.all("SELECT hours FROM feeds"))[0]["hours"], saved, hours)
        for enabled in (0, 1):
            await self.go("POST", "/admin/feeds/switch", "id=1&csrf=" + csrf, cookie)
            self.assertEqual((await self.db.all("SELECT enabled FROM feeds"))[0]["enabled"], enabled)
            self.assertIn("Disable" if enabled else "Enable",
                          (await self.go("GET", "/admin", cookie=cookie)).body)
        await self.go("POST", "/admin/feeds/remove", "id=1&csrf=" + csrf, cookie)
        self.assertEqual(await self.db.all("SELECT * FROM feeds"), [])
        await self.fill()
        self.assertEqual((await self.go("GET", "/admin/feed?id=2")).headers["Location"], "/admin")
        page = (await self.go("GET", "/admin/feed?id=2", cookie=cookie)).body
        for part in ("The &quot;Feed&quot;", "One | &quot;quoted&quot;", "HTTP 404"):
            self.assertIn(part, page)
        self.assertEqual((await self.go("GET", "/admin/feed?id=x", cookie=cookie)).status, 404)
        await self.go("POST", "/admin/articles/remove", "id=1&csrf=" + csrf, cookie)
        self.assertEqual(await ingest(self.db, self.site, NOW, everything=True), (0, 0))        # it stays away
        await self.go("POST", "/admin/logout", "csrf=" + csrf, cookie)
        self.assertNotIn("Log out", (await self.go("GET", "/admin", cookie=cookie)).body)


if __name__ == "__main__":
    unittest.main()
