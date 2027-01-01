"""The news server for FujiNet clients. Only entry.py, next to this folder, knows about Cloudflare."""

CATEGORIES = ("top", "world", "science", "business", "technology", "health", "entertainment",
              "politics", "sports")

TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


class Reply:
    def __init__(self, body, status=200, headers=None):
        self.body, self.status, self.headers = body, status, headers or {}
