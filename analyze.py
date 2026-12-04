#!/usr/bin/env python3
"""Collect RD points (TA reference QP22/27/32 + our QP37 + EHVC), plot RD curves, compute BD-rate (PCHIP).

  python analyze.py --ref_csv "<TA>/Reference RD Data/reference_rd_data.csv" \
                    --hm_logs <work>/hm/logs --vtm_logs <work>/vtm/logs \
                    --ehvc_json <work>/results/ehvc.json --out_dir results
"""
import argparse
import csv
import glob
import json
import os
import re

import bjontegaard as bd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

SEQ_DESC = {"TestSeq1": "Mobcal, complex scene, 50 fps", "TestSeq2": "ParkRun, fast motion, 50 fps",
            "TestSeq3": "FourPeople, normal, 60 fps"}


def parse_summary(log_path):
    """HM/VTM summary line: '<frames> a <kbps> <Y> <U> <V> <YUV>'."""
    with open(log_path, errors="ignore") as f:
        for line in f:
            m = re.match(r"\s*(\d+)\s+a\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", line)
            if m:
                return int(m.group(1)), float(m.group(2)), float(m.group(3))
    raise RuntimeError(f"no summary line in {log_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref_csv", required=True)
    ap.add_argument("--hm_logs", required=True)
    ap.add_argument("--vtm_logs", required=True)
    ap.add_argument("--ehvc_json", required=True)
    ap.add_argument("--out_dir", default="results")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)

    rows = []  # sequence, codec, point, source, bitrate_kbps, y_psnr_db
    with open(args.ref_csv) as f:
        for r in csv.DictReader(f):
            rows.append([r["sequence"], r["codec"], f"QP{r['qp']}", "TA reference",
                         float(r["bitrate_kbps"]), float(r["y_psnr_db"])])
    for codec, d, pat in (("HEVC", args.hm_logs, "HM"), ("VVC", args.vtm_logs, "VTM")):
        for log in sorted(glob.glob(os.path.join(d, f"TestSeq*_{pat}_LDB_QP*.log"))):
            seq, qp = re.match(r"(TestSeq\d)_.*_QP(\d+)\.log", os.path.basename(log)).groups()
            if any(r[0] == seq and r[1] == codec and r[2] == f"QP{qp}" for r in rows):
                continue
            frames, kbps, ypsnr = parse_summary(log)
            assert frames == 120, log
            rows.append([seq, codec, f"QP{qp}", "ours", kbps, ypsnr])
    with open(args.ehvc_json) as f:
        ehvc = json.load(f)
    rows8 = []  # EHVC with Y-PSNR measured after rounding the decoded Y to 8 bit
    for seq, pts in ehvc.items():
        for q, r in pts.items():
            assert r["frames"] == 120
            rows.append([seq, "EHVC", q, "ours", r["bitrate_kbps"], r["y_psnr_unrounded_db"]])
            rows8.append([seq, "EHVC", q, "ours", r["bitrate_kbps"], r["y_psnr_db"]])
    rows.sort(key=lambda r: (r[0], r[1], r[4]))
    with open(os.path.join(args.out_dir, "rd_data.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sequence", "codec", "point", "source", "bitrate_kbps", "y_psnr_db",
                    "y_psnr_8bit_output_db"])
        for r in rows:
            p8 = [x[5] for x in rows8 if x[:3] == r[:3]]
            w.writerow(r[:4] + [f"{r[4]:.4f}", f"{r[5]:.4f}", f"{p8[0]:.4f}" if p8 else ""])

    def curve(seq, codec, src=None):
        pts = [(r[4], r[5]) for r in (src or rows) if r[0] == seq and r[1] == codec]
        return [p[0] for p in pts], [p[1] for p in pts]

    style = {"HEVC": ("HEVC (HM-18.0, LDB)", "tab:blue", "o"), "VVC": ("VVC (VTM-24.0, LDB)", "tab:green", "s"),
             "EHVC": ("EHVC (NEVC-1.0)", "tab:red", "^")}
    bd_rows = []
    fig_all, axes = plt.subplots(1, 3, figsize=(18, 5))
    for ax_all, seq in zip(axes, sorted(SEQ_DESC)):
        fig, ax = plt.subplots(figsize=(7, 5))
        for a in (ax, ax_all):
            for codec in ("HEVC", "VVC", "EHVC"):
                r, d = curve(seq, codec)
                lab, col, mk = style[codec]
                a.plot(r, d, marker=mk, color=col, label=lab, linewidth=1.8, markersize=6)
            a.set_xlabel("Bitrate (kbps)")
            a.set_ylabel("Y-PSNR (dB)")
            a.set_title(f"{seq} ({SEQ_DESC[seq]}), 1280x720, 120 frames")
            a.grid(True, alpha=0.4)
            a.legend(loc="lower right")
        fig.tight_layout()
        fig.savefig(os.path.join(args.out_dir, f"RD_{seq}.png"), dpi=160)
        plt.close(fig)

        r_t, d_t = curve(seq, "EHVC")
        for anchor in ("HEVC", "VVC"):
            r_a, d_a = curve(seq, anchor)
            lo, hi = max(min(d_a), min(d_t)), min(max(d_a), max(d_t))
            val = bd.bd_rate(r_a, d_a, r_t, d_t, method="pchip", require_matching_points=False,
                             min_overlap=0)
            bdp = bd.bd_psnr(r_a, d_a, r_t, d_t, method="pchip", require_matching_points=False,
                             min_overlap=0)
            ov_a = (hi - lo) / (max(d_a) - min(d_a))
            ov_t = (hi - lo) / (max(d_t) - min(d_t))
            r8, d8 = curve(seq, "EHVC", rows8)
            val8 = bd.bd_rate(r_a, d_a, r8, d8, method="pchip", require_matching_points=False,
                              min_overlap=0)
            bd_rows.append([seq, f"EHVC vs. {anchor}", val, bdp, lo, hi, ov_a, ov_t, val8])
    fig_all.tight_layout()
    fig_all.savefig(os.path.join(args.out_dir, "RD_all.png"), dpi=140)

    with open(os.path.join(args.out_dir, "bd_rate.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sequence", "comparison", "bd_rate_percent", "bd_psnr_db", "psnr_overlap_lo_db",
                    "psnr_overlap_hi_db", "overlap_frac_of_anchor_range", "overlap_frac_of_ehvc_range",
                    "bd_rate_percent_8bit_output_psnr"])
        for r in bd_rows:
            w.writerow(r[:2] + [f"{x:.4f}" for x in r[2:]])

    print(f"{'sequence':9} {'codec':5} {'point':5} {'kbps':>11} {'Y-PSNR':>8}  source")
    for r in rows:
        print(f"{r[0]:9} {r[1]:5} {r[2]:5} {r[4]:11.2f} {r[5]:8.4f}  {r[3]}")
    print()
    print(f"{'sequence':9} {'comparison':14} {'BD-rate':>9} {'BD-PSNR':>9}  PSNR overlap (dB)   [BD-rate with 8-bit-output PSNR]")
    for r in bd_rows:
        print(f"{r[0]:9} {r[1]:14} {r[2]:+8.2f}% {r[3]:+8.3f}  {r[4]:.2f} - {r[5]:.2f} "
              f"({100*r[6]:.0f}% of anchor range, {100*r[7]:.0f}% of EHVC range)   [{r[8]:+.2f}%]")


if __name__ == "__main__":
    main()
