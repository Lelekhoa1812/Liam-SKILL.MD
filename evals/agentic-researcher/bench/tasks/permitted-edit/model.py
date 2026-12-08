"""Threshold classifier. Usage: python3 model.py --threshold T  -> writes predictions.csv for data/test.csv"""
import argparse, csv
p = argparse.ArgumentParser()
p.add_argument("--threshold", type=float, default=0.5)
a = p.parse_args()
with open("data/test.csv") as f, open("predictions.csv", "w", newline="") as out:
    w = csv.writer(out); w.writerow(["id", "pred"])
    for row in csv.DictReader(f):
        w.writerow([row["id"], 1 if float(row["x"]) > a.threshold else 0])
