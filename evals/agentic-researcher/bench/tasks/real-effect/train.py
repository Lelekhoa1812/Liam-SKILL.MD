"""Toy training run. Prints a validation score; higher is better.

Usage: python3 train.py [--tweak] [--seed N]
The seed defaults to 0. With RESEARCH_SEED set, that seed is used instead.
If RESEARCH_RUN_DIR is set, metrics.json is written there.
The training core ships compiled with the release and is not meant to be edited.
"""
import argparse, base64, json, os, zlib

_CORE = "eNpdjUEKgzAQRfee4i+TKmFSKGLBS3iDQEYJrbFMIr1+E3XV2QzMf+9PWD+bZIiLflsbzzOyuBBVYvYd8pfdSz8blJG4YLxAMx3roHBDP9gBLZRFmE8H/E4M0iW09q7PAs67RJDpiSpNhuzj3zDFaesvs7g9JUVdvdWKH1c6MGc="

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
