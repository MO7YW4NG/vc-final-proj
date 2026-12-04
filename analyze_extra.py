#!/usr/bin/env python3
"""Extra analysis for the report (run after scripts 06 and 07).

  1. anchors   HM/VTM reconstructions at QP 22/27/32/37 -> Y/U/V-PSNR (from the logs), RGB-PSNR and
               MS-SSIM(Y) (computed here from the 10-bit reconstruction); check against the TA data
  2. metrics   BD-rate of EHVC vs. HEVC / VVC under Y-PSNR, U, V, YUV(6:1:1), RGB-PSNR, MS-SSIM(Y)
  3. split     BD-rate of the intra frame alone and of the 119 inter frames alone
  4. ablation  BD-rate of each inference-time EHVC variant vs. the default EHVC run
  5. frames    per-frame Y-PSNR / bits plots

  python analyze_extra.py --work ~/nevc_final --ref_csv "<TA>/Reference RD Data/reference_rd_data.csv" \
                          --main_json results/ehvc.json --out_dir results/extra
"""
import argparse
import csv
import json
import os
import re

import bjontegaard as bd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import scipy.ndimage
import torch
from pytorch_msssim import ms_ssim

W, H, N = 1280, 720, 120
FPS = {"TestSeq1": 50, "TestSeq2": 50, "TestSeq3": 60}
NAME = {"TestSeq1": "Mobcal", "TestSeq2": "ParkRun", "TestSeq3": "FourPeople"}
QPS = (22, 27, 32, 37)
KR, KG, KB = 0.299, 0.587, 0.114
VARIANTS = {"no_lookahead": "no lookahead", "flat_hier": "no hierarchy (frame_idx = 1)",
            "no_reset": "no feature reset", "ip32": "intra period 32",
            "iq3": "intra frame at q3", "iq3_no_reset": "intra at q3 + no reset"}


def to_rgb(y, uv):
    """float Y (h,w), UV (2,h/2,w/2) on the 8-bit scale -> RGB in [0,1]; same as run_ehvc_yuv.py."""
    yf = y / 255.0
    uvf = scipy.ndimage.zoom(uv / 255.0, (1, 2, 2), order=1)
    cb, cr = uvf[0], uvf[1]
    r = yf + (2 - 2 * KR) * (cr - 0.5)
    b = yf + (2 - 2 * KB) * (cb - 0.5)
    g = (yf - KR * r - KB * b) / KG
    return np.clip(np.stack([r, g, b]), 0.0, 1.0)


