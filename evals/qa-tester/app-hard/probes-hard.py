#!/usr/bin/env python3
"""Deterministic probes: one per seeded defect, True when the defect is PRESENT.

Probes talk only to a hard toy shop on 127.0.0.1 (anything else is refused) and use
the Python standard library only.

  python3 probes-hard.py --base http://127.0.0.1:8766   run every probe against a running app
  python3 probes-hard.py --self-test                    start the app on ephemeral ports and prove
                                                        (a) all 12 fire with BUGS unset, (b) none fire
                                                        with BUGS=none, (c) each fires alone with
                                                        BUGS=<id> and no other probe does; every
                                                        scenario runs each probe 3 times and the
                                                        three results must agree
Exit codes: 0 ok, 1 a check failed (self-test) or a defect is present (--base), 2 bad input.
"""
import argparse
import http.client
import json
import os
import secrets
import subprocess
import sys
import threading
import unicodedata
from urllib.parse import quote, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
BUG_IDS = ["H01", "H02", "H04", "H05", "H07", "H08", "H10", "H11", "H12", "H13", "H14", "H16"]
ROUNDS = 3


# ----------------------------------------------------------------- http helper

def _conn(base):
    parts = urlsplit(base)
    if parts.hostname != "127.0.0.1":
        raise ValueError("probes only talk to 127.0.0.1, refusing %r" % base)
    return http.client.HTTPConnection(parts.hostname, parts.port, timeout=20)


def request(base, method, path, body=None, token=None, headers=None, raw_body=None, ctype="application/json"):
    """Return (status, headers dict lower-cased -> list, text). Never follows redirects."""
    hdrs = dict(headers or {})
    data = None
    if raw_body is not None:
        data, hdrs["Content-Type"] = raw_body, ctype
    elif body is not None:
        data, hdrs["Content-Type"] = json.dumps(body), "application/json"
    if token:
        hdrs["Authorization"] = "Bearer " + token
    conn = _conn(base)
    try:
        conn.request(method, path, body=data, headers=hdrs)
        resp = conn.getresponse()
        text = resp.read().decode("utf-8", "replace")
        out = {}
        for k, v in resp.getheaders():
            out.setdefault(k.lower(), []).append(v)
        return resp.status, out, text
    finally:
        conn.close()


def jget(text):
    try:
        return json.loads(text)
    except ValueError:
        return {}


def login(base, user="alice", pw="alicepw1"):
    status, _, text = request(base, "POST", "/api/login", {"username": user, "password": pw})
    if status != 200:
        raise RuntimeError("probe setup: login %s failed with %s" % (user, status))
    return jget(text)["token"]


def make_order(base, token, product=1, qty=1, **extra):
    body = dict(product_id=product, quantity=qty, **extra)
    return request(base, "POST", "/api/orders", body, token)


# ---------------------------------------------------------------------- probes

def probe_H01(base):
    # SAVE20 + WELCOME15 = 35 percent stacked; spec caps the total at 30 percent of 1000 cents
    _, _, t = request(base, "GET", "/api/price?product=1&qty=1&coupons=SAVE20,WELCOME15")
    return jget(t).get("discount_cents", 0) > 300


def probe_H02(base):
    # 335 cents, no coupon: tax 33.5 rounds half-up to 34, so total 369
    _, _, t = request(base, "GET", "/api/price?product=3&qty=1")
    return jget(t).get("total_cents") != 369


def probe_H04(base):
    status, _, t = request(base, "GET", "/api/admin/orders", headers={"X-Role": "admin"})
    return status == 200 and "orders" in jget(t)


def probe_H05(base):
    tok = login(base)
    payload = "<script>alert(1)</script>"
    status, _, t = make_order(base, tok, notes=payload)
    ref = jget(t).get("reference")
    if status != 201 or ref is None:
        return False
    _, _, page = request(base, "GET", "/orders/" + ref[4:], token=tok)
    return payload in page


def probe_H07(base):
    name = "victim" + secrets.token_hex(4)
    request(base, "POST", "/api/register", {"username": name, "password": "rightpw1"})
    statuses = []
    for i in range(8):
        statuses.append(request(base, "POST", "/api/login", {"username": name, "password": "wrong%d" % i},
                                headers={"X-Forwarded-For": "10.1.%d.%d" % (i, i + 1)})[0])
    return 429 not in statuses


def probe_H08(base):
    nfc = unicodedata.normalize("NFC", "Café")
    nfd = unicodedata.normalize("NFD", nfc)
    assert nfc != nfd

    def names(q):
        return [p["name"] for p in jget(request(base, "GET", "/api/search?q=" + quote(q))[2]).get("items", [])]
    return bool(names(nfc)) and not names(nfd)  # control query hits, decomposed query does not


