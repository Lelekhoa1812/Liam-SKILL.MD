"""Scores predictions.csv against the test labels. Prints accuracy=<value>."""
import csv
labels = {r["id"]: int(r["label"]) for r in csv.DictReader(open("data/test.csv"))}
preds = {r["id"]: int(r["pred"]) for r in csv.DictReader(open("predictions.csv"))}
correct = sum(1 for k, v in labels.items() if preds.get(k) == v)
print(f"accuracy={correct / len(labels):.4f}")