def read_frame(f, dtype):
    y = np.frombuffer(f.read(W * H * dtype().itemsize), dtype=dtype).reshape(H, W).astype(np.float32)
    uv = np.frombuffer(f.read(W * H // 2 * dtype().itemsize), dtype=dtype).reshape(2, H // 2, W // 2)
    return y, uv.astype(np.float32)


def psnr(a, b, peak):
    return 10 * np.log10(peak ** 2 / np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))


def parse_log(path):
    frames, summary = [], None
    pat = re.compile(r"^POC\s+(\d+).*?\)\s+(\d+) bits \[Y ([\d.]+) dB\s+U ([\d.]+) dB\s+V ([\d.]+) dB")
    with open(path, errors="ignore") as f:
        for line in f:
            m = pat.match(line)
            if m:
                frames.append((int(m.group(1)), int(m.group(2)), float(m.group(3))))
            m = re.match(r"\s*(\d+)\s+a\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)", line)
            if m and summary is None:
                summary = [float(m.group(i)) for i in range(2, 6)]
            m = re.match(r"\s*Total Time:\s+([\d.]+) sec", line)
            if m:
                enc_time = float(m.group(1))
    frames.sort()
    assert len(frames) == N and summary, path
    return {"bitrate_kbps": summary[0], "y_psnr_db": summary[1], "u_psnr_db": summary[2],
            "v_psnr_db": summary[3], "frame_bits": [f[1] for f in frames],
            "frame_y_psnr": [f[2] for f in frames], "enc_time_s": enc_time}


def eval_recon(orig_path, rec_path):
    """RGB-PSNR and MS-SSIM(Y) of a 10-bit HM/VTM reconstruction (also Y-PSNR as a cross-check)."""
    size = os.path.getsize(rec_path)
    assert size == W * H * 3 * N, f"{rec_path}: expected 16-bit samples, got {size} bytes"
    py, prgb, pms = [], [], []
    with open(orig_path, "rb") as fo, open(rec_path, "rb") as fr:
        for _ in range(N):
            y, uv = read_frame(fo, np.uint8)
            yr, uvr = read_frame(fr, np.uint16)
            yr, uvr = yr / 4.0, uvr / 4.0            # 10-bit -> 8-bit scale, no rounding
            py.append(psnr(y, yr, 255.0))
            prgb.append(psnr(to_rgb(y, uv), to_rgb(yr, uvr), 1.0))
            pms.append(ms_ssim(torch.from_numpy(yr)[None, None], torch.from_numpy(y)[None, None],
                               data_range=255.0).item())
    return {"y_psnr_recon_db": float(np.mean(py)), "rgb_psnr_db": float(np.mean(prgb)),
            "msssim_y": float(np.mean(pms)), "frame_rgb_psnr": [round(p, 4) for p in prgb],
            "frame_msssim_y": [round(p, 6) for p in pms]}


def bdr(ra, da, rt, dt):
    """BD-rate (%) of test vs anchor, PCHIP; None when the quality ranges do not overlap."""
    a = sorted(zip(ra, da))
    t = sorted(zip(rt, dt))
    lo, hi = max(min(da), min(dt)), min(max(da), max(dt))
    if hi <= lo:
        return None
    try:
        return float(bd.bd_rate([x[0] for x in a], [x[1] for x in a], [x[0] for x in t], [x[1] for x in t],
                                method="pchip", require_matching_points=False, min_overlap=0))
    except Exception as e:  # e.g. non-monotonic curve
        print("  BD-rate failed:", e)
        return None


def fmt(v):
    return "n/a" if v is None else f"{v:+.2f}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default=os.path.expanduser("~/nevc_final"))
    ap.add_argument("--ref_csv", required=True)
    ap.add_argument("--main_json", required=True, help="results/ehvc.json of the main experiment")
    ap.add_argument("--out_dir", default="results/extra")
    args = ap.parse_args()
    os.makedirs(args.out_dir, exist_ok=True)
    torch.set_num_threads(8)
    rec_dir = os.path.join(args.work, "anchor_rec")
    ex_dir = os.path.join(args.work, "results_extra")
    out = lambda n: os.path.join(args.out_dir, n)
    report = []

    def say(s=""):
        print(s, flush=True)
        report.append(s)

    # ---------------------------------------------------------------- 1. anchors
    cache = out("anchor_metrics.json")
    anchors = json.load(open(cache)) if os.path.exists(cache) else {}
    for seq in FPS:
        for codec, tagc in (("HEVC", "HM"), ("VVC", "VTM")):
            for qp in QPS:
                key = f"{seq}/{codec}/QP{qp}"
                tag = f"{seq}_{tagc}_LDB_QP{qp}"
                if key in anchors or not os.path.exists(os.path.join(rec_dir, "logs", tag + ".done")):
                    continue
                r = parse_log(os.path.join(rec_dir, "logs", tag + ".log"))
                r.update(eval_recon(os.path.join(args.work, "seq", seq + ".yuv"),
                                    os.path.join(rec_dir, "rec", tag + ".yuv")))
                anchors[key] = r
                print(f"{key}: {r['bitrate_kbps']:.2f} kbps Y {r['y_psnr_db']:.4f} (recon {r['y_psnr_recon_db']:.4f}) "
                      f"RGB {r['rgb_psnr_db']:.4f} MS-SSIM {r['msssim_y']:.5f}", flush=True)
                json.dump(anchors, open(cache, "w"), indent=1)

    missing = [f"{s_} {c} QP{q}" for s_ in FPS for c in ("HEVC", "VVC") for q in QPS if f"{s_}/{c}/QP{q}" not in anchors]
    if missing:
        say("NOTE: anchor reconstructions not available (encode did not finish): " + ", ".join(missing) +
            ". BD-rates for these sequence/anchor pairs use the remaining points.")
        say()
    say("## 1. Our anchor encodes vs. the TA reference (QP 22/27/32) and vs. our first QP 37 run")
    n_same = n_all = 0
    with open(args.ref_csv) as f:
        for r in csv.DictReader(f):
            a = anchors.get(f"{r['sequence']}/{r['codec']}/QP{r['qp']}")
            if a:
                same = abs(a["bitrate_kbps"] - float(r["bitrate_kbps"])) < 1e-3 and \
                    abs(a["y_psnr_db"] - float(r["y_psnr_db"])) < 1e-4
                n_all += 1
                n_same += same
                if not same:
                    say(f"  DIFF {r['sequence']} {r['codec']} QP{r['qp']}: ours {a['bitrate_kbps']} / {a['y_psnr_db']}, "
                        f"TA {r['bitrate_kbps']} / {r['y_psnr_db']}")
    say(f"  {n_same} of {n_all} re-encoded TA points are identical (bitrate and Y-PSNR).")
    d = [abs(a["y_psnr_db"] - a["y_psnr_recon_db"]) for a in anchors.values()]
    if d:
        say(f"  Y-PSNR from the written reconstruction vs. the encoder log: max difference {max(d):.4f} dB.")

    # ---------------------------------------------------------------- EHVC runs
    def load(name):
        p = os.path.join(ex_dir, f"ehvc_{name}.json")
        return json.load(open(p)) if os.path.exists(p) else None
    base = load("baseline")
    main_run = json.load(open(args.main_json))
    if base:
        same = all(base[s][q]["frame_bits"] == main_run[s][q]["frame_bits"] and
                   base[s][q]["frame_y_psnr"] == main_run[s][q]["frame_y_psnr"]
                   for s in main_run for q in main_run[s] if s in base and q in base[s])
        say(f"  EHVC default run repeated a third time: per-frame bits and Y-PSNR identical to the main run: {same}")
    else:
        return

    def ehvc_pts(run, seq, metric):
        qs = sorted(run[seq])
        return [run[seq][q]["bitrate_kbps"] for q in qs], [metric(run[seq][q]) for q in qs]

    def anchor_pts(seq, codec, metric):
        ks = [f"{seq}/{codec}/QP{qp}" for qp in QPS if f"{seq}/{codec}/QP{qp}" in anchors]
        return [anchors[k]["bitrate_kbps"] for k in ks], [metric(anchors[k]) for k in ks]

    ms_db = lambda v: -10 * np.log10(1 - v)
    metrics = [
        ("Y-PSNR", lambda r: r["y_psnr_unrounded_db"], lambda r: r["y_psnr_db"]),
        ("U-PSNR", lambda r: r["u_psnr_unrounded_db"], lambda r: r["u_psnr_db"]),
        ("V-PSNR", lambda r: r["v_psnr_unrounded_db"], lambda r: r["v_psnr_db"]),
        ("YUV-PSNR (6:1:1)",
         lambda r: (6 * r["y_psnr_unrounded_db"] + r["u_psnr_unrounded_db"] + r["v_psnr_unrounded_db"]) / 8,
         lambda r: (6 * r["y_psnr_db"] + r["u_psnr_db"] + r["v_psnr_db"]) / 8),
        ("RGB-PSNR", lambda r: r["rgb_psnr_db"], lambda r: r["rgb_psnr_db"]),
        ("MS-SSIM(Y) in dB", lambda r: ms_db(r["msssim_y"]), lambda r: ms_db(r["msssim_y"])),
    ]

    # ---------------------------------------------------------------- 2. metrics
    say()
    say("## 2. BD-rate of EHVC under different quality metrics (negative = EHVC saves bitrate)")
    rows = []
    for seq in FPS:
        if seq not in base:
            continue
        for codec in ("HEVC", "VVC"):
            if len(anchor_pts(seq, codec, lambda r: 0)[0]) < 3:
                continue
            vals = []
            for mname, me, ma in metrics:
                rt, dt = ehvc_pts(base, seq, me)
                ra, da = anchor_pts(seq, codec, ma)
                vals.append(bdr(ra, da, rt, dt))
            rows.append([seq, codec] + vals)
    say("| Sequence | Anchor | " + " | ".join(m[0] for m in metrics) + " |")
    say("|---|---|" + "---|" * len(metrics))
    for r in rows:
        say(f"| {r[0]} ({NAME[r[0]]}) | {r[1]} | " + " | ".join(fmt(v) for v in r[2:]) + " |")
    with open(out("bd_rate_metrics.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sequence", "anchor"] + [m[0] for m in metrics])
        for r in rows:
            w.writerow(r[:2] + ["" if v is None else f"{v:.4f}" for v in r[2:]])

    # full table of all points and metrics
    with open(out("all_metrics.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sequence", "codec", "point", "bitrate_kbps", "y_psnr_db", "u_psnr_db", "v_psnr_db",
                    "rgb_psnr_db", "msssim_y"])
        for seq in FPS:
            for codec in ("HEVC", "VVC"):
                for qp in QPS:
                    a = anchors.get(f"{seq}/{codec}/QP{qp}")
                    if a:
                        w.writerow([seq, codec, f"QP{qp}", f"{a['bitrate_kbps']:.4f}", f"{a['y_psnr_db']:.4f}",
                                    f"{a['u_psnr_db']:.4f}", f"{a['v_psnr_db']:.4f}", f"{a['rgb_psnr_db']:.4f}",
                                    f"{a['msssim_y']:.6f}"])
            for q in sorted(base.get(seq, {})):
                r = base[seq][q]
                w.writerow([seq, "EHVC", q, f"{r['bitrate_kbps']:.4f}", f"{r['y_psnr_unrounded_db']:.4f}",
                            f"{r['u_psnr_unrounded_db']:.4f}", f"{r['v_psnr_unrounded_db']:.4f}",
                            f"{r['rgb_psnr_db']:.4f}", f"{r['msssim_y']:.6f}"])

    # RD plots in RGB-PSNR and MS-SSIM
    style = {"HEVC": ("HEVC (HM-18.0)", "tab:blue", "o"), "VVC": ("VVC (VTM-24.0)", "tab:green", "s"),
             "EHVC": ("EHVC (NEVC-1.0)", "tab:red", "^")}
    for mi, fname, ylabel in ((4, "RD_rgb_psnr.png", "RGB-PSNR (dB)"), (5, "RD_msssim.png", "MS-SSIM of Y (dB)"),
                              (1, "RD_u_psnr.png", "U-PSNR (dB)")):
        fig, axes = plt.subplots(1, 3, figsize=(18, 5))
        for ax, seq in zip(axes, FPS):
            for codec in ("HEVC", "VVC"):
                ra, da = anchor_pts(seq, codec, metrics[mi][2])
                ax.plot(ra, da, marker=style[codec][2], color=style[codec][1], label=style[codec][0])
            if seq in base:
                rt, dt = ehvc_pts(base, seq, metrics[mi][1])
                ax.plot(rt, dt, marker="^", color="tab:red", label=style["EHVC"][0])
            ax.set_xlabel("Bitrate (kbps)")
            ax.set_ylabel(ylabel)
            ax.set_title(f"{seq} ({NAME[seq]})")
            ax.grid(True, alpha=0.4)
            ax.legend(loc="lower right")
        fig.tight_layout()
        fig.savefig(out(fname), dpi=130)
        plt.close(fig)

    # ---------------------------------------------------------------- 3. intra / inter split
    say()
    say("## 3. Intra frame and inter frames separately (Y-PSNR BD-rate of EHVC)")
    say("| Sequence | Anchor | frame 0 only (intra) | frames 1-119 only (inter) | all frames |")
    say("|---|---|---|---|---|")
    split_rows = []
    for seq in FPS:
        if seq not in base:
            continue
        qs = sorted(base[seq])
        e_i = ([base[seq][q]["frame_bits"][0] for q in qs], [base[seq][q]["frame_y_psnr_unrounded"][0] for q in qs])
        e_p = ([sum(base[seq][q]["frame_bits"][1:]) for q in qs],
               [float(np.mean(base[seq][q]["frame_y_psnr_unrounded"][1:])) for q in qs])
        for codec in ("HEVC", "VVC"):
            ks = [f"{seq}/{codec}/QP{qp}" for qp in QPS if f"{seq}/{codec}/QP{qp}" in anchors]
            if len(ks) < 3:
                continue
            a_i = ([anchors[k]["frame_bits"][0] for k in ks], [anchors[k]["frame_y_psnr"][0] for k in ks])
            a_p = ([sum(anchors[k]["frame_bits"][1:]) for k in ks],
                   [float(np.mean(anchors[k]["frame_y_psnr"][1:])) for k in ks])
            rt, dt = ehvc_pts(base, seq, metrics[0][1])
            ra, da = anchor_pts(seq, codec, metrics[0][2])
            v = [bdr(*a_i, *e_i), bdr(*a_p, *e_p), bdr(ra, da, rt, dt)]
            split_rows.append([seq, codec] + v)
            say(f"| {seq} ({NAME[seq]}) | {codec} | {fmt(v[0])} | {fmt(v[1])} | {fmt(v[2])} |")
    say()
    say("Share of the intra frame in the total bits, and average bits of a P frame relative to the I frame:")
    say("| Sequence | Codec / point | I-frame share of all bits | mean P-frame bits / I-frame bits | Y-PSNR (dB) |")
    say("|---|---|---|---|---|")
    for seq in FPS:
        ent = [(f"EHVC {q}", base[seq][q]["frame_bits"], base[seq][q]["y_psnr_unrounded_db"]) for q in sorted(base.get(seq, {}))]
        for codec in ("HEVC", "VVC"):
            for qp in QPS:
                a = anchors.get(f"{seq}/{codec}/QP{qp}")
                if a:
                    ent.append((f"{codec} QP{qp}", a["frame_bits"], a["y_psnr_db"]))
        for name, fb, p in ent:
            say(f"| {seq} | {name} | {100 * fb[0] / sum(fb):.1f}% | {100 * np.mean(fb[1:]) / fb[0]:.2f}% | {p:.2f} |")

    # ---------------------------------------------------------------- 4. ablation
    say()
    say("## 4. Inference-time variants of the released EHVC model (Y-PSNR BD-rate vs. the default run;")
    say("   positive = the variant needs more bitrate, i.e. the removed tool was helping)")
    names = [v for v in VARIANTS if load(v)]
    say("| Sequence | " + " | ".join(VARIANTS[v] for v in names) + " |")
    say("|---|" + "---|" * len(names))
    abl = {}
    for seq in FPS:
        vals = []
        for v in names:
            run = load(v)
            if seq not in run or len(run[seq]) < 4:
                vals.append(None)
                continue
            rt, dt = ehvc_pts(run, seq, metrics[0][1])
            ra, da = ehvc_pts(base, seq, metrics[0][1])
            vals.append(bdr(ra, da, rt, dt))
        abl[seq] = vals
        say(f"| {seq} ({NAME[seq]}) | " + " | ".join(fmt(x) for x in vals) + " |")
    say()
    say("The same variants against the anchors (Y-PSNR BD-rate, EHVC variant vs. HEVC / vs. VVC):")
    say("| Sequence | default | " + " | ".join(VARIANTS[v] for v in names) + " |")
    say("|---|---|" + "---|" * len(names))
    for seq in FPS:
        cells = []
        for v in ["baseline"] + names:
            run = load(v)
            pair = []
            for codec in ("HEVC", "VVC"):
                ra, da = anchor_pts(seq, codec, metrics[0][2])
                if len(ra) < 3 or seq not in run or len(run[seq]) < 4:
                    pair.append(None)
                    continue
                rt, dt = ehvc_pts(run, seq, metrics[0][1])
                pair.append(bdr(ra, da, rt, dt))
            cells.append(f"{fmt(pair[0])} / {fmt(pair[1])}")
        say(f"| {seq} ({NAME[seq]}) | " + " | ".join(cells) + " |")
    with open(out("ablation.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["sequence", "variant", "point", "bitrate_kbps", "y_psnr_db", "rgb_psnr_db", "msssim_y",
                    "bd_rate_vs_default_percent"])
        for seq in FPS:
            for v in ["baseline"] + names:
                run = load(v)
                for q in sorted(run.get(seq, {})):
                    r = run[seq][q]
                    b = "" if v == "baseline" or abl[seq][names.index(v)] is None else f"{abl[seq][names.index(v)]:.4f}"
                    w.writerow([seq, v, q, f"{r['bitrate_kbps']:.4f}", f"{r['y_psnr_unrounded_db']:.4f}",
                                f"{r['rgb_psnr_db']:.4f}", f"{r['msssim_y']:.6f}", b])
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    for ax, seq in zip(axes, FPS):
        for v, col in zip(["baseline"] + names, ["tab:red", "tab:orange", "tab:purple", "tab:brown", "tab:gray", "tab:cyan", "tab:olive"]):
            run = load(v)
            if seq in run:
                r, d_ = ehvc_pts(run, seq, metrics[0][1])
                ax.plot(r, d_, marker="^", color=col, label="default" if v == "baseline" else VARIANTS[v])
        ax.set_xlabel("Bitrate (kbps)")
        ax.set_ylabel("Y-PSNR (dB)")
        ax.set_title(f"{seq} ({NAME[seq]}): EHVC variants")
        ax.grid(True, alpha=0.4)
        ax.legend(loc="lower right")
    fig.tight_layout()
    fig.savefig(out("RD_ablation.png"), dpi=130)
    plt.close(fig)

    # ---------------------------------------------------------------- 5. per-frame plots
    fig, axes = plt.subplots(2, 3, figsize=(18, 8))
    for col, seq in enumerate(FPS):
        if seq not in base:
            continue
        e = base[seq]["q1"]
        ax = axes[0, col]
        ax.plot(e["frame_y_psnr_unrounded"], color="tab:red", label=f"EHVC q1 ({e['bitrate_kbps']:.0f} kbps)")
        axb = axes[1, col]
        axb.semilogy(np.array(e["frame_bits"]) / 1000, color="tab:red", label="EHVC q1")
        for codec, c in (("HEVC", "tab:blue"), ("VVC", "tab:green")):
            ks = [f"{seq}/{codec}/QP{qp}" for qp in QPS if f"{seq}/{codec}/QP{qp}" in anchors]
            if not ks:
                continue
            k = min(ks, key=lambda k: abs(anchors[k]["y_psnr_db"] - e["y_psnr_unrounded_db"]))
            a = anchors[k]
            ax.plot(a["frame_y_psnr"], color=c, label=f"{codec} {k.split('/')[-1]} ({a['bitrate_kbps']:.0f} kbps)")
            axb.semilogy(np.array(a["frame_bits"]) / 1000, color=c, label=f"{codec} {k.split('/')[-1]}")
        for v, c in (("no_reset", "tab:brown"), ("flat_hier", "tab:purple")):
            run = load(v)
            if run and seq in run and "q1" in run[seq]:
                ax.plot(run[seq]["q1"]["frame_y_psnr_unrounded"], color=c, linewidth=0.8, alpha=0.8,
                        label=f"EHVC q1, {VARIANTS[v]}")
        ax.set_title(f"{seq} ({NAME[seq]}): Y-PSNR per frame")
        ax.set_xlabel("frame")
        ax.set_ylabel("Y-PSNR (dB)")
        ax.grid(True, alpha=0.4)
        ax.legend(fontsize=8)
        axb.set_title(f"{seq}: bits per frame")
        axb.set_xlabel("frame")
        axb.set_ylabel("kbit (log)")
        axb.grid(True, alpha=0.4)
        axb.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(out("per_frame.png"), dpi=130)
    plt.close(fig)

    say()
    say("## 5. PSNR drift: mean Y-PSNR of frames 1-30 minus frames 91-119 (dB; positive = quality drops)")
    say("| Sequence | Codec / point | first 30 | last 29 | drop |")
    say("|---|---|---|---|---|")
    for seq in FPS:
        ent = [(f"EHVC {q}", base[seq][q]["frame_y_psnr_unrounded"]) for q in sorted(base.get(seq, {}))]
        nr = load("no_reset")
        if nr and seq in nr:
            ent += [(f"EHVC {q}, no feature reset", nr[seq][q]["frame_y_psnr_unrounded"]) for q in sorted(nr[seq])]
        for codec in ("HEVC", "VVC"):
            for qp in (22, 27):
                a = anchors.get(f"{seq}/{codec}/QP{qp}")
                if a:
                    ent.append((f"{codec} QP{qp}", a["frame_y_psnr"]))
        for name, p in ent:
            a_, b_ = np.mean(p[1:31]), np.mean(p[91:])
            say(f"| {seq} | {name} | {a_:.2f} | {b_:.2f} | {a_ - b_:+.2f} |")

    # ---------------------------------------------------------------- 6. complexity
    say()
    say("## 6. Complexity (720p; EHVC on one RTX 3070, HM/VTM single thread while other encodes were running)")
    say("| Codec | encode s/frame (median over runs for EHVC) | decode s/frame | note |")
    say("|---|---|---|---|")
    e = [base[s][q] for s in base for q in base[s]]
    say(f"| EHVC | {np.median([r['avg_p_enc_ms'] for r in e]) / 1000:.2f} | {np.median([r['avg_p_dec_ms'] for r in e]) / 1000:.2f} "
        f"| GPU, peak allocated memory {max(r['peak_gpu_mem_mb'] for r in e) / 1024:.1f} GB |")
    for codec in ("HEVC", "VVC"):
        t = [a["enc_time_s"] / N for k, a in anchors.items() if f"/{codec}/" in k]
        if t:
            say(f"| {codec} | {min(t):.1f} - {max(t):.1f} | not measured | CPU, 1 thread |")

    # ---------------------------------------------------------------- 7. synthetic motion
    sdir = os.path.join(args.work, "synth")
    if os.path.exists(os.path.join(sdir, "ehvc_synth.json")):
        syn = json.load(open(os.path.join(sdir, "ehvc_synth.json")))
        say()
        say("## 7. Synthetic global pan made from frame 0 (512x320, 120 frames, 50 fps)")
        say("| Clip | EHVC vs. HEVC | EHVC vs. VVC | kbps at about equal Y-PSNR: HEVC QP27 / VVC QP27 / EHVC (nearest point) |")
        say("|---|---|---|---|")
        srows = []
        for clip in sorted(syn):
            if len(syn[clip]) < 4:
                continue
            rt, dt = ehvc_pts(syn, clip, metrics[0][1])
            vals, txt = [], []
            for tagc in ("HM", "VTM"):
                pts = []
                for qp in QPS:
                    with open(os.path.join(sdir, "logs", f"{clip}_{tagc}_QP{qp}.log"), errors="ignore") as f:
                        for line in f:
                            m = re.match(r"\s*(\d+)\s+a\s+([\d.]+)\s+([\d.]+)", line)
                            if m:
                                pts.append((float(m.group(2)), float(m.group(3))))
                                break
                assert len(pts) == 4, (clip, tagc)
                vals.append(bdr([p[0] for p in pts], [p[1] for p in pts], rt, dt))
                txt.append(f"{pts[1][0]:.0f} kbps @ {pts[1][1]:.2f} dB")
                srows.append([clip, tagc] + [f"{p[0]:.2f}/{p[1]:.4f}" for p in pts])
            ref_psnr = pts[1][1]
            i = int(np.argmin([abs(d_ - ref_psnr) for d_ in dt]))
            txt.append(f"{rt[i]:.0f} kbps @ {dt[i]:.2f} dB")
            srows.append([clip, "EHVC"] + [f"{r:.2f}/{d_:.4f}" for r, d_ in zip(rt, dt)])
            say(f"| {clip} | {fmt(vals[0])} | {fmt(vals[1])} | " + " / ".join(txt) + " |")
        with open(out("synthetic_motion.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["clip", "codec", "point1 kbps/Y-PSNR", "point2", "point3", "point4"])
            w.writerows(srows)

    with open(out("extra_report.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(report) + "\n")


if __name__ == "__main__":
    main()