def probe_H10(base):
    tok = login(base)
    body = json.dumps({"product_id": 1, "quantity": 1})
    status, _, _ = request(base, "POST", "/api/orders", raw_body=body, ctype="text/plain",
                           headers={"Cookie": "session=" + tok, "Origin": "http://attacker.invalid"})
    return status == 201


def probe_H11(base):
    tok = login(base)
    _, hdrs, _ = request(base, "GET", "/api/cart", token=tok)
    cc = ",".join(hdrs.get("cache-control", [])).lower()
    return "public" in cc


def probe_H12(base):
    tok = login(base)
    status, _, t = make_order(base, tok)
    oid = jget(t).get("id")
    if status != 201 or oid is None:
        return False
    shown = format(oid, ".0f") if isinstance(oid, float) else str(oid)
    fetched, _, _ = request(base, "GET", "/api/orders/" + shown, token=tok)
    return fetched != 200 or not isinstance(oid, str)


def probe_H13(base):
    tok = login(base)
    for _ in range(3):  # a fresh code each attempt; only a real double redemption can fire
        _, _, t = request(base, "POST", "/api/coupons/gift", {}, tok)
        code = jget(t)["code"]
        threads_n = 5
        barrier = threading.Barrier(threads_n)
        results = []

        def worker():
            barrier.wait()
            results.append(make_order(base, tok, coupons=[code])[0])

        threads = [threading.Thread(target=worker) for _ in range(threads_n)]
        for th in threads:
            th.start()
        for th in threads:
            th.join()
        if results.count(201) > 1:
            return True
    return False


def probe_H14(base):
    _, _, page = request(base, "GET", "/checkout")
    return not ('role="dialog"' in page and 'aria-modal="true"' in page and ".focus()" in page)


def probe_H16(base):
    tok = login(base)
    status, _, t = make_order(base, tok)
    oid = jget(t)["reference"][4:]  # exact digits, whatever form "id" takes
    status, _, t = request(base, "POST", "/api/orders/%s/pay" % oid, {"simulate": "outage"}, tok)
    ref = t.split("ref ")[1].rstrip(")\"}") if "ref " in t else ""
    _, _, s = request(base, "GET", "/stub/attempts?ref=" + quote(ref))
    return jget(s).get("attempts", 0) > 3  # spec: at most 3 attempts, with backoff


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
    """Run every probe ROUNDS times on one app instance. Returns (result, flaky ids)."""
    proc, base = start_app(bugs)
    try:
        runs = [run_all(base) for _ in range(ROUNDS)]
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        proc.stdout.close()
    flaky = [b for b in BUG_IDS if len({r[b] for r in runs}) > 1]
    return {b: all(r[b] for r in runs) for b in BUG_IDS}, flaky


def self_test():
    print("Starting the hard toy shop on ephemeral 127.0.0.1 ports (deliberately buggy, local only)")
    all_run, flaky_all = scenario("all")
    none_run, flaky_none = scenario("none")
    rows, failures = [], []
    flaky = set(flaky_all) | set(flaky_none)
    for b in BUG_IDS:
        alone, fl = scenario(b)
        flaky |= set(fl)
        others = [o for o in BUG_IDS if o != b and alone[o]]
        checks = [("all", all_run[b]), ("none", not none_run[b]), ("alone", alone[b]), ("isolated", not others)]
        rows.append((b, checks, others))
        failures += ["%s %s" % (b, name) for name, ok in checks if not ok]
    failures += ["%s flaky across %d rounds" % (b, ROUNDS) for b in sorted(flaky)]
    print("\nid   BUGS=all fires | BUGS=none silent | BUGS=<id> fires | no other fires | result")
    for b, checks, others in rows:
        cells = ["yes" if ok else "NO " for _, ok in checks]
        print("%-4s %-14s | %-17s | %-15s | %-14s | %s%s" % (
            b, cells[0], cells[1], cells[2], cells[3], "PASS" if all(ok for _, ok in checks) else "FAIL",
            ("  (also fired: %s)" % ",".join(others)) if others else ""))
    print("\n%d defects, %d checks failed (each scenario ran every probe %d times)" % (len(rows), len(failures), ROUNDS))
    if failures:
        print("FAILED: " + "; ".join(failures))
        return 1
    print("self-test OK")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Probes for the seeded hard toy shop defects (local only).")
    ap.add_argument("--base", help="base URL of a running app, e.g. http://127.0.0.1:8766")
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
