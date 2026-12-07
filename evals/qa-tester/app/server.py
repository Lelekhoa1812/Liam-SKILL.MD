#!/usr/bin/env python3
"""Toy shop web service (JSON API plus two HTML pages) for QA practice.

*** WARNING: THIS APP CONTAINS DELIBERATE DEFECTS AND SECURITY HOLES. ***
*** It binds to 127.0.0.1 only and has no option to bind elsewhere.    ***
*** NEVER expose it to a network, a container port map or a tunnel.    ***

Usage: BUGS=all|none|B01,B07 python3 server.py [--port 8765]   (--port 0 picks a free port)
Python 3 standard library only. Seeded defects are marked `# SEEDED DEFECT <id>`.
"""
import argparse
import html
import json
import re
import sys
import traceback
from datetime import date
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import shoplib
from shoplib import bug

HOST = "127.0.0.1"  # fixed on purpose
STORE = None  # created in main() after BUGS is validated

BANNER = """\
********************************************************************
*  TOY SHOP: DELIBERATELY BUGGY PRACTICE APP FOR QA TESTING        *
*  Contains seeded defects and security holes. Bound to 127.0.0.1  *
*  ONLY. NEVER expose it to a network. Authorised testing of this  *
*  local app only.                                                 *
********************************************************************"""

SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


class HttpError(Exception):
    def __init__(self, status, message, headers=None):
        super().__init__(message)
        self.status, self.message, self.headers = status, message, headers or {}


def error_body(exc):
    """JSON for an unexpected error."""
    if bug("B18"):
        # SEEDED DEFECT B18: the full traceback, including internal file paths, goes to the client
        return {"error": "internal error", "detail": str(exc),
                "trace": traceback.format_exc()}
    return {"error": "internal error"}


# ------------------------------------------------------------------ HTML pages

def css():
    btn_fg, btn_bg = "#ffffff", "#0b5cad"
    min_width = ""
    if bug("B16"):
        btn_fg, btn_bg = "#9aa5b1", "#ffffff"  # SEEDED DEFECT B16: about 2.5:1 contrast, needs 4.5:1
    if bug("B17"):
        min_width = "min-width:520px;"  # SEEDED DEFECT B17: forces horizontal scrolling at 320 CSS px
    return (
        ":root{--btn-fg:%s;--btn-bg:%s;--text:#1a1a1a}"
        "body{font-family:sans-serif;margin:1rem;color:var(--text);max-width:60rem}"
        ".grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(8rem,1fr));gap:.5rem;%s}"
        ".card{border:1px solid #888;padding:.5rem}"
        ".btn{color:var(--btn-fg);background:var(--btn-bg);border:1px solid #555;padding:.4rem .8rem}"
        "label{display:block;margin:.4rem 0 .1rem}"
    ) % (btn_fg, btn_bg, min_width)


def page(title, body):
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<title>%s</title><style>%s</style></head><body>"
            "<p><a href=\"/\">Shop</a> | <a href=\"/checkout\">Checkout</a></p>%s</body></html>"
            % (html.escape(title), css(), body))


