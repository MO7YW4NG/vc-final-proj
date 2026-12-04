#!/usr/bin/env python3
"""Starting point for your own figures. Needs only matplotlib; reads the CSV files in results/data/.

  python plot_example.py rd TestSeq3 rgb_psnr_db            # RD curve with any metric column
  python plot_example.py frames TestSeq1 EHVC:baseline:q1 VVC:LDB:QP27 EHVC:no_reset:q1
                                                             # per-frame bits and Y-PSNR
Metric columns: y_psnr_db, u_psnr_db, v_psnr_db, rgb_psnr_db, msssim_y (see results/DATA.md).
Output goes to my_figures/ (not tracked by git).
"""
import csv
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "results", "data")
OUT = os.path.join(HERE, "my_figures")


def rows(name):
    with open(os.path.join(DATA, name)) as f:
        return list(csv.DictReader(f))


def rd(seq, metric):
    fig, ax = plt.subplots(figsize=(6, 4.5))
    for codec, setting in (("HEVC", "LDB"), ("VVC", "LDB"), ("EHVC", "baseline")):
        pts = sorted((float(r["bitrate_kbps"]), float(r[metric])) for r in rows("rate_points.csv")
                     if r["sequence"] == seq and r["codec"] == codec and r["setting"] == setting and r[metric])
        ax.plot(*zip(*pts), marker="o", label=codec)
    ax.set_xlabel("Bitrate (kbps)"); ax.set_ylabel(metric); ax.set_title(seq); ax.grid(alpha=0.4); ax.legend()
    return fig, f"rd_{seq}_{metric}.png"


def frames(seq, specs):
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 6), sharex=True)
    data = rows("per_frame.csv")
    for spec in specs:
        codec, setting, point = spec.split(":")
        fr = [r for r in data if r["sequence"] == seq and (r["codec"], r["setting"], r["point"]) == (codec, setting, point)]
        assert fr, f"nothing matches {spec}"
        a1.plot([float(r["y_psnr_db"]) for r in fr], label=spec)
        a2.semilogy([int(r["bits"]) for r in fr], label=spec)
    a1.set_ylabel("Y-PSNR (dB)"); a2.set_ylabel("bits"); a2.set_xlabel("frame"); a1.set_title(seq)
    a1.grid(alpha=0.4); a2.grid(alpha=0.4); a1.legend(fontsize=8)
    return fig, f"frames_{seq}.png"


if __name__ == "__main__":
    if len(sys.argv) < 4 or sys.argv[1] not in ("rd", "frames"):
        sys.exit(__doc__)
    fig, name = rd(sys.argv[2], sys.argv[3]) if sys.argv[1] == "rd" else frames(sys.argv[2], sys.argv[3:])
    os.makedirs(OUT, exist_ok=True)
    fig.tight_layout(); fig.savefig(os.path.join(OUT, name), dpi=160)
    print(os.path.join(OUT, name))
