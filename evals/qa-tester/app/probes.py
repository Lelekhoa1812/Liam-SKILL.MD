#!/usr/bin/env python3
"""Deterministic probes: one per seeded bug, True when the bug is PRESENT.

Probes talk only to a toy shop on 127.0.0.1 (anything else is refused) and use
the Python standard library only.

  python3 probes.py --base http://127.0.0.1:8765   run every probe against a running app
  python3 probes.py --self-test                    start the app on an ephemeral port and prove
                                                   (a) all 18 fire with BUGS=all, (b) none fire
                                                   with BUGS=none, (c) each fires alone with
                                                   BUGS=<id> and no other probe does
Exit codes: 0 ok, 1 a check failed (self-test) or a bug is present (--base), 2 bad input.
"""
import argparse
import http.client
import json
import os
import re
import subprocess
import sys
import threading
import time
import unicodedata
from urllib.parse import quote, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
BUG_IDS = ["B%02d" % i for i in range(1, 19)]


# ----------------------------------------------------------------- http helper

def _conn(base):
    parts = urlsplit(base)
    if parts.hostname != "127.0.0.1":
        raise ValueError("probes only talk to 127.0.0.1, refusing %r" % base)
    return http.client.HTTPConnection(parts.hostname, parts.port, timeout=15)


def request(base, method, path, body=None, token=None, raw_body=None):
    """Return (status, headers dict lower-cased, text). Never follows redirects."""
    headers = {}
    data = None
    if raw_body is not None:
        data, headers["Content-Type"] = raw_body, "application/json"
    elif body is not None:
        data, headers["Content-Type"] = json.dumps(body), "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    conn = _conn(base)
    try:
        conn.request(method, path, body=data, headers=headers)
        resp = conn.getresponse()
        text = resp.read().decode("utf-8", "replace")
        hdrs = {}
        for k, v in resp.getheaders():
            hdrs.setdefault(k.lower(), []).append(v)
        return resp.status, hdrs, text
    finally:
        conn.close()


def jget(text):
    try:
        return json.loads(text)
    except ValueError:
        return {}


def login(base, user, pw):
    status, _, text = request(base, "POST", "/api/login", {"username": user, "password": pw})
    if status != 200:
        raise RuntimeError("probe setup: login %s failed with %s" % (user, status))
    return jget(text)["token"]


# ---------------------------------------------------------------------- probes

def probe_B01(base):
    _, _, t = request(base, "GET", "/api/price?product=1&qty=10")
    discount = jget(t).get("discount_cents")
    _, _, t = request(base, "GET", "/api/price?product=3&qty=1")
    tax = jget(t).get("tax_cents")
    return discount != 1000 or tax != 34


def probe_B02(base):
    _, _, t = request(base, "GET", "/api/products?page=1&per_page=5")
    return len(jget(t).get("items", [])) != 5


def probe_B03(base):
    tok = login(base, "alice", "alicepw1")
    _, _, t = request(base, "POST", "/api/orders", {"product_id": 2, "quantity": 1}, tok)
    oid = jget(t)["id"]
    request(base, "POST", "/api/orders/%d/status" % oid, {"status": "cancelled"}, tok)
    status, _, _ = request(base, "POST", "/api/orders/%d/status" % oid, {"status": "shipped"}, tok)
    return status == 200


def probe_B04(base):
    tok = login(base, "alice", "alicepw1")
    status, _, _ = request(base, "POST", "/api/orders", {"product_id": 5, "quantity": -3}, tok)
    return status == 201


def probe_B05(base):
    name = "Zoë-probe"
    first = request(base, "POST", "/api/register", {"username": unicodedata.normalize("NFC", name), "password": "secret1"})[0]
    second = request(base, "POST", "/api/register", {"username": unicodedata.normalize("NFD", name), "password": "secret1"})[0]
    return first == 201 and second == 201


def probe_B06(base):
    _, _, t = request(base, "GET", "/api/delivery?ship_date=2026-04-04&days=2&tz=Australia/Sydney")
    return jget(t).get("delivery_date") != "2026-04-06"


def probe_B07(base):
    tok = login(base, "alice", "alicepw1")
    barrier = threading.Barrier(8)
    results = []

    def worker():
        barrier.wait()
        results.append(request(base, "POST", "/api/orders", {"product_id": 24, "quantity": 1}, tok)[0])

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    return results.count(201) > 3  # stock is 3


def probe_B08(base):
    tok = login(base, "alice", "alicepw1")
    status, _, t = request(base, "GET", "/api/orders/1", token=tok)
    return status == 200 and jget(t).get("user") == "bob"


def probe_B09(base):
    payload = "<script>alert(1)</script>"
    _, _, t = request(base, "GET", "/search?q=" + quote(payload))
    return payload in t


def probe_B10(base):
    _, h, _ = request(base, "GET", "/go?next=" + quote("http://example.invalid/", safe=""))
    return h.get("location", [""])[0] == "http://example.invalid/"


