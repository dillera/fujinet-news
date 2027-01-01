"""Find the article in a web page: the element that has most of the text in paragraphs"""
import html
import json
import re
from html.parser import HTMLParser

from .text import ascii_text, one_line

LEAST = 400                     # characters. With less, it isn't the article.
MOST = 200_000
MORE = 1.05                     # times the text that makes an element around it the better one

VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source",
        "track", "wbr"}
BLOCKS = {"p", "h2", "h3", "h4", "li", "blockquote", "pre"}
SKIPPED = {"nav", "aside", "footer", "form", "figure", "figcaption", "button", "select", "noscript",
           "template", "iframe", "dialog", "head"}
NOT_ARTICLE = re.compile(
    r"comment|related|promo|newsletter|share|social|caption|sidebar|footer|breadcrumb|advert|"
    r"subscri|recommend|most-read|trending|byline|toolbar|cookie|playlist|credit|correction", re.I)
JUNK = re.compile(
    r"(advertisement|read more|sign up|subscribe|listen to this|copyright|image source|follow us|"
    r"watch:|related:|share this|all rights reserved|click here|discover more|published ?\d|related topics|\(c\) |loading\.\.\.)", re.I)
SCRIPTS = re.compile(r"<(script|style|svg)\b.*?</\1\s*>|<!--.*?-->", re.I | re.S)
DATA = re.compile(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script\s*>", re.I | re.S)


class Page(HTMLParser):
    def __init__(self, by_name):
        super().__init__(convert_charrefs=True)
        self.by_name = by_name  # skip what has a name like those in NOT_ARTICLE
        self.open = []          # (tag, number, hides what is in it)
        self.count = 0
        self.scores = {}
        self.totals = {}        # of the text in paragraphs, anywhere in an element
        self.blocks = []        # (numbers of the elements around it, text)
        self.hidden = 0
        self.text = None        # of the block that is open, and how much of it is in links
        self.linked = self.links = 0

    def handle_starttag(self, tag, attributes):
        if tag in VOID:
            if tag == "br" and self.text is not None:
                self.text.append(" ")
            return
        if tag in BLOCKS:
            self.end_block()
            if self.open and self.open[-1][0] in ("p", "li") and self.open[-1][0] == tag:
                self.handle_endtag(tag)
        names = " ".join(value or "" for name, value in attributes if name in ("class", "id"))
        # body and article have all kinds of names
        hides = tag in SKIPPED or (self.by_name and tag not in ("html", "body", "article", "main") and
                                   len(names) < 200 and bool(NOT_ARTICLE.search(names)))
        self.count += 1
        self.open.append((tag, self.count, hides))
        self.hidden += hides
        if tag in BLOCKS and not self.hidden:
            self.text, self.linked = [], 0
        self.links += tag == "a"

    def handle_endtag(self, tag):
        if not any(tag == other[0] for other in self.open):
            return
        if tag in BLOCKS:
            self.end_block()
        while True:
            closed = self.open.pop()
            self.hidden -= closed[2]
            self.links -= closed[0] == "a"
            if closed[0] in BLOCKS:
                self.text = None
            if closed[0] == tag:
                return

    def handle_data(self, data):
        if self.text is not None and not self.hidden:
            self.text.append(data)
            if self.links > 0:
                self.linked += len(data.strip())

    def end_block(self):
        if self.text is None:
            return
        text, self.text = one_line("".join(self.text)), None
        if not text or self.linked > len(text) / 2 or (len(text) < 120 and JUNK.match(text)):
            return
        around = [number for tag, number, _ in self.open if tag not in BLOCKS and
                  tag not in ("html", "body")]
        self.blocks.append((around, text))
        inside = self.open[-1][0]
        if len(text) >= 25 and inside in ("p", "blockquote"):
            for share, number in zip((1, .5, .25), reversed(around)):
                self.scores[number] = self.scores.get(number, 0) + len(text) * share
            for number in around:
                self.totals[number] = self.totals.get(number, 0) + len(text)

    def article(self):
        self.end_block()
        if not self.scores:
            return ""
        best = max(self.scores, key=self.scores.get)
        # Some divide an article over boxes, with advertisements between them
        around = next(around for around, _ in self.blocks if best in around)
        for number in reversed(around[:around.index(best)]):
            if self.totals[number] > self.totals[best] * MORE:
                best = number
        found = []
        for around, text in self.blocks:
            if best in around and text not in found[-3:]:
                found.append(text)
        return "\n\n".join(found)


def from_data(page):
    """The text that some pages have in their description for search engines"""
    def find(value):
        if isinstance(value, dict):
            if isinstance(value.get("articleBody"), str):
                yield value["articleBody"]
            value = list(value.values())
        if isinstance(value, list):
            for item in value:
                yield from find(item)
    for data in DATA.findall(page):
        try:
            for body in find(json.loads(data, strict=False)):
                text = html.unescape(re.sub(r"<[^>]+>", " ", body))
                paragraphs = [one_line(line) for line in ascii_text(text).split("\n")]
                return "\n\n".join(line for line in paragraphs if line)
        except (ValueError, RecursionError):
            pass
    return ""


def article_text(page):
    """The paragraphs with an empty line between them, or "" if there is no article in it"""
    plain = SCRIPTS.sub(" ", page)
    # Some have all of the article in a "container with sidebar"
    for by_name in (True, False):
        parser = Page(by_name)
        parser.feed(plain)
        text = parser.article()
        if len(text) >= LEAST:
            return text[:MOST]
    text = from_data(page)
    return text[:MOST] if len(text) >= LEAST else ""
