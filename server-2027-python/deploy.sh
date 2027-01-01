#!/bin/bash
# The FujiNews server, here and at Cloudflare. It needs node and uv.
#
#   ./deploy.sh local       run it here, with the database in .wrangler: http://localhost:8648
#   ./deploy.sh read        read the feeds now, here: run it while "local" runs
#   ./deploy.sh test        run the tests
#
#   ./deploy.sh             put it at Cloudflare. The first time, this makes the database and asks for
#                           an admin password.
#   ./deploy.sh password    change the admin password there. This ends all sessions.
#   ./deploy.sh logs        show what it does there
#
# Log in to Cloudflare first, with: npx wrangler login

set -euo pipefail
cd "$(dirname "$0")"

NO_ID=00000000-0000-0000-0000-000000000000
SECRET=ADMIN_PASSWORD_HASH
PORT=${PORT:-8648}

say() { echo "[$(date +%H:%M:%S)] $*"; }
fail() { echo "$*" >&2; exit 1; }
wrangler() { uv run --quiet pywrangler "$@"; }

tools() {
    command -v node >/dev/null || fail "Needs node: https://nodejs.org"
    command -v uv >/dev/null || fail "Needs uv: https://docs.astral.sh/uv"
    [ -d node_modules ] || npm ci --no-fund --no-audit
}

# Ask for a password, or make one, and print its hash. The password itself is never stored, nor in any
# command that others on this computer could see.
password_hash() {
    python3 -c '
import getpass, hashlib, secrets, sys
def ask(text):
    return getpass.getpass(text, stream=sys.stderr)
password = ask("Admin password, 14 characters or more (RETURN to have one made): ")
if not password:
    password = secrets.token_urlsafe(18)
    print("\nThe admin password is:  " + password + "\nKeep it now: it is not stored anywhere.\n", file=sys.stderr)
elif len(password) < 14:
    sys.exit("That is too short.")
elif len(password) > 200:
    sys.exit("That is too long.")
elif ask("Again: ") != password:
    sys.exit("Those are not the same.")
salt = secrets.token_bytes(16)
made = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 100000)
print(f"pbkdf2-sha256$100000${salt.hex()}${made.hex()}")
'
}

set_password() {
    local hash
    hash=$(password_hash)
    printf '%s' "$hash" | wrangler secret put $SECRET
}

local_server() {
    if ! grep -q "^$SECRET=" .dev.vars 2>/dev/null; then
        say "An admin password for here only"
        local hash
        hash=$(password_hash)
        (umask 077; printf "%s='%s'\n" $SECRET "$hash" >> .dev.vars)
    fi
    wrangler d1 migrations apply DB --local
    say "The admin page is http://localhost:$PORT/admin"
    wrangler dev --port "$PORT" --test-scheduled "$@"
}

deploy() {
    say "Testing"
    python3 tests/test_server.py 2>&1 | tail -1 | grep -q '^OK' || fail "The tests fail: ./deploy.sh test"

    say "Checking the login at Cloudflare"
    npx wrangler whoami | grep -q 'logged in' || fail "Not logged in: npx wrangler login"

    if grep -q $NO_ID wrangler.jsonc; then
        say "Making the database"
        local id
        id=$(npx wrangler d1 list --json | python3 -c '
import json, sys
print(next((d["uuid"] for d in json.load(sys.stdin) if d["name"] == "fujinews"), ""))')
        if [ -z "$id" ]; then
            npx wrangler d1 create fujinews </dev/null
            id=$(npx wrangler d1 list --json | python3 -c '
import json, sys
print(next(d["uuid"] for d in json.load(sys.stdin) if d["name"] == "fujinews"))')
        fi
        [[ $id =~ ^[0-9a-f-]{36}$ ]] || fail "No id for the database"
        sed "s/$NO_ID/$id/" wrangler.jsonc > wrangler.new && mv wrangler.new wrangler.jsonc
        say "Its id is in wrangler.jsonc now"
    fi

    say "Updating the tables"
    wrangler d1 migrations apply DB --remote
    say "Deploying"
    wrangler deploy
    if ! npx wrangler secret list | grep -q $SECRET; then
        say "There is no admin password yet"
        if [ -t 0 ]; then
            set_password
        else
            say "/admin stays closed until you run: ./deploy.sh password"
        fi
    fi
    say "Done. At 7 minutes past each hour it reads the feeds whose time it is."
}

case ${1:-deploy} in
    deploy)   tools; deploy ;;
    local)    tools; shift; local_server "$@" ;;
    read)     curl -fsS "http://localhost:$PORT/cdn-cgi/local/scheduled" && echo ;;
    test)     python3 tests/test_server.py ;;
    password) tools; set_password ;;
    logs)     tools; wrangler tail ;;
    *)        sed -n '2,15s/^# \{0,1\}//p' "$0"; exit 1 ;;
esac
