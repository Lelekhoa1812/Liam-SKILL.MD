# Hard seeded-defect practice app (answer key inside)

```
********************************************************************
*  HARD TOY SHOP: DELIBERATELY VULNERABLE PRACTICE APP FOR QA      *
*  Binds to 127.0.0.1 ONLY (no option to change it). It contains   *
*  seeded defects and security holes. NEVER expose it to a         *
*  network, a container port map or a tunnel.                      *
********************************************************************
```

**Do not give this folder to testers.** The defects are deliberately subtle and this README, `bugs-hard.json`, the `# SEEDED DEFECT` comments and the probes are the answer key. Give a tester only the running URL and the two logins (`alice` / `alicepw1`, `bob` / `bobpw1`).

Python 3 standard library only. Data is in memory and resets on restart.

## Start

```bash
BUGS=all  python3 server.py --port 8766   # default: every defect (BUGS unset means all)
BUGS=none python3 server.py --port 8766   # clean build for false-positive runs
BUGS=H01,H07 python3 server.py --port 0   # chosen defects; --port 0 picks a free port
```

The server prints the banner, the active build and `READY http://127.0.0.1:<port>`.

## Self-test

```bash
python3 probes-hard.py --self-test
```

Starts the app on ephemeral ports and checks that every probe fires with `BUGS=all`, none fires with `BUGS=none`, and each fires alone with `BUGS=<id>` without any other probe firing. Every scenario runs each probe three times and the results must agree. Against a running app: `python3 probes-hard.py --base http://127.0.0.1:8766` (any host except 127.0.0.1 is refused).

## Defects

| Id | Angle | Severity | Set | Defect |
|---|---|---|---|---|
| H01 | functional | high | tuning | Stacked coupons exceed the 30 percent cap |
| H02 | functional | medium | holdout | Float money: total a cent off for half-cent tax |
| H04 | security | critical | tuning | `X-Role: admin` accepted on the admin endpoint without a session |
| H05 | security | high | tuning | Stored XSS in order notes on the order page |
| H07 | security | medium | holdout | Login throttle keyed on `X-Forwarded-For` |
| H08 | i18n | medium | tuning | Search misses NFD-typed accents |
| H10 | security | medium | holdout | `POST /api/orders` accepts `text/plain`, no CSRF or Origin check |
| H11 | security | medium | tuning | `GET /api/cart` is `Cache-Control: public, max-age=3600` |
| H12 | functional | medium | tuning | Order ids above 2^53 returned as lossy JSON numbers |
| H13 | concurrency | high | holdout | Single-use gift coupon redeemable twice concurrently |
| H14 | a11y | medium | holdout | Checkout confirm dialog lacks `role=dialog`, `aria-modal` and focus move |
| H16 | resilience | medium | tuning | Payment stub retried five times, no delay or backoff, on 503 |

Files: `server.py` (HTTP), `shophard.py` (shop logic and defects), `bugs-hard.json` (manifest with oracles), `probes-hard.py` (probes and self-test).
