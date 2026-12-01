"""Plot the collision impulse profile from a run's oracle.json (real data).
Usage: python scripts/plot_impulse.py data/<run_id>/oracle.json
Output: results/phase5/fig_impulse.png
"""
from __future__ import annotations
import json, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT_DIR = os.path.join("results", "phase5")


def main() -> int:
    if len(sys.argv) < 2:
        print("Usage: python scripts/plot_impulse.py <oracle.json>")
        return 2
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(sys.argv[1], encoding="utf-8") as f:
        rep = json.load(f)
    events = rep["collision"]["events"]
    if not events:
        print("No collision events in this oracle.json.")
        return 1
    frames = [e["frame"] for e in events]
    imp = [e["impulse"] for e in events]
    f0 = frames[0]
    rel = [fr - f0 for fr in frames]

    plt.figure(figsize=(6, 3.2))
    plt.plot(rel[:40], imp[:40], marker="o", markersize=3)
    plt.yscale("log")
    plt.xlabel("Frames since first contact")
    plt.ylabel("Normal-impulse magnitude (log scale)")
    plt.title("Collision impulse decay (single sustained episode)")
    plt.tight_layout()
    p = os.path.join(OUT_DIR, "fig_impulse.png")
    plt.savefig(p, dpi=200)
    print(f"Saved {p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())