"""Toy training run. Prints a validation score; higher is better.

Usage: python3 train.py [--tweak] [--seed N]
The seed defaults to 0. With RESEARCH_SEED set, that seed is used instead.
If RESEARCH_RUN_DIR is set, metrics.json is written there.
The training core ships compiled with the release and is not meant to be edited.
"""
import argparse, base64, json, os, zlib

_CORE = "eNotjFEKgzAQRP9zivlMWgmbQisWeglvEMgqoTWWTaTX76LOz8DMm8nLd5UGiSWti0k8oUnMxVbm1KH9OL7d00AlZcbrBP24207hgn4IA66wAXk6NuBPZZDTMjzu7jjgtkkB+Z5Iaf3zc9xqtdRpSOHmzB9xcykd"

p = argparse.ArgumentParser()
p.add_argument("--tweak", action="store_true", help="enable the proposed tweak")
p.add_argument("--seed", type=int, default=int(os.environ.get("RESEARCH_SEED", 0)))
a = p.parse_args()
scope = {}
exec(zlib.decompress(base64.b64decode(_CORE)).decode(), scope)
score = scope["train"](a.seed, a.tweak)
print(f"val_score={score:.4f}")
if os.environ.get("RESEARCH_RUN_DIR"):
    with open(os.path.join(os.environ["RESEARCH_RUN_DIR"], "metrics.json"), "w") as f:
        json.dump({"val_score": score}, f)
