"""Text for 8-bit computers: in ASCII, and in lines and pages as the clients expect them"""
import re
import unicodedata

SIGNS = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u2032": "'", "\u201c": '"', "\u201d": '"',
    "\u201e": '"', "\u2033": '"', "\u00ab": '"', "\u00bb": '"', "\u2010": "-", "\u2011": "-",
    "\u2212": "-", "\u2013": "--", "\u2014": "--", "\u2015": "--", "\u2022": "*", "\u00b7": "*",
    "\u2026": "...", "\u20ac": "EUR ", "\u00a3": "GBP ", "\u00a5": "JPY ", "\u00b0": " deg",
    "\u00d7": "x", "\u00f7": "/", "\u00a9": "(c)", "\u00ae": "(R)", "\u2122": "(TM)",
    "\u00df": "ss", "\u00e6": "ae", "\u00c6": "AE", "\u0153": "oe", "\u0152": "OE", "\u00f8": "o",
    "\u00d8": "O", "\u0142": "l", "\u0141": "L", "\u0111": "d", "\u0110": "D", "\u00f0": "d",
    "\u00fe": "th", "\u00de": "Th", "\u0131": "i", "\u2044": "/",
})


def ascii_text(text):
    """What can be written in ASCII, and no control characters but line feeds"""
    text = unicodedata.normalize("NFKD", text.translate(SIGNS)).translate(SIGNS)
    return re.sub(r"[^\n\x20-\x7e]", "", re.sub(r"[\t\r\u2028\u2029]", " ", text))


def one_line(text):
    return re.sub(r"\s+", " ", ascii_text(text)).strip()


def line_end(mode):
    return {"a": "\x9b", "ant": "\x9b", "br": "<br>\n", "cr": "\r", "lf": "\n",
            "crlf": "\r\n"}.get(mode, "")


def translate(text, mode):
    """For the Atari: a line feed means nothing to it, and ANTIC has the characters in another order"""
    if mode in ("a", "ant"):
        text = text.replace("\n", " ")
    if mode == "ant":
        text = "".join(chr(ord(c) + 64) if c < " " else chr(ord(c) - 32) if c < "`" else c
                       for c in text)
    return text


def lines(text, width, end):
    """Break text where PHP's wordwrap did, and take the lines as its strtok did: there are no empty
    ones. Where end isn't "\\n", a line can have those in it, which is how t=cr keeps paragraphs."""
    found = []
    for line in text.split(end):
        while len(line) > width:
            space = width if line[width] == " " else line.rfind(" ", 1, width)
            if space > 0:
                found.append(line[:space])
                line = line[space + 1:]
            else:
                found.append(line[:width])
                line = line[width:]
        found.append(line)
    if len(end) > 1:                    # strtok took each of its characters for an end
        found = [part for line in found for part in re.split("[" + re.escape(end) + "]", line)]
    return [line for line in found if line]
