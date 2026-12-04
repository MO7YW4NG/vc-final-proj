#!/usr/bin/env python3
"""Flatten every raw result in results/ into two CSV files and one Markdown data sheet.

  python export_data.py [results_dir]

Reads   results/raw/ehvc_variants/ehvc_*.json   (EHVC, default setting and 6 inference variants)
        results/raw/anchor_logs/*.log           (HM / VTM encoder logs, QP 22/27/32/37)
        results/extra/anchor_metrics.json       (RGB-PSNR / MS-SSIM of the HM / VTM reconstructions)
        results/raw/synthetic/                  (synthetic static / panning clips, all three codecs)
        results/bd_rate.csv, results/extra/bd_rate_metrics.csv
Writes  results/data/rate_points.csv   one row per (experiment, sequence, codec, setting, point)
        results/data/per_frame.csv     one row per coded frame
        results/DATA.md                all tables in readable form
No number is computed here except means over frames; everything else is copied from the raw files.
"""
import csv
import glob
import json
import os
import re
import sys

RES = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
OUT = os.path.join(RES, "data")
SEQ = {"TestSeq1": ("Mobcal", 1280, 720, 50), "TestSeq2": ("ParkRun", 1280, 720, 50),
       "TestSeq3": ("FourPeople", 1280, 720, 60)}
VARIANTS = [("baseline", "default (official test.py settings)"),
            ("no_lookahead", "encoder does not see the next frame"),
            ("flat_hier", "no hierarchy: frame_idx fixed to 1 for every P frame"),
            ("no_reset", "feature reset disabled (reset_interval 0)"),
            ("ip32", "intra period 32"),
            ("iq3", "intra frame always coded at q3"),
            ("iq3_no_reset", "intra frame at q3 and feature reset disabled")]
POC = re.compile(r"^POC\s+(\d+).*?(I|P|B)-SLICE.*?\)\s+(\d+) bits \[Y ([\d.]+) dB\s+U ([\d.]+) dB\s+V ([\d.]+) dB")
SUMMARY = re.compile(r"\s*(\d+)\s+a\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)")
TIME = re.compile(r"\s*Total Time:\s+([\d.]+) sec")


def parse_log(path):
    frames, summ, t = {}, None, None
    with open(path, errors="ignore") as f:
        for line in f:
            m = POC.match(line)
            if m:
                frames[int(m.group(1))] = (m.group(2), int(m.group(3)), float(m.group(4)))
                continue
            m = SUMMARY.match(line)
            if m and summ is None:
                summ = [float(x) for x in m.groups()[1:]]
            m = TIME.match(line)
            if m:
                t = float(m.group(1))
    assert summ and len(frames) == 120, path
    return [frames[i] for i in range(120)], summ, t


def f(v, nd=4):
    return "" if v is None else f"{v:.{nd}f}"


