"""Count what the clients ask for: see /stats"""
import hashlib
import hmac
import re

from .auth import who
from .ingest import utc

MOST_AGENT = 80
# What a client can call itself, in m=NAME-VERSION. See clients/src/server.h.
PLATFORMS = {
    "atari": "Atari", "apple2": "Apple II", "c64": "C64", "coco3": "CoCo 3", "coco2": "CoCo 1/2, 64K",
    "coco32k": "CoCo 1/2, 32K", "coco": "CoCo, text", "c16": "C16", "vic20": "VIC-20", "adam": "ADAM",
    "msdos": "MS-DOS", "intv": "Intellivision", "astrocade": "Astrocade"}

key = None          # the same as long as this program runs


def platform_of(query):
    """Its name and version, or two times "" """
    found = re.fullmatch(r"([a-z0-9]{1,10})-([0-9.]{1,6})", query.get("m", ""))
    return (found[1], found[2]) if found and found[1] in PLATFORMS else ("", "")


async def record(db, query, address, country, agent, size, now):
    global key
    if key is None:
        key = (await db.all("SELECT value FROM settings WHERE name = 'usage_key'"))[0]["value"]
    client = hmac.new(key.encode(), who(address).encode(), hashlib.sha256).hexdigest()[:10]
    platform, version = platform_of(query)
    country = country if re.fullmatch("[A-Z0-9]{2}", country) else ""
    agent = re.sub(r"[^ -~]", "", agent)[:MOST_AGENT]
    article = int(bool(query.get("a")))
    at = utc(now)
    await db.batch([(
        "INSERT INTO usage (day, client, platform, version, country, agent, lists, articles, bytes,"
        " first_at, last_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
        " ON CONFLICT (day, client, platform) DO UPDATE SET version = excluded.version,"
        " country = excluded.country, agent = excluded.agent, lists = lists + excluded.lists,"
        " articles = articles + excluded.articles, bytes = bytes + excluded.bytes,"
        " last_at = excluded.last_at",
        at[:10], client, platform, version, country, agent, 1 - article, article, size, at, at)])
