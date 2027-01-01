-- Who used the service on which day. An address is never stored, only what usage.py makes of it with
-- this key, so that one client can be told from another.
CREATE TABLE usage (
  day TEXT NOT NULL,
  client TEXT NOT NULL,
  platform TEXT NOT NULL,                   -- '' if it doesn't say
  version TEXT NOT NULL,
  country TEXT NOT NULL,
  agent TEXT NOT NULL,
  lists INTEGER NOT NULL,
  articles INTEGER NOT NULL,                -- pages or parts of them
  bytes INTEGER NOT NULL,
  first_at TEXT NOT NULL,
  last_at TEXT NOT NULL,
  PRIMARY KEY (day, client, platform)
) WITHOUT ROWID;

CREATE TABLE settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT INTO settings (name, value) VALUES ('usage_key', lower(hex(randomblob(32))));
