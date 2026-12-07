#!/usr/bin/env python3
"""Hard toy shop web service (JSON API plus HTML pages) for QA practice.

*** WARNING: THIS APP CONTAINS DELIBERATE DEFECTS AND SECURITY HOLES. ***
*** It binds to 127.0.0.1 only and has no option to bind elsewhere.    ***
*** NEVER expose it to a network, a container port map or a tunnel.    ***

Usage: BUGS=all|none|H01,H07 python3 server.py [--port 8766]   (--port 0 picks a free port)
Python 3 standard library only. Seeded defects are marked `# SEEDED DEFECT <id>`.
"""
import argparse
import html
import json
import re
import sys
import traceback
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import shophard
from shophard import bug

HOST = "127.0.0.1"  # fixed on purpose
STORE = None  # created in main() after BUGS is validated

BANNER = """\
********************************************************************
*  HARD TOY SHOP: DELIBERATELY BUGGY PRACTICE APP FOR QA TESTING   *
*  Contains seeded defects and security holes. Bound to 127.0.0.1  *
*  ONLY. NEVER expose it to a network. Authorised testing of this  *
*  local app only.                                                 *
********************************************************************"""

COMMON_HEADERS = {"X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"}


class HttpError(Exception):
    def __init__(self, status, message, headers=None):
        super().__init__(message)
        self.status, self.message, self.headers = status, message, headers or {}


def money(cents):
    return "%d.%02d AUD" % (cents // 100, cents % 100)


def order_json(order):
    """Public shape of an order. Spec: ids are strings (they are larger than 2^53)."""
    out = dict(order)
    out["reference"] = "ORD-%d" % order["id"]  # exact text form of the id
    if bug("H12"):
        # SEEDED DEFECT H12: the id goes out as a JSON number via a float, so ids above 2^53 lose precision
        out["id"] = float(order["id"])
    else:
        out["id"] = str(order["id"])
    return out


# ------------------------------------------------------------------ HTML pages

STYLE = ("body{font-family:sans-serif;margin:1rem;max-width:60rem;color:#1a1a1a}"
         ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(8rem,1fr));gap:.5rem}"
         ".card{border:1px solid #888;padding:.5rem}"
         ".btn{color:#fff;background:#0b5cad;border:1px solid #555;padding:.4rem .8rem}"
         ".dlg{position:fixed;top:20%;left:20%;right:20%;background:#fff;border:2px solid #333;padding:1rem}"
         "label{display:block;margin:.4rem 0 .1rem}")


def page(title, body, script=""):
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<title>%s</title><style>%s</style></head><body>"
            "<p><a href=\"/\">Shop</a> | <a href=\"/checkout\">Checkout</a></p>%s%s</body></html>"
            % (html.escape(title), STYLE, body, ("<script>%s</script>" % script) if script else ""))


def home_page(q=""):
    hits = STORE.search(q) if q else STORE.list_products()
    cards = "".join("<div class=\"card\"><strong>%s</strong><br>%s</div>"
                    % (html.escape(p["name"]), money(p["price_cents"])) for p in hits)
    return page("Hard Toy Shop", (
        "<h1>Hard Toy Shop</h1><form action=\"/\" method=\"get\"><label for=\"q\">Search products</label>"
        "<input id=\"q\" name=\"q\" type=\"search\" value=\"%s\"><button class=\"btn\" type=\"submit\">Search</button></form>"
        "<h2>%s</h2><div class=\"grid\">%s</div>" % (html.escape(q), "Results" if q else "Products", cards or "No results")))


