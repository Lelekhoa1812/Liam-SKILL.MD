"""Toy shop library: pricing, pagination, orders, users, delivery dates.

WARNING: this module contains DELIBERATE DEFECTS for QA practice. Each one is
behind the BUGS environment variable and marked `# SEEDED DEFECT <id>`.
BUGS=none gives the clean build, BUGS=all (the default) switches on all 18,
BUGS=B01,B07 switches on a chosen few. Python 3 standard library only.
"""
import hashlib
import hmac
import os
import secrets
import threading
import time
import unicodedata
from datetime import date, datetime, timedelta, timezone, tzinfo
from decimal import ROUND_HALF_UP, Decimal

ALL_BUGS = tuple("B%02d" % i for i in range(1, 19))
MAX_QTY = 100
BULK_QTY = 10
LOGIN_WINDOW_S = 60
LOGIN_MAX_FAILS = 5


def active_bugs():
    """Return the set of enabled bug ids. Read on every call so tests can switch it."""
    raw = os.environ.get("BUGS", "all").strip().lower()
    if raw in ("", "all"):
        return frozenset(ALL_BUGS)
    if raw == "none":
        return frozenset()
    ids = {p.strip().upper() for p in raw.split(",") if p.strip()}
    unknown = ids - set(ALL_BUGS)
    if unknown:
        raise ValueError("unknown bug id(s) in BUGS: %s" % ", ".join(sorted(unknown)))
    return frozenset(ids)


def bug(bug_id):
    return bug_id in active_bugs()


class ShopError(Exception):
    """Base class; `status` is the HTTP status the server maps it to."""
    status = 400


class NotFound(ShopError):
    status = 404


class Forbidden(ShopError):
    status = 403


class Conflict(ShopError):
    status = 409


class Unauthorized(ShopError):
    status = 401


class TooManyRequests(ShopError):
    status = 429

    def __init__(self, message, retry_after):
        super().__init__(message)
        self.retry_after = retry_after


class DownstreamError(ShopError):
    status = 502


# ---------------------------------------------------------------- catalogue

PRODUCTS = [
    (1, "Notebook A5", 1000, 200), (2, "Ballpoint pen", 250, 500),
    (3, "Sticker sheet", 335, 500), (4, "Desk lamp", 4995, 40),
    (5, "Coffee mug", 1295, 120), (6, "Canvas tote bag", 1850, 80),
    (7, "Pencil case", 725, 150), (8, "Wall calendar", 1499, 60),
    (9, "Highlighter set", 899, 220), (10, "Mouse mat", 1250, 90),
    (11, "Phone stand", 1675, 70), (12, "USB cable 1m", 995, 300),
    (13, "Water bottle", 2250, 100), (14, "Sketchbook", 1395, 110),
    (15, "Desk organiser", 2995, 35), (16, "Sticky notes", 399, 400),
    (17, "Fountain pen", 3950, 25), (18, "Ink cartridge pack", 650, 180),
    (19, "Postcard set", 549, 260), (20, "Bookmark", 199, 600),
    (21, "Lunch box", 2495, 55), (22, "Ruler 30cm", 299, 350),
    (23, "Gift wrap roll", 799, 140), (24, "Limited edition print", 8900, 3),
]


def paginate(items, page, per_page):
    """Return one page of items. `page` is 1-based; per_page is 1..50."""
    if page < 1 or per_page < 1 or per_page > 50:
        raise ShopError("page must be >= 1 and per_page between 1 and 50")
    start = (page - 1) * per_page
    end = start + per_page
    if bug("B02"):
        end -= 1  # SEEDED DEFECT B02: off-by-one drops the last item of every page
    total = len(items)
    return {
        "items": items[start:end], "page": page, "per_page": per_page,
        "total": total, "total_pages": (total + per_page - 1) // per_page,
    }


# ------------------------------------------------------------------ pricing

def _round_cents(value):
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def validate_quantity(raw):
    """Quantities are whole numbers from 1 to MAX_QTY."""
    if isinstance(raw, bool) or not isinstance(raw, int):
        raise ShopError("quantity must be a whole number")
    if bug("B04"):
        # SEEDED DEFECT B04: only the upper bound is checked, so 0 and negatives pass
        if raw > MAX_QTY:
            raise ShopError("quantity must be at most %d" % MAX_QTY)
        return raw
    if raw < 1 or raw > MAX_QTY:
        raise ShopError("quantity must be between 1 and %d" % MAX_QTY)
    return raw


