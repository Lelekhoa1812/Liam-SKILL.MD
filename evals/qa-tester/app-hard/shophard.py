"""Hard toy shop library: catalogue, pricing, coupons, orders, users, cart, payment stub client.

WARNING: this module contains DELIBERATE DEFECTS for QA practice. Each one is
behind the BUGS environment variable and marked `# SEEDED DEFECT <id>`.
BUGS=none gives the clean build, BUGS=all (the default) switches on all 12,
BUGS=H01,H07 switches on a chosen few. Python 3 standard library only.

Money is integer cents everywhere. Spec: percentage coupons stack up to a total
of MAX_DISCOUNT_PCT percent; tax is 10 percent of the discounted amount, rounded
half-up to a whole cent; total = net + tax.
"""
import hashlib
import http.client
import json
import os
import secrets
import threading
import time
import unicodedata

ALL_BUGS = ("H01", "H02", "H04", "H05", "H07", "H08", "H10", "H11", "H12", "H13", "H14", "H16")
MAX_QTY = 100
MAX_DISCOUNT_PCT = 30
MAX_COUPONS = 2
TAX_PCT = 10
LOGIN_WINDOW_S = 60
LOGIN_MAX_FAILS = 5
ORDER_ID_BASE = 2 ** 53 + 1  # odd, above the largest integer a double holds exactly
PAY_MAX_ATTEMPTS = 3
PAY_BACKOFF_S = 0.1
STUB_PORT = None  # set by server.main(): the stub lives on the same loopback server

PERCENT_COUPONS = {"SAVE10": 10, "SAVE20": 20, "WELCOME15": 15}
GIFT_PCT = 25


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
    (1, "Notebook A5", 1000), (2, "Café mug", 1250), (3, "Sticker sheet", 335),
    (4, "Crème brûlée candle", 2495), (5, "Piñata kit", 1895),
    (6, "Desk lamp", 4995), (7, "Ballpoint pen", 250), (8, "Jalapeño hot sauce", 895),
]


def _nfc_fold(text):
    return unicodedata.normalize("NFC", text).casefold()


def half_up(numerator, denominator):
    """Integer division rounded half-up, no floats."""
    return (2 * numerator + denominator) // (2 * denominator)


def validate_quantity(qty):
    if qty < 1 or qty > MAX_QTY:
        raise ShopError("quantity must be a whole number from 1 to %d" % MAX_QTY)
    return qty


def hash_password(password, salt):
    return hashlib.sha256((salt + password).encode("utf-8")).hexdigest()


