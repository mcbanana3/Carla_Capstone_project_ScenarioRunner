"""Generate E1 figures from real reproduce_run.py output.

Produces:
  results/phase4/fig_e1_poserr.png   -- per-tick position error (identical vs divergent trial)
  results/phase4/fig_e1_sweep.png    -- tolerance sweep curve (identical vs divergent)

Usage:
  python scripts/plot_e1.py <run_stamp>
  e.g. python scripts/plot_e1.py 20260927_200518
If no stamp is given, it uses the most recent repro_* reference it finds.
"""
from __future__ import annotations

import csv
import glob
import json
import math
import os
import sys

import matplotlib
matplotlib.use("Agg")           # headless: just save files
import matplotlib.pyplot as plt

DATA_DIR = "data"
OUT_DIR = os.path.join("results", "phase4")


def load_xy(csv_path):
    xs, ys = [], []
    with open(csv_path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            xs.append(float(row["x"]))
            ys.append(float(row["y"]))
    return xs, ys


def per_tick_pos_err(ref_csv, cand_csv):
    rx, ry = load_xy(ref_csv)
    cx, cy = load_xy(cand_csv)
    if len(rx) != len(cx) or not rx:
        raise ValueError("plot requires nonempty traces of equal length")
    n = len(rx)
    return [math.hypot(rx[i] - cx[i], ry[i] - cy[i]) for i in range(n)]


def find_stamp():
    refs = glob.glob(os.path.join(DATA_DIR, "repro_*_ref"))
    if not refs:
        return None
    refs.sort()
    base = os.path.basename(refs[-1])          # repro_<stamp>_ref
    return base[len("repro_"):-len("_ref")]


def main() -> int:
    os.makedirs(OUT_DIR, exist_ok=True)
    stamp = sys.argv[1] if len(sys.argv) > 1 else find_stamp()
    if not stamp:
        print("No repro_* runs found in data/. Run reproduce_run.py first.")
        return 1

    ref_csv = os.path.join(DATA_DIR, f"repro_{stamp}_ref", "telemetry.csv")
    if not os.path.isfile(ref_csv):
        print(f"Reference telemetry not found: {ref_csv}")
        return 1

    # classify each trial as identical (max err ~0) or divergent, using verification.json
    identical_trial = None
    divergent_trial = None
    trial_dirs = sorted(glob.glob(os.path.join(DATA_DIR, f"repro_{stamp}_t*")))
    sweeps = {}   # label -> list of (tol, frac)
    counts = {"identical": 0, "divergent": 0}
    warmup, pos_tol = None, None
    for d in trial_dirs:
        vpath = os.path.join(d, "verification.json")
        if not os.path.isfile(vpath):
            continue
        with open(vpath, encoding="utf-8") as f:
            rep = json.load(f)
        max_err = rep["metrics"]["max_pos_err_m"]
        counts["identical" if max_err <= 1e-6 else "divergent"] += 1
        warmup = rep["metrics"]["warmup_skipped"]
        pos_tol = rep["tolerances"]["pos_tol_m"]
        if max_err <= 1e-6 and identical_trial is None:
            identical_trial = d
            sweeps["Identical trial"] = [(s["pos_tol_m"], s["frac_within"] * 100)
                                         for s in rep.get("sweep", [])]
        elif max_err > 1e-6 and divergent_trial is None:
            divergent_trial = d
            sweeps["Divergent trial"] = [(s["pos_tol_m"], s["frac_within"] * 100)
                                         for s in rep.get("sweep", [])]

    # ---------- Figure 1: per-tick position error ----------
    plt.figure(figsize=(6, 3.2))
    if identical_trial:
        e = per_tick_pos_err(ref_csv, os.path.join(identical_trial, "telemetry.csv"))
        plt.plot(range(len(e)), e, label=f"Zero position error ({counts['identical']}/{sum(counts.values())})", linewidth=1.5)
    if divergent_trial:
        e = per_tick_pos_err(ref_csv, os.path.join(divergent_trial, "telemetry.csv"))
        plt.plot(range(len(e)), e, label=f"Divergent ({counts['divergent']}/{sum(counts.values())})", linewidth=1.5)
    if pos_tol is None:
        print("No valid verification reports found.")
        return 1
    plt.axhline(pos_tol, linestyle="--", linewidth=1, label=f"{pos_tol} m tolerance")
    plt.axvline(warmup, linestyle=":", linewidth=1, color="grey",
                label=f"warm-up cutoff ({warmup} ticks)")
    plt.xlabel("Simulation tick")
    plt.ylabel("Position error vs reference (m)")
    plt.title("E1: Per-tick position error (identical vs divergent run)")
    plt.legend(fontsize=7)
    plt.tight_layout()
    p1 = os.path.join(OUT_DIR, "fig_e1_poserr.png")
    plt.savefig(p1, dpi=200)
    plt.close()

    # ---------- Figure 2: tolerance sweep ----------
    plt.figure(figsize=(6, 3.2))
    for label, pts in sweeps.items():
        if pts:
            xs = [t for t, _ in pts]
            ys = [f for _, f in pts]
            plt.plot(xs, ys, marker="o", label=label)
    plt.xlabel("Position tolerance (m)")
    plt.ylabel("Steps within tolerance (%)")
    plt.title("E1: Reproducibility vs position tolerance (sweep)")
    plt.ylim(0, 105)
    plt.grid(True, linewidth=0.3)
    plt.legend(fontsize=8)
    plt.tight_layout()
    p2 = os.path.join(OUT_DIR, "fig_e1_sweep.png")
    plt.savefig(p2, dpi=200)
    plt.close()

    print(f"Saved:\n  {p1}\n  {p2}")
    print(f"Identical trial: {identical_trial}")
    print(f"Divergent trial: {divergent_trial}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