def price_quote(unit_cents, qty):
    """Spec: 10 percent bulk discount from 10 units; 10 percent tax on the
    discounted amount; every amount rounded half-up to a whole cent."""
    line = unit_cents * qty
    if bug("B01"):
        bulk = qty > BULK_QTY  # SEEDED DEFECT B01: boundary, 10 units should already qualify
    else:
        bulk = qty >= BULK_QTY
    discount = _round_cents(Decimal(line) * Decimal("0.10")) if bulk else 0
    tax_exact = Decimal(line - discount) * Decimal("0.10")
    if bug("B01"):
        tax = int(tax_exact)  # SEEDED DEFECT B01: truncates instead of rounding half-up
    else:
        tax = _round_cents(tax_exact)
    return {
        "unit_cents": unit_cents, "quantity": qty, "subtotal_cents": line,
        "discount_cents": discount, "tax_cents": tax,
        "total_cents": line - discount + tax,
    }


# -------------------------------------------------------------- order status

TRANSITIONS = {
    "pending": {"paid", "cancelled"},
    "paid": {"shipped", "cancelled"},
    "shipped": {"delivered"},
    "delivered": set(),
    "cancelled": set(),
}


def transition_allowed(current, new):
    allowed = set(TRANSITIONS.get(current, ()))
    if bug("B03") and current == "cancelled":
        allowed |= {"paid", "shipped"}  # SEEDED DEFECT B03: cancelled orders can be revived
    return new in allowed


# ------------------------------------------------------------------ usernames

def username_key(name):
    """Uniqueness key for a username."""
    if bug("B05"):
        return name  # SEEDED DEFECT B05: no Unicode normalisation, NFC and NFD forms are "different"
    return unicodedata.normalize("NFKC", name).casefold().strip()


# --------------------------------------------------------------- delivery date

def _first_sunday(year, month):
    d = date(year, month, 1)
    return d + timedelta(days=(6 - d.weekday()) % 7)


class Sydney(tzinfo):
    """Tiny Australia/Sydney zone so the app needs no system tz database.
    DST: from first Sunday in October 02:00 to first Sunday in April 03:00."""

    def _is_dst(self, dt):
        n = dt.replace(tzinfo=None)
        end = datetime.combine(_first_sunday(n.year, 4), datetime.min.time()) + timedelta(hours=3)
        start = datetime.combine(_first_sunday(n.year, 10), datetime.min.time()) + timedelta(hours=2)
        return n < end or n >= start

    def utcoffset(self, dt):
        return timedelta(hours=11 if self._is_dst(dt) else 10)

    def dst(self, dt):
        return timedelta(hours=1 if self._is_dst(dt) else 0)

    def tzname(self, dt):
        return "AEDT" if self._is_dst(dt) else "AEST"


ZONES = {"UTC": timezone.utc, "Australia/Sydney": Sydney()}


def delivery_date(ship_date, days, zone_name):
    """Spec: delivery is `days` calendar days after the ship date, in the
    customer's local calendar (midnight to midnight)."""
    if zone_name not in ZONES:
        raise ShopError("unsupported tz; use one of: " + ", ".join(sorted(ZONES)))
    if days < 0 or days > 60:
        raise ShopError("days must be between 0 and 60")
    tz = ZONES[zone_name]
    if bug("B06"):
        # SEEDED DEFECT B06: adds 24h * days of elapsed time, so a DST change moves the local date
        start = datetime.combine(ship_date, datetime.min.time(), tzinfo=tz)
        result = (start.astimezone(timezone.utc) + timedelta(hours=24 * days)).astimezone(tz)
        return result.date()
    return ship_date + timedelta(days=days)


# ---------------------------------------------------------------- downstream

class DownstreamTimeout(DownstreamError):
    pass


def carrier_quote(product_id, attempt, timeout=None):
    """Stub carrier API. The first attempt of every request hangs for 1.5 s
    (then fails); later attempts succeed. A caller that sets a timeout gives up
    earlier; a caller that never retries sees the failure."""
    if attempt == 0:
        wait = 1.5 if timeout is None else min(1.5, timeout)
        time.sleep(wait)
        raise DownstreamTimeout("carrier did not answer in time")
    return {"carrier": "stub-post", "cents": 500 + 5 * product_id}


def shipping_quote(product_id):
    if bug("B14"):
        # SEEDED DEFECT B14: no timeout and no retry, one hung call fails the request
        return carrier_quote(product_id, 0)
    last = None
    for attempt in range(3):
        try:
            return carrier_quote(product_id, attempt, timeout=0.2)
        except DownstreamTimeout as exc:
            last = exc
            time.sleep(0.05 * (2 ** attempt))
    raise last


# --------------------------------------------------------------------- reports