class Store:
    def __init__(self):
        self.lock = threading.RLock()
        self.products = [{"id": i, "name": n, "price_cents": p} for i, n, p in PRODUCTS]
        self.users = {}
        self.tokens = {}
        self.orders = {}
        self.carts = {}
        self.next_order_id = ORDER_ID_BASE
        self.gift_codes = {}        # code -> {"used": bool}
        self.used_gift = set()
        self.login_fails = {}       # (client key, username) -> [timestamps]
        self.pay_attempts = {}      # ref -> [timestamps]
        self.register("alice", "alicepw1")
        self.register("bob", "bobpw1")
        self.register("admin", secrets.token_hex(8), role="admin")

    # ------------------------------------------------------------ users
    def register(self, username, password, role="user"):
        if not (3 <= len(username) <= 32) or len(password) < 6:
            raise ShopError("username needs 3-32 characters and password at least 6")
        with self.lock:
            if username in self.users:
                raise Conflict("username taken")
            salt = secrets.token_hex(4)
            self.users[username] = {"name": username, "salt": salt, "role": role,
                                    "hash": hash_password(password, salt)}
        return username

    def attempt_login(self, username, password, client_key):
        key = (client_key, username)
        now = time.time()
        with self.lock:
            fails = [t for t in self.login_fails.get(key, []) if now - t < LOGIN_WINDOW_S]
            self.login_fails[key] = fails
            if len(fails) >= LOGIN_MAX_FAILS:
                raise TooManyRequests("too many failed logins, try again later",
                                      int(LOGIN_WINDOW_S - (now - fails[0])) + 1)
            user = self.users.get(username)
            if user is None or hash_password(password, user["salt"]) != user["hash"]:
                fails.append(now)
                raise Unauthorized("invalid credentials")
            token = secrets.token_hex(16)
            self.tokens[token] = username
            return token

    def user_for_token(self, token):
        name = self.tokens.get(token)
        return self.users.get(name) if name else None

    def logout(self, token):
        self.tokens.pop(token, None)

    # --------------------------------------------------------- catalogue
    def list_products(self):
        return list(self.products)

    def get_product(self, pid):
        for p in self.products:
            if p["id"] == pid:
                return p
        raise NotFound("no such product")

    def search(self, q):
        if bug("H08"):
            # SEEDED DEFECT H08: byte-exact comparison, so a decomposed (NFD) query never matches the composed (NFC) name
            needle = q.lower().encode("utf-8")
            return [p for p in self.products if needle in p["name"].lower().encode("utf-8")]
        needle = _nfc_fold(q)
        return [p for p in self.products if needle in _nfc_fold(p["name"])]

    # ----------------------------------------------------------- coupons
    def issue_gift_code(self):
        code = "GIFT-" + secrets.token_hex(3).upper()
        with self.lock:
            self.gift_codes[code] = {"pct": GIFT_PCT}
        return {"code": code, "percent": GIFT_PCT, "single_use": True}

    def _coupon_pct(self, code):
        if code in PERCENT_COUPONS:
            return PERCENT_COUPONS[code]
        if code in self.gift_codes:
            if code in self.used_gift:
                raise Conflict("coupon %s has already been used" % code)
            return self.gift_codes[code]["pct"]
        raise ShopError("unknown coupon %s" % code)

    def _redeem_gift(self, code):
        """Mark a single-use code as used. Raises Conflict if it already was."""
        if bug("H13"):
            # SEEDED DEFECT H13: check and write are separate steps with a gap and no lock, so concurrent redemptions both succeed
            if code in self.used_gift:
                raise Conflict("coupon %s has already been used" % code)
            time.sleep(0.15)
            self.used_gift.add(code)
            return
        with self.lock:
            if code in self.used_gift:
                raise Conflict("coupon %s has already been used" % code)
            self.used_gift.add(code)

    # ------------------------------------------------------------ pricing
    def quote(self, product, qty, codes):
        validate_quantity(qty)
        codes = [str(c).strip().upper() for c in codes if str(c).strip()]
        if len(codes) != len(set(codes)):
            raise ShopError("the same coupon cannot be applied twice")
        if len(codes) > MAX_COUPONS:
            raise ShopError("at most %d coupons per order" % MAX_COUPONS)
        pcts = [self._coupon_pct(c) for c in codes]
        subtotal = product["price_cents"] * qty
        if bug("H01"):
            # SEEDED DEFECT H01: the 30 percent cap is applied to each coupon on its own, not to the stacked total
            pct = sum(min(p, MAX_DISCOUNT_PCT) for p in pcts)
        else:
            pct = min(sum(pcts), MAX_DISCOUNT_PCT)
        discount = half_up(subtotal * pct, 100)
        net = subtotal - discount
        if bug("H02"):
            # SEEDED DEFECT H02: float arithmetic and truncation instead of integer half-up, so half-cent amounts land a cent low
            total = int(net * (1 + TAX_PCT / 100))
            tax = total - net
        else:
            tax = half_up(net * TAX_PCT, 100)
            total = net + tax
        return {"product_id": product["id"], "quantity": qty, "coupons": codes,
                "subtotal_cents": subtotal, "discount_percent": pct, "discount_cents": discount,
                "net_cents": net, "tax_cents": tax, "total_cents": total}

    # ------------------------------------------------------------- orders
    def create_order(self, user, product_id, qty, codes, notes):
        if not isinstance(notes, str) or len(notes) > 200:
            raise ShopError("notes must be text of at most 200 characters")
        q = self.quote(self.get_product(product_id), qty, codes)
        for c in q["coupons"]:
            if c in self.gift_codes:
                self._redeem_gift(c)
        with self.lock:
            oid = self.next_order_id
            self.next_order_id += 2
            order = dict(q, id=oid, user=user["name"], notes=notes, status="pending")
            self.orders[oid] = order
        return order

    def orders_of(self, user):
        return [o for o in self.orders.values() if o["user"] == user["name"]]

    def order_for(self, oid, user):
        order = self.orders.get(oid)
        if order is None or order["user"] != user["name"]:
            raise NotFound("no such order")
        return order

    def all_orders(self):
        return list(self.orders.values())

    # --------------------------------------------------------------- cart
    def cart_add(self, user, product_id, qty):
        self.get_product(product_id)
        validate_quantity(qty)
        with self.lock:
            cart = self.carts.setdefault(user["name"], [])
            cart.append({"product_id": product_id, "quantity": qty})
        return self.cart_of(user)

    def cart_of(self, user):
        return {"user": user["name"], "items": list(self.carts.get(user["name"], []))}

    # ------------------------------------------------------------ payment
    def stub_charge(self, ref, mode):
        """The payment provider stub: records the attempt, 503 when mode is 'outage'."""
        with self.lock:
            self.pay_attempts.setdefault(ref, []).append(time.time())
        return 503 if mode == "outage" else 200

    def stub_attempts(self, ref):
        ts = self.pay_attempts.get(ref, [])
        return {"ref": ref, "attempts": len(ts),
                "gaps_ms": [int((b - a) * 1000) for a, b in zip(ts, ts[1:])]}

    def pay(self, order, simulate):
        if order["status"] != "pending":
            raise Conflict("order is not pending")
        ref = "pay-%d-%s" % (order["id"], secrets.token_hex(3))
        mode = "outage" if simulate == "outage" else "ok"
        if bug("H16"):
            # SEEDED DEFECT H16: five immediate retries on 503, no delay and no backoff
            attempts, delay = 6, 0.0
        else:
            attempts, delay = PAY_MAX_ATTEMPTS, PAY_BACKOFF_S
        status = 0
        for n in range(attempts):
            status = self._call_stub(ref, mode)
            if status != 503:
                break
            if n < attempts - 1 and delay:
                time.sleep(delay * (2 ** n))
        if status != 200:
            raise DownstreamError("payment provider unavailable (ref %s)" % ref)
        with self.lock:
            order["status"] = "paid"
        return {"order_id": str(order["id"]), "status": "paid", "ref": ref}

    @staticmethod
    def _call_stub(ref, mode):
        conn = http.client.HTTPConnection("127.0.0.1", STUB_PORT, timeout=5)
        try:
            conn.request("POST", "/stub/payments", body=json.dumps({"ref": ref, "mode": mode}),
                         headers={"Content-Type": "application/json"})
            resp = conn.getresponse()
            resp.read()
            return resp.status
        finally:
            conn.close()
