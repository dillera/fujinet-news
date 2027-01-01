"""news.php, as all clients know it: see README.md. What it sends has to stay as it is, to the byte."""
import html
import re

from . import CATEGORIES, Reply
from .text import line_end, lines, translate

COLUMNS, ROWS, LIMIT = 39, 22, 10
MOST_COLUMNS, MOST_ROWS, MOST_LIMIT = 65535, 999, 100


def page_size(value):
    size = re.fullmatch(r"([0-9]{1,5})x([0-9]{1,3})", value)
    columns, rows = (int(size[1]), int(size[2])) if size else (0, 0)
    if columns and rows:
        return min(columns, MOST_COLUMNS), min(rows, MOST_ROWS)
    return COLUMNS, ROWS


def number(value, default, most):
    value = int(value) if re.fullmatch("[0-9]{1,9}", value) else 0
    return min(value, most) if value else default


async def answer(db, query):
    mode = query.get("t", "n")
    end = line_end(mode)

    def reply(fields, counter=None, body=""):
        """counter goes after the fields, or before them in a list. It is never translated."""
        if mode == "br":
            fields = [html.escape(field) for field in fields]
        text = "".join(translate(field, mode) + end for field in fields)
        if counter:
            text = text + counter + end if body else counter + end + text
        text += body
        # The Atari's line end is one byte that isn't ASCII
        return Reply(text.encode("latin-1"), headers={
            "Content-Type": "text/html; charset=UTF-8" if mode == "br" else
                            "text/plain; charset=UTF-8",
            "Cache-Control": "no-cache"})

    def error(text):
        return reply(["ERROR: " + text])        # status 200: the clients look for the word

    asked = query.get("p", "1")
    page = int(asked) if re.fullmatch("[0-9]{1,9}", asked) else None
    shown = re.sub("[^0-9A-Za-z-]", "", asked)[:10]     # of what came in, in an error

    if query.get("a"):
        found = re.fullmatch("[0-9]{1,15}", query["a"]) and await db.all(
            "SELECT title, pubdate, source, content FROM articles WHERE id = ?", int(query["a"]))
        if not found:
            return error("Article not found")
        article = found[0]
        columns, rows = page_size(query.get("ps", ""))
        split = "\n" if mode == "br" or not end else end
        text = lines(translate(article["content"], mode), columns, split)
        pages = (len(text) + rows - 1) // rows
        if page is None or page > pages:
            return error(f"page {shown} of {pages} out of range")
        if page == 0:
            return error("no article data to display")
        part = text[(page - 1) * rows:page * rows]
        part += [""] * (rows - len(part))
        if mode == "br":
            part = [html.escape(line) for line in part]
        return reply([article["title"], article["pubdate"], article["source"]], f"{page}/{pages}",
                     "".join(line + (end or "\n") for line in part))

    category = query.get("c", "top")
    if category not in CATEGORIES:
        return error("invalid category: " + re.sub("[^0-9A-Za-z-]", "", category)[:20])
    limit = number(query.get("l", ""), LIMIT, MOST_LIMIT)
    count = (await db.all("SELECT COUNT(*) AS n FROM article_categories WHERE category = ?",
                          category))[0]["n"]
    pages = (count + limit - 1) // limit
    if not page or page > pages:
        return error(f"page {shown} of {pages} out of range")
    articles = await db.all(
        "SELECT a.id, a.pubdate, a.title FROM (SELECT article_id, pubdate FROM article_categories"
        " WHERE category = ? ORDER BY pubdate DESC, article_id DESC LIMIT ? OFFSET ?) c"
        " JOIN articles a ON a.id = c.article_id ORDER BY c.pubdate DESC, a.id DESC",
        category, limit, (page - 1) * limit)
    return reply([f"{a['id']}|{a['pubdate']}|{a['title']}" for a in articles], f"{page}/{pages}")
