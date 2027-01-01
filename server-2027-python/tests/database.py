"""The database without Cloudflare: Python's own SQLite, with the same tables"""
import glob
import os
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))


class Sqlite:
    def __init__(self, feeds=False):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")
        for path in sorted(glob.glob(os.path.join(HERE, "..", "migrations", "*.sql"))):
            with open(path) as file:
                self.db.executescript(file.read())
        if not feeds:
            self.db.execute("DELETE FROM feeds")
            self.db.execute("DELETE FROM sqlite_sequence")          # so that the first is 1
        self.db.commit()

    async def all(self, sql, *values):
        return [dict(row) for row in self.db.execute(sql, values)]

    async def size(self):
        return self.db.execute("SELECT page_count * page_size FROM pragma_page_count, pragma_page_size"
                               ).fetchone()[0]

    async def batch(self, statements):
        with self.db:
            for sql, *values in statements:
                self.db.execute(sql, values)
