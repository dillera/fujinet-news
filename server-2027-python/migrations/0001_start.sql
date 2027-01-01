-- D1 is SQLite, here and at Cloudflare. All times are UTC, as 2026-12-31 23:59:59.

CREATE TABLE articles (
  id INTEGER PRIMARY KEY AUTOINCREMENT,     -- the clients ask for it, so never use one twice
  link TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,                      -- title and content are in ASCII
  source TEXT NOT NULL,
  pubdate TEXT NOT NULL,
  content TEXT NOT NULL,                    -- paragraphs, with an empty line between them
  feed_id INTEGER NOT NULL DEFAULT 0        -- the feed that brought it. It can be gone.
);
CREATE INDEX articles_feed ON articles(feed_id, pubdate);
CREATE INDEX articles_pubdate ON articles(pubdate);

-- An article can be in more than one. It has the date too, so that this index is all a list needs.
CREATE TABLE article_categories (
  category TEXT NOT NULL,
  pubdate TEXT NOT NULL,
  article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
  PRIMARY KEY (category, pubdate, article_id)
) WITHOUT ROWID;
CREATE INDEX article_categories_article ON article_categories(article_id);

CREATE TABLE feeds (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  category TEXT NOT NULL,
  url TEXT NOT NULL,
  enabled INTEGER NOT NULL DEFAULT 1,
  hours INTEGER NOT NULL DEFAULT 1 CHECK (hours BETWEEN 1 AND 48),      -- from one time to the next
  title TEXT NOT NULL DEFAULT '',           -- what it calls itself
  read_at TEXT NOT NULL DEFAULT '',         -- the last time, and the last time that it worked
  worked_at TEXT NOT NULL DEFAULT '',
  entries INTEGER NOT NULL DEFAULT 0,       -- how many it had then
  failures INTEGER NOT NULL DEFAULT 0,      -- since it worked
  error TEXT NOT NULL DEFAULT '',
  UNIQUE (category, url)
);

-- Pages that had no article in them, so as not to get them every hour
CREATE TABLE skipped (
  link TEXT PRIMARY KEY,
  at TEXT NOT NULL,
  reason TEXT NOT NULL,
  feed_id INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX skipped_feed ON skipped(feed_id, at);

CREATE TABLE runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  at TEXT NOT NULL,
  feeds INTEGER NOT NULL,                   -- how many were read
  added INTEGER NOT NULL,
  skipped INTEGER NOT NULL,
  seconds INTEGER NOT NULL
);

-- Of the admin pages. The token is in the browser only: here is its SHA-256.
CREATE TABLE sessions (
  token_hash TEXT PRIMARY KEY,
  csrf TEXT NOT NULL,
  password_id TEXT NOT NULL,                -- a new password ends the sessions of the old one
  expires TEXT NOT NULL
);
CREATE TABLE login_attempts (address TEXT NOT NULL, at TEXT NOT NULL);
CREATE INDEX login_attempts_address ON login_attempts(address, at);