def main():
    os.makedirs(OUT, exist_ok=True)
    pts, frames = [], []
    pcols = ["experiment", "sequence", "width", "height", "fps", "codec", "setting", "point", "frames",
             "bitrate_kbps", "bpp", "y_psnr_db", "y_psnr_8bit_output_db", "u_psnr_db", "v_psnr_db",
             "rgb_psnr_db", "msssim_y", "i_frame_bits", "mean_p_frame_bits", "enc_s_per_frame",
             "dec_s_per_frame", "peak_gpu_mem_mb"]
    fcols = ["experiment", "sequence", "codec", "setting", "point", "frame", "frame_type", "bits",
             "y_psnr_db", "rgb_psnr_db", "msssim_y"]

    def add_ehvc(exp, seq, w, h, setting, q, r):
        fb = r["frame_bits"]
        pts.append([exp, seq, w, h, r["fps"], "EHVC", setting, q, r["frames"], f(r["bitrate_kbps"]),
                    f(r["bpp"], 6), f(r["y_psnr_unrounded_db"]), f(r["y_psnr_db"]),
                    f(r["u_psnr_unrounded_db"]), f(r["v_psnr_unrounded_db"]), f(r["rgb_psnr_db"]),
                    f(r["msssim_y"], 6), fb[0], f(sum(fb[1:]) / (len(fb) - 1), 1),
                    f(r["avg_p_enc_ms"] / 1000, 3), f(r["avg_p_dec_ms"] / 1000, 3),
                    f(r["peak_gpu_mem_mb"], 0)])
        for i in range(r["frames"]):
            frames.append([exp, seq, "EHVC", setting, q, i, r["frame_type"][i], fb[i],
                           f(r["frame_y_psnr_unrounded"][i]), f(r["frame_rgb_psnr"][i]),
                           f(r["frame_msssim_y"][i], 6)])

    def add_anchor(exp, seq, w, h, fps, codec, qp, log, extra=None):
        fr, (kbps, y, u, v), t = parse_log(log)
        bits = [x[1] for x in fr]
        e = extra or {}
        pts.append([exp, seq, w, h, fps, codec, "LDB", f"QP{qp}", 120, f(kbps), f(kbps * 1000 / fps / w / h, 6),
                    f(y), "", f(u), f(v), f(e.get("rgb_psnr_db")), f(e.get("msssim_y"), 6), bits[0],
                    f(sum(bits[1:]) / 119, 1), f(t / 120 if t else None, 3), "", ""])
        for i, (typ, b, yp) in enumerate(fr):
            frames.append([exp, seq, codec, "LDB", f"QP{qp}", i, typ, b, f(yp),
                           f(e["frame_rgb_psnr"][i]) if e else "", f(e["frame_msssim_y"][i], 6) if e else ""])

    # --- main experiment and inference variants -------------------------------------------------
    am = json.load(open(os.path.join(RES, "extra", "anchor_metrics.json")))
    for seq, (_, w, h, fps) in SEQ.items():
        for codec, tag in (("HEVC", "HM"), ("VVC", "VTM")):
            for qp in (22, 27, 32, 37):
                add_anchor("main", seq, w, h, fps, codec, qp,
                           os.path.join(RES, "raw", "anchor_logs", f"{seq}_{tag}_LDB_QP{qp}.log"),
                           am[f"{seq}/{codec}/QP{qp}"])
    for name, _ in VARIANTS:
        d = json.load(open(os.path.join(RES, "raw", "ehvc_variants", f"ehvc_{name}.json")))
        for seq, (_, w, h, _) in SEQ.items():
            for q in ("q0", "q1", "q2", "q3"):
                add_ehvc("main" if name == "baseline" else "variant", seq, w, h, name, q, d[seq][q])

    # --- synthetic clips ---------------------------------------------------------------------
    sd = os.path.join(RES, "raw", "synthetic")
    syn = json.load(open(os.path.join(sd, "ehvc_synth.json")))
    for clip in sorted(syn):
        fps = syn[clip]["q0"]["fps"]
        for codec, tag in (("HEVC", "HM"), ("VVC", "VTM")):
            for qp in (22, 27, 32, 37):
                add_anchor("synthetic", clip, 512, 320, fps, codec, qp,
                           os.path.join(sd, "anchor_logs", f"{clip}_{tag}_QP{qp}.log"))
        for q in ("q0", "q1", "q2", "q3"):
            add_ehvc("synthetic", clip, 512, 320, "baseline", q, syn[clip][q])

    for name, cols, rows in (("rate_points.csv", pcols, pts), ("per_frame.csv", fcols, frames)):
        with open(os.path.join(OUT, name), "w", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(cols)
            w.writerows(rows)

    # --- Markdown data sheet -----------------------------------------------------------------
    md = []
    say = md.append
    say("# Experimental data\n")
    say("Generated by `export_data.py` from the raw files in `results/raw/`. Do not edit by hand.\n")
    say("| File | Content |\n|---|---|")
    say(f"| `data/rate_points.csv` | {len(pts)} rate points: every sequence, codec, setting and point, all metrics |")
    say(f"| `data/per_frame.csv` | {len(frames)} coded frames: bits, Y-PSNR, RGB-PSNR, MS-SSIM per frame |")
    say("| `raw/anchor_logs/` | HM-18.0 / VTM-24.0 encoder logs of the three test sequences, QP 22/27/32/37 |")
    say("| `raw/ehvc_variants/` | EHVC driver output (`ehvc_<setting>.json`) and console logs for the default setting and 6 variants |")
    say("| `raw/synthetic/` | Synthetic clips: HM / VTM logs and EHVC driver output |")
    say("| `rd_data.csv`, `bd_rate.csv`, `RD_*.png` | Main result (required by the assignment) |")
    say("| `extra/` | Tables and plots of the extra experiments |")
    say("| `verify_*.json` | Driver vs. official `test.py`, first 17 frames |\n")
    say("Conventions")
    say("- Bitrate: EHVC from the size of the written bitstream files; HM / VTM from the encoder summary line.")
    say("- `y_psnr_db`: for HM / VTM the value in the encoder log (10-bit internal reconstruction, mean over frames); "
        "for EHVC the mean over frames of the PSNR of the unrounded float reconstruction. "
        "`y_psnr_8bit_output_db` is EHVC after rounding the output to 8 bit.")
    say("- `u_psnr_db`, `v_psnr_db`: encoder log for HM / VTM; for EHVC measured after 2x2 averaging the chroma planes.")
    say("- `rgb_psnr_db`, `msssim_y`: computed by us from the reconstructed pictures with the same code for all codecs "
        "(BT.601 full range, bilinear chroma upsampling). Not available for the synthetic anchors (reconstructions not kept).")
    say("- `enc_s_per_frame`: HM / VTM total encoder time / 120, single thread, measured with other encodes running "
        "in parallel (order of magnitude only). EHVC: mean over P frames on an RTX 3070; a few EHVC runs also shared the machine with other jobs "
        "(e.g. TestSeq1 q1), so use the median over runs, 0.64 s encode / 0.53 s decode, as the representative value.")
    say("- EHVC settings: " + "; ".join(f"`{a}` = {b}" for a, b in VARIANTS) + ".\n")

    def table(title, rows, cols):
        say(f"### {title}\n")
        idx = [pcols.index(c) for c in cols]
        say("| " + " | ".join(cols) + " |")
        say("|" + "---|" * len(cols))
        for r in rows:
            say("| " + " | ".join(str(r[i]) for i in idx) + " |")
        say("")

    full = ["codec", "point", "bitrate_kbps", "bpp", "y_psnr_db", "u_psnr_db", "v_psnr_db", "rgb_psnr_db",
            "msssim_y", "i_frame_bits", "mean_p_frame_bits", "enc_s_per_frame", "dec_s_per_frame"]
    say("## 1. Main experiment: 1280x720, 120 frames\n")
    for seq, (nm, _, _, fps) in SEQ.items():
        table(f"{seq} ({nm}, {fps} fps)", [r for r in pts if r[0] == "main" and r[1] == seq], full)

    say("## 2. BD-rate (PCHIP, EHVC relative to the anchor; negative = EHVC saves bitrate)\n")
    for fn in ("bd_rate.csv", os.path.join("extra", "bd_rate_metrics.csv")):
        rows = list(csv.reader(open(os.path.join(RES, fn))))
        say(f"`{fn.replace(os.sep, '/')}`\n")
        say("| " + " | ".join(rows[0]) + " |")
        say("|" + "---|" * len(rows[0]))
        for r in rows[1:]:
            say("| " + " | ".join(r) + " |")
        say("")

    say("## 3. EHVC inference variants\n")
    short = ["setting", "point", "bitrate_kbps", "y_psnr_db", "y_psnr_8bit_output_db", "rgb_psnr_db", "msssim_y",
             "i_frame_bits", "mean_p_frame_bits"]
    for seq, (nm, _, _, _) in SEQ.items():
        table(f"{seq} ({nm})", [r for r in pts if r[5] == "EHVC" and r[0] in ("main", "variant") and r[1] == seq], short)
    say("BD-rate of each variant against the default setting is in `extra/ablation.csv`.\n")

    say("## 4. Synthetic clips: 512x320, 120 frames, built from frame 0 of TestSeq1 / TestSeq3\n")
    scol = ["codec", "point", "bitrate_kbps", "y_psnr_db", "u_psnr_db", "v_psnr_db", "i_frame_bits",
            "mean_p_frame_bits"]
    for clip in sorted(syn):
        table(clip, [r for r in pts if r[0] == "synthetic" and r[1] == clip], scol)
    say("BD-rates are in `extra/synthetic_motion.csv`.")

    with open(os.path.join(RES, "DATA.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(md) + "\n")
    print(f"{len(pts)} rate points, {len(frames)} frames -> {OUT}, {os.path.join(RES, 'DATA.md')}")


if __name__ == "__main__":
    main()
