#!/usr/bin/env python3
"""Compare the answers with those of the PHP server that this replaced, byte for byte:
compare.py URL-OF-NEWS.PHP ARTICLES.jsonl, the second with what is in its database"""
import asyncio
import itertools
import json
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import parse_qsl

from database import Sqlite
from fujinews.api import answer

URL, FILE = sys.argv[1:]
MODES = ["lf", "cr", "crlf", "a", "ant"]


def questions(articles):
    for mode, limit, page, category in itertools.product(
            MODES + ["n"], ["5", "4", "7", "10", "1", ""], ["1", "2", "3", "0", "99", "abc", ""],
            ["top", "world", "science", "sports", "bogus"]):
        yield f"t={mode}&c={category}" + (limit and f"&l={limit}") + (page and f"&p={page}")
    for mode, size, page, article in itertools.product(
            MODES, ["39x24", "40x24", "39x22", "21x20", "20x8", "31x18", "78x16", "2400x1", "1500x1"],
            ["1", "2", "3", "7", "0", "99"], articles[::len(articles) // 8 or 1] + [999999, "abc"]):
        yield f"t={mode}&ps={size}&a={article}&p={page}"


async def main():
    db, ids, dates = Sqlite(), [], set()
    with open(FILE) as file:
        for row in map(json.loads, file):
            if not (row["title"] + row["content"]).isascii():
                continue            # the old one had those in its database, and this one never does
            if (row["category"], row["pubdate"]) in dates:
                raise SystemExit(f"{row['id']}: two with the same date, so the order can differ")
            dates.add((row["category"], row["pubdate"]))
            ids.append(row["id"])
            await db.batch([
                ("INSERT INTO articles VALUES (?, ?, ?, ?, ?, ?)", row["id"], str(row["id"]),
                 row["title"], row["source"], row["pubdate"][:19], row["content"]),
                ("INSERT INTO article_categories VALUES (?, ?, ?)", row["category"],
                 row["pubdate"][:19], row["id"])])
    skipped = {row["category"] for row in map(json.loads, open(FILE))
               if not (row["title"] + row["content"]).isascii()}
    asked = [q for q in questions(ids) if dict(parse_qsl(q)).get("c") not in skipped]

    def old(question):
        try:
            with urllib.request.urlopen(f"{URL}?{question}", timeout=30) as reply:
                return reply.read()
        except urllib.error.HTTPError as error:
            return f"HTTP {error.code}".encode()

    with ThreadPoolExecutor(8) as threads:
        theirs = list(threads.map(old, asked))
    different = 0
    for question, was in zip(asked, theirs):
        now = (await answer(db, dict(parse_qsl(question)))).body
        if now != was:
            different += 1
            if different <= 12:
                print(question, "\n   was", was[:110], "\n   now", now[:110])
    print(f"{len(asked)} questions, {different} answers differ")

asyncio.run(main())