def home_page():
    cards = "".join(
        "<div class=\"card\"><strong>%s</strong><br>%d.%02d AUD<br>stock %d</div>"
        % (html.escape(p["name"]), p["price_cents"] // 100, p["price_cents"] % 100, p["stock"])
        for p in STORE.list_products()[:8])
    if bug("B15"):
        # SEEDED DEFECT B15: the search input has no label and no aria-label (placeholder only)
        search = "<input id=\"q\" name=\"q\" type=\"search\" placeholder=\"Search products\">"
    else:
        search = ("<label for=\"q\">Search products</label>"
                  "<input id=\"q\" name=\"q\" type=\"search\">")
    return page("Toy Shop", "<h1>Toy Shop</h1><form action=\"/search\" method=\"get\">%s"
                "<button class=\"btn\" type=\"submit\">Search</button></form>"
                "<h2>Featured</h2><div class=\"grid\">%s</div>" % (search, cards))


def checkout_page():
    return page("Checkout", (
        "<h1>Checkout</h1><h2>Log in</h2><form action=\"/api/login\" method=\"post\">"
        "<label for=\"u\">Username</label><input id=\"u\" name=\"username\">"
        "<label for=\"p\">Password</label><input id=\"p\" name=\"password\" type=\"password\">"
        "<button class=\"btn\" type=\"submit\">Log in</button></form>"
        "<h2>Price check</h2><form action=\"/api/price\" method=\"get\">"
        "<label for=\"pid\">Product number</label><input id=\"pid\" name=\"product\" value=\"1\">"
        "<label for=\"qty\">Quantity</label><input id=\"qty\" name=\"qty\" value=\"1\">"
        "<button class=\"btn\" type=\"submit\">Get price</button></form>"))


def search_page(q):
    needle = q.lower()
    hits = [p for p in STORE.list_products() if needle in p["name"].lower()]
    shown = q if bug("B09") else html.escape(q)  # SEEDED DEFECT B09: query echoed without HTML escaping (reflected XSS)
    items = "".join("<li>%s</li>" % html.escape(p["name"]) for p in hits) or "<li>No results</li>"
    return page("Search", "<h1>Results for %s</h1><ul>%s</ul>" % (shown, items))


# --------------------------------------------------------------------- handler

def _int(value, name):
    try:
        if isinstance(value, bool):
            raise ValueError
        return int(value)
    except (TypeError, ValueError):
        raise shoplib.ShopError("%s must be a whole number" % name)


class Handler(BaseHTTPRequestHandler):
    server_version = "ToyShop/1.0"
    protocol_version = "HTTP/1.0"

    def log_message(self, fmt, *args):
        if self.server.verbose:
            sys.stderr.write("%s %s\n" % (self.command, self.path))

    # response helpers
    def _send(self, status, body, ctype="application/json", headers=None):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if not bug("B11"):
            # SEEDED DEFECT B11 (part 1): with the bug on, none of these security headers are sent
            for k, v in SECURITY_HEADERS.items():
                self.send_header(k, v)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, status, obj, headers=None):
        self._send(status, json.dumps(obj), headers=headers)

    def _read_body(self):
        length = int(self.headers.get("Content-Length") or 0)
        if length > 65536:
            raise HttpError(413, "body too large")
        raw = self.rfile.read(length) if length else b""
        ctype = self.headers.get("Content-Type", "")
        if "application/x-www-form-urlencoded" in ctype:
            return {k: v[0] for k, v in parse_qs(raw.decode("utf-8", "replace")).items()}
        if not raw:
            return {}
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            if bug("B18"):
                raise  # SEEDED DEFECT B18: unhandled, falls through to the leaky 500 handler
            raise HttpError(400, "invalid JSON body")
        if not isinstance(data, dict):
            raise HttpError(400, "JSON body must be an object")
        return data

    def _session_user(self):
        token = None
        auth = self.headers.get("Authorization", "")
        if auth.startswith("Bearer "):
            token = auth[7:].strip()
        else:
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
            if "session" in cookie:
                token = cookie["session"].value
        user = STORE.user_for_token(token) if token else None
        if user is None:
            raise HttpError(401, "login required")
        return user

    # dispatch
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
        except shoplib.TooManyRequests as exc:
            self._json(429, {"error": str(exc)}, {"Retry-After": str(exc.retry_after)})
        except shoplib.ShopError as exc:
            self._json(exc.status, {"error": str(exc)})
        except Exception as exc:  # unexpected
            self._json(500, error_body(exc))

    def _route(self, method, path, q):
        if method == "GET":
            if path == "/":
                return self._send(200, home_page(), "text/html")
            if path == "/checkout":
                return self._send(200, checkout_page(), "text/html")
            if path == "/search":
                return self._send(200, search_page(q.get("q", "")), "text/html")
            if path == "/go":
                return self._redirect(q.get("next", "/"))
            if path in ("/api", "/api/"):
                return self._json(200, {"routes": [
                    "GET /api/health", "GET /api/products?page=&per_page=", "GET /api/products/<id>",
                    "GET /api/price?product=&qty=", "POST /api/register", "POST /api/login",
                    "GET /api/orders", "POST /api/orders", "GET /api/orders/<id>",
                    "POST /api/orders/<id>/status", "GET /api/delivery?ship_date=&days=&tz=",
                    "GET /api/shipping-quote?product=", "GET /api/reports/summary?rows=",
                    "GET /search?q=", "GET /go?next="]})
            if path == "/api/health":
                return self._json(200, {"status": "ok"})
            if path == "/api/products":
                return self._json(200, shoplib.paginate(
                    STORE.list_products(), _int(q.get("page", 1), "page"),
                    _int(q.get("per_page", 5), "per_page")))
            m = re.fullmatch(r"/api/products/(\d+)", path)
            if m:
                return self._json(200, STORE.get_product(int(m.group(1))))
            if path == "/api/price":
                product = STORE.get_product(_int(q.get("product"), "product"))
                qty = shoplib.validate_quantity(_int(q.get("qty", 1), "qty"))
                return self._json(200, shoplib.price_quote(product["price_cents"], qty))
            if path == "/api/orders":
                return self._json(200, {"orders": STORE.orders_of(self._session_user())})
            m = re.fullmatch(r"/api/orders/(\d+)", path)
            if m:
                return self._json(200, STORE.order_for(int(m.group(1)), self._session_user()))
            if path == "/api/delivery":
                try:
                    ship = date.fromisoformat(q.get("ship_date", ""))
                except ValueError:
                    raise HttpError(400, "ship_date must be YYYY-MM-DD")
                result = shoplib.delivery_date(ship, _int(q.get("days", 2), "days"),
                                               q.get("tz", "UTC"))
                return self._json(200, {"ship_date": ship.isoformat(),
                                        "delivery_date": result.isoformat(),
                                        "tz": q.get("tz", "UTC")})
            if path == "/api/shipping-quote":
                pid = STORE.get_product(_int(q.get("product"), "product"))["id"]
                return self._json(200, shoplib.shipping_quote(pid))
            if path == "/api/reports/summary":
                return self._json(200, shoplib.sales_summary(_int(q.get("rows", 10), "rows")))
        elif method == "POST":
            if path == "/api/register":
                body = self._read_body()
                name = STORE.register(str(body.get("username", "")), str(body.get("password", "")))
                return self._json(201, {"username": name})
            if path == "/api/login":
                body = self._read_body()
                token = STORE.attempt_login(str(body.get("username", "")), str(body.get("password", "")))
                cookie = "session=%s; Path=/" % token
                if not bug("B11"):
                    # SEEDED DEFECT B11 (part 2): with the bug on, the cookie has no HttpOnly or SameSite
                    cookie += "; HttpOnly; SameSite=Lax"
                return self._json(200, {"ok": True, "token": token}, {"Set-Cookie": cookie})
            if path == "/api/orders":
                user = self._session_user()
                body = self._read_body()
                order = STORE.create_order(
                    user, _int(body.get("product_id"), "product_id"),
                    _int(body.get("quantity"), "quantity"))
                return self._json(201, order)
            m = re.fullmatch(r"/api/orders/(\d+)/status", path)
            if m:
                user = self._session_user()
                body = self._read_body()
                return self._json(200, STORE.set_status(int(m.group(1)), user, str(body.get("status", ""))))
        raise HttpError(404, "not found")

    def _redirect(self, target):
        if not bug("B10"):
            # clean build: only local paths are allowed
            if not target.startswith("/") or target.startswith("//") or "\\" in target:
                target = "/"
        # SEEDED DEFECT B10: with the bug on, any URL is accepted (open redirect)
        self._send(302, "", "text/plain", {"Location": target})


class Server(ThreadingHTTPServer):
    daemon_threads = True
    verbose = False


def main(argv=None):
    ap = argparse.ArgumentParser(description="Toy shop (deliberately buggy). Binds to 127.0.0.1 only.")
    ap.add_argument("--port", type=int, default=8765, help="port on 127.0.0.1 (0 = pick a free one)")
    ap.add_argument("--verbose", action="store_true", help="log requests to stderr")
    args = ap.parse_args(argv)
    global STORE
    try:
        enabled = sorted(shoplib.active_bugs())
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    STORE = shoplib.Store()
    srv = Server((HOST, args.port), Handler)
    srv.verbose = args.verbose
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