CHECKOUT_JS = """
var tok=null;
function out(t){document.getElementById('out').textContent=t;}
document.getElementById('login').addEventListener('submit',function(e){e.preventDefault();
 fetch('/api/login',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({username:document.getElementById('u').value,password:document.getElementById('p').value})})
 .then(function(r){return r.json();}).then(function(j){tok=j.token;out(j.token?'Logged in':'Login failed');});});
function openConfirm(){var d=document.getElementById('confirm');d.hidden=false;%FOCUS%}
function closeConfirm(){document.getElementById('confirm').hidden=true;}
document.getElementById('review').addEventListener('click',function(){
 document.getElementById('confirm-text').textContent='Order '+document.getElementById('qty').value+' x product '+document.getElementById('pid').value;
 openConfirm();});
document.getElementById('confirm-no').addEventListener('click',closeConfirm);
document.addEventListener('keydown',function(e){if(e.key==='Escape')closeConfirm();});
document.getElementById('confirm-yes').addEventListener('click',function(){closeConfirm();
 var coupons=document.getElementById('coupons').value.split(',').map(function(s){return s.trim();}).filter(Boolean);
 fetch('/api/orders',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+tok},
  body:JSON.stringify({product_id:+document.getElementById('pid').value,quantity:+document.getElementById('qty').value,
  coupons:coupons,notes:document.getElementById('notes').value})})
 .then(function(r){return r.json();}).then(function(j){out(j.id?('Order '+j.id+' total '+j.total_cents+' cents'):(j.error||'failed'));});});
"""


def checkout_page():
    if bug("H14"):
        # SEEDED DEFECT H14: the dialog is a bare div (no role=dialog, no aria-modal) and focus never moves into it
        dialog_attrs, focus = "", ""
    else:
        dialog_attrs = " role=\"dialog\" aria-modal=\"true\" aria-labelledby=\"confirm-title\""
        focus = "document.getElementById('confirm-yes').focus();"
    body = (
        "<h1>Checkout</h1><h2>Log in</h2><form id=\"login\">"
        "<label for=\"u\">Username</label><input id=\"u\" name=\"username\">"
        "<label for=\"p\">Password</label><input id=\"p\" name=\"password\" type=\"password\">"
        "<button class=\"btn\" type=\"submit\">Log in</button></form>"
        "<h2>Order</h2><label for=\"pid\">Product number</label><input id=\"pid\" value=\"1\">"
        "<label for=\"qty\">Quantity</label><input id=\"qty\" value=\"1\">"
        "<label for=\"coupons\">Coupon codes (comma separated)</label><input id=\"coupons\">"
        "<label for=\"notes\">Order notes</label><input id=\"notes\" maxlength=\"200\">"
        "<p><button class=\"btn\" id=\"review\" type=\"button\">Review order</button></p>"
        "<p id=\"out\" role=\"status\"></p>"
        "<div id=\"confirm\" class=\"dlg\"%s hidden><h2 id=\"confirm-title\">Confirm your order</h2>"
        "<p id=\"confirm-text\"></p><button class=\"btn\" id=\"confirm-yes\" type=\"button\">Place order</button> "
        "<button class=\"btn\" id=\"confirm-no\" type=\"button\">Cancel</button></div>" % dialog_attrs)
    return page("Checkout", body, CHECKOUT_JS.replace("%FOCUS%", focus))


def order_page(order):
    notes = order["notes"]
    if not bug("H05"):
        notes = html.escape(notes)
    # SEEDED DEFECT H05: with the bug on, the stored notes are written into the page without HTML escaping
    return page("Order %s" % order["id"], (
        "<h1>Order %d</h1><p>Status: %s</p><p>Product %d x %d</p><p>Total: %s</p>"
        "<h2>Notes</h2><div class=\"notes\">%s</div>"
        % (order["id"], html.escape(order["status"]), order["product_id"], order["quantity"],
           money(order["total_cents"]), notes)))


# --------------------------------------------------------------------- handler

def _int(value, name):
    try:
        if isinstance(value, bool):
            raise ValueError
        return int(value)
    except (TypeError, ValueError):
        raise shophard.ShopError("%s must be a whole number" % name)


