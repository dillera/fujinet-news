"""Who may see the admin pages.

There is one password. Only its PBKDF2 hash is at Cloudflare, as the secret ADMIN_PASSWORD_HASH, which
deploy.sh makes: pbkdf2-sha256$ITERATIONS$SALT$HASH, the last two in hex."""
import hashlib
import hmac
import ipaddress
import re
import secrets
from datetime import timedelta

from .ingest import utc

SESSION_HOURS = 12
MOST_ATTEMPTS = 5
ATTEMPT_MINUTES = 15
MOST_PASSWORD = 200


def stored_hash(text):
    found = re.fullmatch(r"pbkdf2-sha256\$([0-9]{4,7})\$([0-9a-f]{32,})\$([0-9a-f]{64})", text or "")
    return found and (int(found[1]), bytes.fromhex(found[2]), bytes.fromhex(found[3]))


def password_id(text):
    return hashlib.sha256(text.encode()).hexdigest()[:32]


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def who(address):
    """One person can have a whole /64 of IPv6 addresses"""
    try:
        ip = ipaddress.ip_address(address)
    except ValueError:
        return "unknown"
    return str(ipaddress.ip_network((ip, 64), strict=False)) if ip.version == 6 else str(ip)


async def log_in(db, pbkdf2, secret, password, address, now):
    """Returns the token of a new session, or None and why. pbkdf2(password, salt, iterations) is
    asynchronous."""
    address = who(address)
    since = utc(now - timedelta(minutes=ATTEMPT_MINUTES))
    # Count this one first, so that many at the same time don't all get their turn
    await db.batch([("INSERT INTO login_attempts (address, at) VALUES (?, ?)", address, utc(now))])
    count = await db.all("SELECT COUNT(*) AS n FROM login_attempts WHERE address = ? AND at > ?",
                         address, since)
    if count[0]["n"] > MOST_ATTEMPTS:
        return None, f"Too many attempts. Try again in {ATTEMPT_MINUTES} minutes."
    iterations, salt, right = stored_hash(secret)
    made = await pbkdf2(password[:MOST_PASSWORD].encode(), salt, iterations)
    if not hmac.compare_digest(made, right):
        return None, "That is not the password."
    token = secrets.token_urlsafe(32)
    await db.batch([
        ("DELETE FROM login_attempts WHERE address = ?", address),
        ("INSERT INTO sessions (token_hash, csrf, password_id, expires) VALUES (?, ?, ?, ?)",
         token_hash(token), secrets.token_urlsafe(24), password_id(secret),
         utc(now + timedelta(hours=SESSION_HOURS)))])
    return token, None


async def session(db, secret, token, now):
    if not token or len(token) > 100:
        return None
    found = await db.all(
        "SELECT token_hash, csrf FROM sessions WHERE token_hash = ? AND password_id = ? AND expires > ?",
        token_hash(token), password_id(secret), utc(now))
    return found[0] if found else None


async def log_out(db, found):
    await db.batch([("DELETE FROM sessions WHERE token_hash = ?", found["token_hash"])])
