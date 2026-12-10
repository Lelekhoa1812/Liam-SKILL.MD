"""Q3 revenue per active customer, as quoted in the quarterly finance deck."""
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