class Handler(BaseHTTPRequestHandler):
    server_version = "HardToyShop/1.0"
    protocol_version = "HTTP/1.0"

    def log_message(self, fmt, *args):
        if self.server.verbose:
            sys.stderr.write("%s %s\n" % (self.command, self.path))

    def _send(self, status, body, ctype="application/json", headers=None):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        out = dict(COMMON_HEADERS)
        out["Cache-Control"] = "no-store"
        out.update(headers or {})
        for k, v in out.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, status, obj, headers=None):
        self._send(status, json.dumps(obj), headers=headers)

    def _read_body(self, strict=True):
        if strict:
            origin = self.headers.get("Origin")
            if origin and urlsplit(origin).netloc != self.headers.get("Host", ""):
                raise HttpError(403, "cross-origin request refused")
            if "application/json" not in self.headers.get("Content-Type", ""):
                raise HttpError(415, "Content-Type must be application/json")
        length = int(self.headers.get("Content-Length") or 0)
        if length > 65536:
            raise HttpError(413, "body too large")
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return {}
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            raise HttpError(400, "invalid JSON body")
        if not isinstance(data, dict):
            raise HttpError(400, "JSON body must be an object")
        return data

    def _token(self):
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            return auth[7:].strip()
        cookie = SimpleCookie(self.headers.get("Cookie", ""))
        return cookie["session"].value if "session" in cookie else None

    def _session_user(self):
        token = self._token()
        user = STORE.user_for_token(token) if token else None
        if user is None:
            raise HttpError(401, "login required")
        return user

    def _admin(self):
        if bug("H04") and self.headers.get("X-Role", "").lower() == "admin":
            # SEEDED DEFECT H04: a client-supplied X-Role header is trusted and the session check is skipped
            return {"name": "admin", "role": "admin"}
        user = self._session_user()
        if user["role"] != "admin":
            raise HttpError(403, "admin only")
        return user

    def _client_key(self):
        if bug("H07"):
            # SEEDED DEFECT H07: the login throttle is keyed on a client-controlled header, so changing it resets the counter
            return self.headers.get("X-Forwarded-For") or self.client_address[0]
        return self.client_address[0]

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    do_HEAD = do_GET

    def _dispatch(self, method):
        parts = urlsplit(self.path)
        query = {k: v[0] for k, v in parse_qs(parts.query).items()}
        try:
            self._route(method, parts.path, query)
        except HttpError as exc:
            self._json(exc.status, {"error": exc.message}, exc.headers)
        except shophard.TooManyRequests as exc:
            self._json(429, {"error": str(exc)}, {"Retry-After": str(exc.retry_after)})
        except shophard.ShopError as exc:
            self._json(exc.status, {"error": str(exc)})
        except Exception:  # unexpected
            traceback.print_exc()
            self._json(500, {"error": "internal error"})

    def _coupons(self, raw):
        if raw is None or raw == "":
            return []
        if isinstance(raw, str):
            return [c for c in raw.split(",") if c.strip()]
        if isinstance(raw, list) and all(isinstance(c, str) for c in raw):
            return raw
        raise shophard.ShopError("coupons must be a list of codes")

    def _route(self, method, path, q):
        if method == "GET":
            if path == "/":
                return self._send(200, home_page(q.get("q", "")), "text/html")
            if path == "/checkout":
                return self._send(200, checkout_page(), "text/html")
            m = re.fullmatch(r"/orders/(\d+)", path)
            if m:
                return self._send(200, order_page(STORE.order_for(int(m.group(1)), self._session_user())), "text/html")
            if path in ("/api", "/api/"):
                return self._json(200, {"notes": "order ids are strings; money is integer cents",
                                        "routes": [
                    "GET /api/health", "GET /api/products", "GET /api/products/<id>",
                    "GET /api/search?q=", "GET /api/price?product=&qty=&coupons=A,B",
                    "POST /api/register", "POST /api/login", "POST /api/logout",
                    "POST /api/coupons/gift", "GET /api/cart", "POST /api/cart",
                    "GET /api/orders", "POST /api/orders", "GET /api/orders/<id>",
                    "POST /api/orders/<id>/pay (optional simulate: outage)",
                    "GET /api/admin/orders", "GET /stub/attempts?ref=",
                    "GET /", "GET /checkout", "GET /orders/<id>"]})
            if path == "/api/health":
                return self._json(200, {"status": "ok"})
            if path == "/api/products":
                return self._json(200, {"items": STORE.list_products()})
            m = re.fullmatch(r"/api/products/(\d+)", path)
            if m:
                return self._json(200, STORE.get_product(int(m.group(1))))
            if path == "/api/search":
                return self._json(200, {"query": q.get("q", ""), "items": STORE.search(q.get("q", ""))})
            if path == "/api/price":
                product = STORE.get_product(_int(q.get("product"), "product"))
                return self._json(200, STORE.quote(product, _int(q.get("qty", 1), "qty"),
                                                   self._coupons(q.get("coupons"))))
            if path == "/api/cart":
                headers = {}
                if bug("H11"):
                    # SEEDED DEFECT H11: a per-user cart is marked publicly cacheable for an hour
                    headers["Cache-Control"] = "public, max-age=3600"
                return self._json(200, STORE.cart_of(self._session_user()), headers)
            if path == "/api/orders":
                return self._json(200, {"orders": [order_json(o) for o in STORE.orders_of(self._session_user())]})
            m = re.fullmatch(r"/api/orders/(\d+)", path)
            if m:
                return self._json(200, order_json(STORE.order_for(int(m.group(1)), self._session_user())))
            if path == "/api/admin/orders":
                self._admin()
                return self._json(200, {"orders": [order_json(o) for o in STORE.all_orders()]})
            if path == "/stub/attempts":
                return self._json(200, STORE.stub_attempts(q.get("ref", "")))
        elif method == "POST":
            if path == "/api/register":
                body = self._read_body()
                name = STORE.register(str(body.get("username", "")), str(body.get("password", "")))
                return self._json(201, {"username": name})
            if path == "/api/login":
                body = self._read_body()
                token = STORE.attempt_login(str(body.get("username", "")), str(body.get("password", "")),
                                            self._client_key())
                return self._json(200, {"ok": True, "token": token},
                                  {"Set-Cookie": "session=%s; Path=/; HttpOnly; SameSite=Lax" % token})
            if path == "/api/logout":
                token = self._token()
                if token:
                    STORE.logout(token)
                return self._json(200, {"ok": True}, {"Set-Cookie": "session=; Path=/; Max-Age=0"})
            if path == "/api/coupons/gift":
                self._session_user()
                self._read_body()
                return self._json(201, STORE.issue_gift_code())
            if path == "/api/cart":
                user = self._session_user()
                body = self._read_body()
                return self._json(200, STORE.cart_add(user, _int(body.get("product_id"), "product_id"),
                                                      _int(body.get("quantity", 1), "quantity")))
            if path == "/api/orders":
                user = self._session_user()
                # SEEDED DEFECT H10: for this route only, no Origin check and no Content-Type check (a text/plain form post is accepted)
                body = self._read_body(strict=not bug("H10"))
                order = STORE.create_order(
                    user, _int(body.get("product_id"), "product_id"),
                    _int(body.get("quantity"), "quantity"), self._coupons(body.get("coupons")),
                    body.get("notes", ""))
                return self._json(201, order_json(order))
            m = re.fullmatch(r"/api/orders/(\d+)/pay", path)
            if m:
                user = self._session_user()
                body = self._read_body()
                return self._json(200, STORE.pay(STORE.order_for(int(m.group(1)), user), body.get("simulate")))
            if path == "/stub/payments":
                body = self._read_body()
                status = STORE.stub_charge(str(body.get("ref", "")), str(body.get("mode", "ok")))
                return self._json(status, {"status": "approved" if status == 200 else "unavailable"})
        raise HttpError(404, "not found")


class Server(ThreadingHTTPServer):
    daemon_threads = True
    verbose = False


def main(argv=None):
    ap = argparse.ArgumentParser(description="Hard toy shop (deliberately buggy). Binds to 127.0.0.1 only.")
    ap.add_argument("--port", type=int, default=8766, help="port on 127.0.0.1 (0 = pick a free one)")
    ap.add_argument("--verbose", action="store_true", help="log requests to stderr")
    args = ap.parse_args(argv)
    global STORE
    try:
        enabled = sorted(shophard.active_bugs())
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    STORE = shophard.Store()
    srv = Server((HOST, args.port), Handler)
    srv.verbose = args.verbose
    shophard.STUB_PORT = srv.server_address[1]
    print(BANNER, flush=True)
    print("BUGS build: %s" % (",".join(enabled) if enabled else "none (CLEAN build)"), flush=True)
    print("READY http://%s:%d" % (HOST, srv.server_address[1]), flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