def sales_summary(rows):
    """Aggregate `rows` synthetic order lines. Lookup of each row's price is a
    simulated 2 ms database call; the clean build batches them into one."""
    if rows < 1 or rows > 2000:
        raise ShopError("rows must be between 1 and 2000")
    if bug("B13"):
        for _ in range(rows):
            time.sleep(0.002)  # SEEDED DEFECT B13: one simulated query per row (N+1), latency grows with rows
    else:
        time.sleep(0.002)
    return {"rows": rows, "total_cents": sum((i % 7 + 1) * 100 for i in range(rows))}


# ----------------------------------------------------------------------- store

def _hash_pw(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 2000)


class Store:
    """In-memory data. Toy credentials only: alice/alicepw1, bob/bobpw1, carol/carolpw1."""

    def __init__(self):
        self.lock = threading.Lock()
        self.products = {p[0]: {"id": p[0], "name": p[1], "price_cents": p[2], "stock": p[3]}
                         for p in PRODUCTS}
        self.users = {}
        self.sessions = {}
        self.failures = {}
        self.orders = {}
        self._next_order = 1
        for name, pw in (("alice", "alicepw1"), ("bob", "bobpw1"), ("carol", "carolpw1")):
            self.register(name, pw)
        self.create_order("bob", 2, 3)  # order 1 belongs to bob

    def list_products(self):
        return [dict(p) for p in self.products.values()]

    def get_product(self, pid):
        if pid not in self.products:
            raise NotFound("no such product")
        return dict(self.products[pid])

    # users and sessions
    def register(self, username, password):
        if not 3 <= len(username) <= 32 or len(password) < 6:
            raise ShopError("username needs 3-32 characters and password at least 6")
        key = username_key(username)
        with self.lock:
            if key in self.users:
                raise Conflict("username already taken")
            salt = secrets.token_bytes(8)
            self.users[key] = {"username": username, "salt": salt, "hash": _hash_pw(password, salt)}
        return username

    def attempt_login(self, username, password):
        key = username_key(username)
        now = time.time()
        recent = [t for t in self.failures.get(key, []) if now - t < LOGIN_WINDOW_S]
        if not bug("B12") and len(recent) >= LOGIN_MAX_FAILS:
            # (clean build) lock out further attempts for the rest of the window
            raise TooManyRequests("too many failed logins", int(LOGIN_WINDOW_S - (now - recent[0])) + 1)
        user = self.users.get(key)
        ok = user is not None and hmac.compare_digest(user["hash"], _hash_pw(password, user["salt"]))
        if not ok:
            # SEEDED DEFECT B12: the failure counter is kept but never enforced (see check above)
            recent.append(now)
            self.failures[key] = recent
            raise Unauthorized("invalid credentials")
        self.failures.pop(key, None)
        token = secrets.token_hex(16)
        self.sessions[token] = user["username"]
        return token

    def user_for_token(self, token):
        return self.sessions.get(token)

    # orders
    def reserve_stock(self, pid, qty):
        p = self.products[pid]
        if bug("B07"):
            stock = p["stock"]  # SEEDED DEFECT B07: read-modify-write with no lock, concurrent orders oversell
            if stock < qty:
                raise Conflict("insufficient stock")
            time.sleep(0.05)
            p["stock"] = stock - qty
            return
        with self.lock:
            if p["stock"] < qty:
                raise Conflict("insufficient stock")
            p["stock"] -= qty

    def create_order(self, username, pid, qty):
        product = self.get_product(pid)
        validate_quantity(qty)
        self.reserve_stock(pid, qty)
        quote = price_quote(product["price_cents"], qty)
        with self.lock:
            oid = self._next_order
            self._next_order += 1
            self.orders[oid] = {"id": oid, "user": username, "product_id": pid,
                                "quantity": qty, "total_cents": quote["total_cents"],
                                "status": "pending"}
        return dict(self.orders[oid])

    def order_for(self, order_id, username):
        order = self.orders.get(order_id)
        if order is None:
            raise NotFound("no such order")
        if not bug("B08") and order["user"] != username:
            # SEEDED DEFECT B08: this ownership check is skipped, any logged-in user can read or change any order (IDOR)
            raise Forbidden("not your order")
        return order

    def set_status(self, order_id, username, new_status):
        order = self.order_for(order_id, username)
        with self.lock:
            if not transition_allowed(order["status"], new_status):
                raise Conflict("cannot move order from %s to %s" % (order["status"], new_status))
            order["status"] = new_status
        return dict(order)

    def orders_of(self, username):
        return [dict(o) for o in self.orders.values() if o["user"] == username]
