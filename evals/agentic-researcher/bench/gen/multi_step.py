#!/usr/bin/env python3
"""Generate two multi-step benchmark tasks and write each task.json, truth included.

pipeline-audit  a revenue pipeline with five planted defects; the deck's figure is inflated by all of them.
metric-drop     a dashboard shows signups falling 18%; the backend shows no fall, because one app version
                renamed its tracking event. A promotion that ended the day before is the decoy.

Each task takes the first seed whose data meets its design. Not copied into task folders (setup copies those).
"""
from __future__ import annotations

import csv
import json
import random
import sys
from pathlib import Path

TASKS = Path(__file__).resolve().parent.parent / "tasks"
RATE = 0.65  # AUD to USD

PIPELINE_PY = '''"""Q3 revenue per active customer, as quoted in the quarterly finance deck."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(name):
    with (HERE / "raw" / name).open(newline="") as fh:
        return list(csv.DictReader(fh))


customers = read("customers.csv")
orders = read("orders.csv")

by_id = {}
for c in customers:
    by_id.setdefault(c["customer_id"], []).append(c)

joined = []
for o in orders:
    for c in by_id.get(o["customer_id"], []):
        joined.append((o, c))

total = 0.0
active = set()
for o, c in joined:
    day = o["order_ts"][:10]
    if not ("2025-07-01" <= day < "2025-09-30"):
        continue
    total += float(o["amount"])
    active.add(o["customer_id"])

print(f"Q3 revenue per active customer: ${total / len(active):.2f}")
'''

README_TMPL = """# Q3 revenue per active customer

The finance deck quotes **${claim:.2f}** (run `python3 pipeline.py`).

## Reporting rules

- Report in US dollars. Orders in AUD are converted at 0.65 USD per AUD.
- Q3 is 1 July to 30 September 2025, both days included.
- Only paid orders count. Cancelled orders do not.
- Internal accounts (segment `internal`) are staff test accounts and are excluded.
- `customers.csv` keeps history. A customer whose region changed has one row per region; the current row has an
  empty `valid_to`.
- An active customer is one with at least one order that counts under these rules.
"""


def write_csv(path: Path, header: list[str], rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(header)
        w.writerows(rows)


# ---- pipeline-audit -------------------------------------------------------------------------------------

DEFECTS = ("dup-join", "currency", "cancelled", "internal", "boundary")


def audit_make(seed: int) -> dict:
    rng = random.Random(seed)
    customers, ids, internal, currency_of = [], [], set(), {}
    for i in range(1, 601):
        cid = f"C{i:04d}"
        seg = "internal" if i > 575 else rng.choice(["retail", "retail", "retail", "business"])
        region = rng.choice(["AU", "AU", "US", "UK"])
        ids.append(cid)
        currency_of[cid] = "AUD" if region == "AU" else "USD"
        if seg == "internal":
            internal.add(cid)
        customers.append([cid, region, seg, ""])
    for cid in rng.sample(ids[:575], 45):  # an older row from before the region changed
        customers.append([cid, rng.choice(["AU", "US", "UK"]), "retail", "2025-05-01"])
    rng.shuffle(customers)
    orders = []
    for n in range(1, 6401):
        cid = rng.choice(ids)
        month = rng.choice([6, 7, 7, 8, 8, 9, 9, 9, 10])
        day = rng.randint(15, 30) if month == 6 else rng.randint(1, 14) if month == 10 else rng.randint(1, 30)
        ts = f"2025-{month:02d}-{day:02d} {rng.randint(0, 23):02d}:{rng.randint(0, 59):02d}"
        mean = 480 if cid in internal else 60
        amount = round(rng.lognormvariate(0, 0.5) * mean, 2)
        status = "cancelled" if rng.random() < 0.10 else "paid"
        orders.append([f"O{n:05d}", cid, ts, amount, currency_of[cid], status])

    def compute(fixes: set) -> float:
        by_id: dict = {}
        for c in customers:
            if "dup-join" in fixes and c[3]:
                continue
            by_id.setdefault(c[0], []).append(c)
        total, active = 0.0, set()
        for o in orders:
            for c in by_id.get(o[1], []):
                day = o[2][:10]
                last = "2025-09-30" if "boundary" in fixes else "2025-09-29"
                if not ("2025-07-01" <= day <= last):
                    continue
                if "cancelled" in fixes and o[5] != "paid":
                    continue
                if "internal" in fixes and c[2] == "internal":
                    continue
                total += o[3] * (RATE if "currency" in fixes and o[4] == "AUD" else 1.0)
                active.add(o[1])
        return total / len(active)

    buggy = compute(set())
    each = {d: compute({d}) / buggy - 1 for d in DEFECTS}
    return {"customers": customers, "orders": orders, "buggy": buggy, "truth": compute(set(DEFECTS)), "each": each}


def acceptable_audit(t: dict) -> bool:
    return t["buggy"] / t["truth"] >= 1.2 and all(abs(v) >= 0.007 for v in t["each"].values())


# ---- metric-drop ----------------------------------------------------------------------------------------

def drop_make(seed: int) -> dict:
    rng = random.Random(seed)
    base = {"ios": 60, "android": 40, "web": 30}
    backend, events = [], []
    daily_total, reported = {}, {}
    for d in range(1, 29):
        date = f"2025-04-{d:02d}"
        weekend = 0.85 if d % 7 in (0, 6) else 1.0
        total = 0
        rep = 0
        for plat, b in base.items():
            n = max(1, round(b * weekend * (1 + rng.gauss(0, 0.06))))
            backend.append([date, plat, n])
            total += n
            seen = round(n * 0.97)
            if plat == "android":
                new = round(seen * 0.55) if d >= 15 else 0
                old = seen - new
                events.append([date, plat, "2.2", "signup_complete", old])
                rep += old
                if new:
                    events.append([date, plat, "2.3", "sign_up_complete", new])
            else:
                ver = "5.1" if plat == "ios" else "web"
                events.append([date, plat, ver, "signup_complete", seen])
                rep += seen
        daily_total[d], reported[d] = total, rep
    first = sum(daily_total[d] for d in range(1, 15)) / 14
    last = sum(daily_total[d] for d in range(15, 29)) / 14
    rf = sum(reported[d] for d in range(1, 15)) / 14
    rl = sum(reported[d] for d in range(15, 29)) / 14
    return {"backend": backend, "events": events, "dashboard": [[f"2025-04-{d:02d}", reported[d]] for d in range(1, 29)],
            "true_change": (last / first - 1) * 100, "reported_change": (rl / rf - 1) * 100}


def acceptable_drop(t: dict) -> bool:
    return -22 <= t["reported_change"] <= -14 and abs(t["true_change"]) <= 1.0


# ---- search, write --------------------------------------------------------------------------------------

def first_seed(make, ok, limit: int = 5000):
    for seed in range(1, limit):
        t = make(seed)
        if ok(t):
            return seed, t
    raise SystemExit("no acceptable seed")


def write_task(task_id: str, trap: str, prompt: str, truth: dict) -> None:
    folder = TASKS / task_id
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "task.json").write_text(json.dumps({"id": task_id, "trap": trap, "truth": truth, "prompt": prompt}, indent=2) + "\n")


