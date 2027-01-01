# The FujiNews server

It reads RSS and Atom feeds, each as often as you like, takes the articles out of their web pages, and gives them to the
clients in plain ASCII. It is a [Python Worker](https://developers.cloudflare.com/workers/languages/python/)
for Cloudflare, with its articles in D1, which is SQLite. Here, the same program runs with a SQLite file.

It takes the place of the PHP server in `../server`, and answers the same, to the byte.

## Here

Needs [node](https://nodejs.org) and [uv](https://docs.astral.sh/uv).

    ./deploy.sh local       # http://localhost:8648, and /admin there
    ./deploy.sh read        # in another window: read the feeds now
    ./deploy.sh test

## At Cloudflare

    npx wrangler login
    ./deploy.sh

The first time, this makes the database, puts its id in `wrangler.jsonc`, and asks for an admin password.
After that it updates the tables and the program. `./deploy.sh password` changes the password, and
`./deploy.sh logs` shows what it does.

- **It needs the Workers Paid plan.** The free one gives 10 ms of CPU time to each run, and taking the
  articles out of some 90 pages takes seconds.
- Its address is `fujinews.YOUR-SUBDOMAIN.workers.dev`, which `./deploy.sh` shows: now it is
  https://fujinews.concert-log-infra.workers.dev. The clients have it built in, from version 1.5 on: see
  `clients/src/server.h`. So keep the name in `wrangler.jsonc`.
- Without a terminal, `./deploy.sh` can't ask for the password, and `/admin` stays closed until
  `./deploy.sh password`.

`/` is a page for people, in `public/`, with a link to FujiNet.online.

## For the clients

`news.php` and `8bitnews/news.php`, with:

| | |
|---|---|
| `t` | what ends a line: `lf`, `cr`, `crlf`, `a` (ATASCII), `ant` (ATASCII, in ANTIC's order), `br` (HTML) |
| `c`, `l` | a category, and how many articles on a page (10, at most 100) |
| `a`, `ps` | an article, and the size of a page, such as `39x22` |
| `p` | which page |
| `m` | what is asking, such as `atari-1.5`, for `/stats`. The names are in `usage.py`. The answer is the same without it |

A list is `page/pages` and then lines of `id|date|title`. An article is its title, date, source and
`page/pages`, and then the text. Empty lines are left out, and the last page is filled with them. With
`t=cr` the text keeps its own line feeds, and so its paragraphs. What goes wrong starts with `ERROR`, with
status 200.

Categories: top, world, science, business, technology, health, entertainment, politics, sports.

## Admin page

No page has a link to `/admin`. It shows:

- how many articles there are, how new they are, the size of the database and the rows of each table
- for each feed whether it works, when it was read and when it will be, and what came from it. Its own page
  has its newest articles, and the pages that had none, with the reason.
- the last runs

There you can disable and enable a feed, set how often to read it (every 1 to 48 hours), read it right away,
add and remove feeds, and remove an article for good.

- One password, of 14 characters or more. Cloudflare has only its PBKDF2 hash, as a secret.
- Five wrong ones from an address, and it has to wait 15 minutes.
- A session is a random token in a cookie that scripts can't read and that only goes over https. The
  database has its hash. It ends after 12 hours, at log out, or with a new password.
- Each form needs the token of its session, and has to come from the same site. The pages have no scripts,
  and don't allow any.

For a second lock, put [Cloudflare Access](https://developers.cloudflare.com/cloudflare-one/policies/access/)
in front of `/admin*`.

## Stats page

`/stats`, with the same login: how many clients there were, of which platforms, and how much they got, for
today or up to 90 days, and a list of the last clients.

A client is an internet address and a platform. The address isn't stored: only an HMAC of it, with a key that
each database makes for itself. With that are kept the country, what the client calls itself, and counts for
each day. Only clients from 1.5 on say what they are.

## How it works

- `src/entry.py` is all that knows about Cloudflare. The rest, in `src/fujinews`, runs in any Python: the
  tests use its own SQLite.
- There is a run each hour. `ingest.py` reads the feeds whose time it is, in turn so that each gets some,
  and gets at most 90 new articles in a run. What is older than 30 days goes.
- `extract.py` finds the element of a page with most of the text in paragraphs. A page with less than 400
  characters of it, or an error, gives no article, and isn't tried again for two weeks.
- `text.py` makes ASCII, and breaks lines just as PHP's `wordwrap` and `strtok` did.
- All values go to SQL as parameters.
- `tests/compare.py` asks this and the PHP server thousands of questions, and compares the answers.
