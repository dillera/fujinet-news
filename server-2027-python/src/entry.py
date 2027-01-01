"""FujiNews on Cloudflare Workers: everything that needs Cloudflare is in this file. What is in public/
goes out without it."""
import re
from asyncio import create_task
from datetime import datetime, timezone
from urllib.parse import parse_qsl, urlsplit

import js
from pyodide.ffi import to_js
from workers import Response, WorkerEntrypoint

from fujinews.admin import Request, admin
from fujinews.api import answer
from fujinews.ingest import FetchError, clean_up, ingest
from fujinews.usage import record

AGENT = "FujiNews/2.0 (news for 8-bit computers)"
FETCH_SECONDS = 15
MOST_BYTES = 3_000_000
API = re.compile(r"(/8bitnews)?/news\.php")


class D1:
    def __init__(self, binding):
        self.binding = binding

    def statement(self, sql, *values):
        made = self.binding.prepare(sql)
        return made.bind(*values) if values else made

    async def all(self, sql, *values):
        rows = (await self.statement(sql, *values).all()).results
        return rows.to_py() if hasattr(rows, "to_py") else list(rows)

    async def size(self):
        """In bytes"""
        return int((await self.statement("SELECT 1").all()).meta.size_after)

    async def batch(self, statements):
        """All of them or none, in one go"""
        if statements:
            await self.binding.batch([self.statement(*one) for one in statements])


async def fetch_text(url):
    try:
        options = to_js({"headers": {"User-Agent": AGENT, "Accept": "text/html,application/xml;q=0.9,*/*;q=0.8"},
                         "signal": js.AbortSignal.timeout(FETCH_SECONDS * 1000)},
                        dict_converter=js.Object.fromEntries)
        response = await js.fetch(url, options)
        if response.status != 200:
            raise FetchError(f"HTTP {response.status}")
        if int(response.headers.get("content-length") or 0) > MOST_BYTES:
            raise FetchError("too long")
        reader, decoder, parts, size = response.body.getReader(), js.TextDecoder.new(
            charset(response.headers.get("content-type") or "")), [], 0
        while True:
            part = await reader.read()
            if part.done:
                return "".join(parts)
            size += part.value.length
            if size > MOST_BYTES:
                await reader.cancel()
                raise FetchError("too long")
            parts.append(decoder.decode(part.value, to_js({"stream": True},
                                                          dict_converter=js.Object.fromEntries)))
    except FetchError:
        raise
    except Exception as error:          # of JavaScript: no connection, too late and so on
        raise FetchError(type(error).__name__ + ": " + str(error)[:80]) from None


def charset(kind):
    found = re.search(r"charset=[\"']?(utf-8|iso-8859-1|windows-1252)", kind, re.I)
    return found[1].lower() if found else "utf-8"


async def pbkdf2(password, salt, iterations):
    """Cloudflare's own is much faster than Python's would be. It takes up to 100,000 iterations."""
    subtle = js.crypto.subtle
    key = await subtle.importKey("raw", to_js(password), "PBKDF2", False, to_js(["deriveBits"]))
    how = to_js({"name": "PBKDF2", "hash": "SHA-256", "salt": to_js(salt), "iterations": iterations},
                dict_converter=js.Object.fromEntries)
    return js.Uint8Array.new(await subtle.deriveBits(how, key, 256)).to_bytes()


async def count(db, query, request, method, size):
    """That it can't be counted is no reason for the client not to get its news"""
    try:
        def header(name):
            return str(request.headers.get(name) or "")

        await record(db, query, header("cf-connecting-ip"), header("cf-ipcountry"), header("user-agent"),
                     0 if method == "HEAD" else size, datetime.now(timezone.utc))
    except Exception as error:
        print("ERROR of usage", type(error).__name__, error)


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        db = D1(self.env.DB)
        url = str(request.url)
        parts = urlsplit(url)
        method = str(request.method)
        try:
            if API.fullmatch(parts.path):
                if method not in ("GET", "HEAD"):
                    return Response("", status=405)
                query = dict(parse_qsl(parts.query, encoding="latin-1"))
                reply = await answer(db, query)
                # Cloudflare finishes this after the client has its answer
                self.ctx.waitUntil(create_task(count(db, query, request, method, len(reply.body))))
            elif parts.path in ("/admin", "/stats") or parts.path.startswith("/admin/"):
                names = ("origin", "cookie", "cf-connecting-ip")
                headers = {name: str(request.headers.get(name) or "") for name in names}
                body = ""
                if method == "POST":
                    if int(request.headers.get("content-length") or 0) > 20_000:
                        return Response("", status=413)
                    body = await request.text()
                reply = await admin(db, Request(method, url, headers, body),
                                    str(getattr(self.env, "ADMIN_PASSWORD_HASH", "") or ""), pbkdf2,
                                    fetch_text)
            else:
                return Response("There is no such page\n", status=404)
        except Exception as error:      # the log has it, and the client nothing of it
            print("ERROR", type(error).__name__, error)
            return Response("ERROR: news unavailable\r", status=500)
        return Response(reply.body, status=reply.status, headers=reply.headers)

    async def scheduled(self, controller, env, ctx):
        db = D1(self.env.DB)
        added, skipped = await ingest(db, fetch_text)
        await clean_up(db)
        print(f"{added} new articles, {skipped} pages without one")