def probe_B11(base):
    _, h, _ = request(base, "GET", "/api/health")
    no_csp = "content-security-policy" not in h
    conn = _conn(base)
    try:
        conn.request("POST", "/api/login", body=json.dumps({"username": "alice", "password": "alicepw1"}),
                     headers={"Content-Type": "application/json"})
        cookie = " ".join(conn.getresponse().getheader("Set-Cookie", "").split()).lower()
    finally:
        conn.close()
    return no_csp and "httponly" not in cookie and "samesite" not in cookie


def probe_B12(base):
    codes = [request(base, "POST", "/api/login", {"username": "carol", "password": "wrong-%d" % i})[0]
             for i in range(8)]
    return 429 not in codes


def probe_B13(base):
    def timed(rows):
        t0 = time.time()
        request(base, "GET", "/api/reports/summary?rows=%d" % rows)
        return time.time() - t0
    small = min(timed(40), timed(40))
    big = timed(400)
    return big > 0.5 and big > 4 * small


def probe_B14(base):
    status, _, _ = request(base, "GET", "/api/shipping-quote?product=1")
    return status != 200


def probe_B15(base):
    _, _, page = request(base, "GET", "/")
    tag = re.search(r"<input[^>]*id=\"q\"[^>]*>", page)
    if not tag:
        return False
    return 'for="q"' not in page and "aria-label" not in tag.group(0)


def _luminance(hex_colour):
    rgb = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(fg, bg):
    hi, lo = sorted((_luminance(fg), _luminance(bg)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def probe_B16(base):
    _, _, page = request(base, "GET", "/checkout")
    fg = re.search(r"--btn-fg:(#[0-9a-fA-F]{6})", page)
    bg = re.search(r"--btn-bg:(#[0-9a-fA-F]{6})", page)
    return bool(fg and bg) and contrast(fg.group(1), bg.group(1)) < 4.5


def probe_B17(base):
    _, _, page = request(base, "GET", "/")
    return any(int(w) > 320 for w in re.findall(r"min-width:\s*(\d+)px", page))


def probe_B18(base):
    status, _, t = request(base, "POST", "/api/orders", raw_body="{not json", token=login(base, "alice", "alicepw1"))
    return bool(re.search(r"\.py\b", t)) and status >= 400


PROBES = {b: globals()["probe_" + b] for b in BUG_IDS}


def run_all(base):
    return {b: bool(PROBES[b](base)) for b in BUG_IDS}


# -------------------------------------------------------------------- self-test

def start_app(bugs):
    env = dict(os.environ, BUGS=bugs)
    proc = subprocess.Popen([sys.executable, os.path.join(HERE, "server.py"), "--port", "0"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env, cwd=HERE)
    for line in proc.stdout:
        if line.startswith("READY "):
            return proc, line.split()[1]
    proc.kill()
    raise RuntimeError("app did not start with BUGS=%s" % bugs)


def scenario(bugs):
    proc, base = start_app(bugs)
    try:
        return run_all(base)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        proc.stdout.close()


def self_test():
    print("Starting the toy shop on ephemeral 127.0.0.1 ports (deliberately buggy, local only)")
    all_run, none_run = scenario("all"), scenario("none")
    rows, failures = [], []
    for b in BUG_IDS:
        alone = scenario(b)
        fires_alone = alone[b]
        others = [o for o in BUG_IDS if o != b and alone[o]]
        checks = [("all", all_run[b]), ("none", not none_run[b]), ("alone", fires_alone), ("isolated", not others)]
        rows.append((b, checks, others))
        failures += ["%s %s" % (b, name) for name, ok in checks if not ok]
    print("\nid   BUGS=all fires | BUGS=none silent | BUGS=<id> fires | no other fires | result")
    for b, checks, others in rows:
        cells = ["yes" if ok else "NO " for _, ok in checks]
        print("%-4s %-14s | %-17s | %-15s | %-14s | %s%s" % (
            b, cells[0], cells[1], cells[2], cells[3], "PASS" if all(ok for _, ok in checks) else "FAIL",
            ("  (also fired: %s)" % ",".join(others)) if others else ""))
    print("\n%d bugs, %d checks failed" % (len(rows), len(failures)))
    if failures:
        print("FAILED: " + "; ".join(failures))
        return 1
    print("self-test OK")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Probes for the seeded toy shop bugs (local only).")
    ap.add_argument("--base", help="base URL of a running app, e.g. http://127.0.0.1:8765")
    ap.add_argument("--self-test", action="store_true", help="start the app and verify every probe")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    if not args.base:
        ap.error("give --base URL or --self-test")
    try:
        result = run_all(args.base)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    for b in BUG_IDS:
        print("%s %s" % (b, "PRESENT" if result[b] else "absent"))
    return 1 if any(result.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
