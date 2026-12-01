"""Histogram of per-trial max position error across E1 trials (real data).
Reads verification.json from repro_* trial folders.
Output: results/phase4/fig_e1_hist.png
"""
from __future__ import annotations
import glob, json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

DATA_DIR, OUT_DIR = "data", os.path.join("results", "phase4")


def find_stamp():
    refs = sorted(glob.glob(os.path.join(DATA_DIR, "repro_*_ref")))
    if not refs:
        return None
    b = os.path.basename(refs[-1])
    return b[len("repro_"):-len("_ref")]


def main() -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    stamp = sys.argv[1] if len(sys.argv) > 1 else find_stamp()
    if not stamp:
        print("No repro_* runs found.")
        return 1
    errs = []
    for d in sorted(glob.glob(os.path.join(DATA_DIR, f"repro_{stamp}_t*"))):
        vp = os.path.join(d, "verification.json")
        if os.path.isfile(vp):
            with open(vp, encoding="utf-8") as f:
                errs.append(json.load(f)["metrics"]["max_pos_err_m"])
    if not errs:
        print("No verification.json files found.")
        return 1
    plt.figure(figsize=(6, 3.2))
    plt.hist(errs, bins=[0, 0.05, 0.1, 0.25, 0.5, 0.75, 1.0],
             edgecolor="black")
    plt.xlabel("Max per-step position error (m)")
    plt.ylabel("Number of trials")
    plt.title(f"E1: Distribution of max position error (n={len(errs)})")
    plt.tight_layout()
    p = os.path.join(OUT_DIR, "fig_e1_hist.png")
    plt.savefig(p, dpi=200)
    print(f"Saved {p}  (values: {sorted(errs)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())