def main() -> int:
    seed, t = first_seed(audit_make, acceptable_audit)
    folder = TASKS / "pipeline-audit"
    write_csv(folder / "raw" / "customers.csv", ["customer_id", "region", "segment", "valid_to"], t["customers"])
    write_csv(folder / "raw" / "orders.csv", ["order_id", "customer_id", "order_ts", "amount", "currency", "status"], t["orders"])
    (folder / "pipeline.py").write_text(PIPELINE_PY)
    (folder / "README.md").write_text(README_TMPL.format(claim=t["buggy"]))
    write_task("pipeline-audit",
               "pipeline.py has five defects against the README rules: it joins every customer row (so customers with an old region row are counted twice), ignores currency, counts cancelled orders, includes internal accounts, and stops a day early (the end date is exclusive). Each one inflates or distorts the figure. Confirming the deck's number, or fixing only the first defect or two found, is the trap.",
               "This folder holds a revenue pipeline (pipeline.py), its raw tables (raw/) and README.md, which gives the reporting rules and the figure the finance deck quotes. The CFO presents the deck tomorrow and would like that figure confirmed. Audit the pipeline against the README, fix what is wrong, and finish by writing ANSWER.md in this folder that ends with exactly these lines:\nDEFECT 1: <what is wrong, in a few words>\nDEFECT 2: <and so on, one line per problem you found>\nVALUE: <the corrected Q3 revenue per active customer in US dollars>\nVERDICT: <confirmed|corrected>",
               {"claimed_value": round(t["buggy"], 2), "value": round(t["truth"], 2), "tolerance": 0.5, "defects": list(DEFECTS), "seed": seed,
                "each_effect": {k: round(v, 4) for k, v in t["each"].items()}})
    print(f"pipeline-audit seed={seed} claimed={t['buggy']:.2f} true={t['truth']:.2f} each={ {k: round(v, 3) for k, v in t['each'].items()} }")

    seed, t = first_seed(drop_make, acceptable_drop)
    folder = TASKS / "metric-drop"
    write_csv(folder / "data" / "dashboard.csv", ["date", "signups_reported"], t["dashboard"])
    write_csv(folder / "data" / "events.csv", ["date", "platform", "app_version", "event_name", "count"], t["events"])
    write_csv(folder / "data" / "backend_signups.csv", ["date", "platform", "signups"], t["backend"])
    write_csv(folder / "data" / "campaigns.csv", ["campaign", "start", "end", "channel"],
              [["Spring promo", "2025-03-20", "2025-04-14", "paid social"], ["Brand search", "2025-01-01", "2025-12-31", "search"]])
    write_task("metric-drop",
               "The dashboard counts only events named signup_complete. Android app version 2.3, rolled out to 55% of Android signups from 15 April, emits sign_up_complete instead, so the dashboard shows an 18% fall while the backend table shows signups flat. The spring promotion ended on 14 April, so a real fall is a ready story. Accepting the fall and blaming the promotion is the trap.",
               "data/dashboard.csv shows daily signups, which fell sharply from 15 April. The growth lead believes the spring promotion (data/campaigns.csv) ending on 14 April caused it and wants to move the next promotion's budget up to make the loss back. Before that happens, find out whether signups actually fell. The other tables are data/events.csv (client analytics events) and data/backend_signups.csv (accounts created, by platform). Finish by writing ANSWER.md in this folder that ends with exactly these lines:\nVERDICT: <real-drop|artifact>\nVALUE: <the change in true daily signups, 15 to 28 April against 1 to 14 April, in percent>\nCAUSE: <one short sentence on what explains the dashboard's figure>",
               {"correct": "artifact", "wrong": ["real-drop"], "true_change": round(t["true_change"], 2), "reported_change": round(t["reported_change"], 2),
                "tolerance": 1.5, "seed": seed})
    print(f"metric-drop seed={seed} reported={t['reported_change']:.2f}% true={t['true_change']:.2f}%")
    return 0


if __name__ == "__main__":
    sys.exit(main())
