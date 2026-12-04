#!/usr/bin/env python3
"""Figures for the presentation, drawn from results/data/*.csv and the BD-rate tables.

  python make_slide_figures.py          # writes figures_slides/*.png  (needs matplotlib)

Colour follows the codec everywhere: HEVC blue, VVC orange, EHVC aqua. A bar "vs. HEVC" is blue,
"vs. VVC" is orange. Every BD-rate is EHVC relative to that anchor; negative = EHVC saves bitrate.
"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(HERE, "results")
OUT = os.path.join(HERE, "figures_slides")
C = {"HEVC": "#257de0", "VVC": "#f47230", "EHVC": "#00b894"}
MK = {"HEVC": "o", "VVC": "s", "EHVC": "^"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
NAME = {"TestSeq1": "TestSeq1 (Mobcal)", "TestSeq2": "TestSeq2 (ParkRun)", "TestSeq3": "TestSeq3 (FourPeople)"}
plt.rcParams.update({
    "font.size": 13, "axes.titlesize": 15, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.edgecolor": "#bdbdbd", "axes.linewidth": 0.8, "axes.labelcolor": INK2, "text.color": INK,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
    "legend.frameon": False, "figure.dpi": 100, "savefig.dpi": 200, "savefig.facecolor": "white",
})


def rows(path):
    with open(os.path.join(RES, path)) as f:
        return list(csv.DictReader(f))


PTS, FRAMES = rows("data/rate_points.csv"), None


def frames(seq, codec, setting, point):
    global FRAMES
    if FRAMES is None:
        FRAMES = rows("data/per_frame.csv")
    fr = [r for r in FRAMES if (r["sequence"], r["codec"], r["setting"], r["point"]) == (seq, codec, setting, point)]
    assert len(fr) == 120, (seq, codec, setting, point)
    return fr


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(os.path.join(OUT, name), bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)
    print(name)


# ---------------------------------------------------------------------------------------------
def rd_axes(ax, seq, legend=True):
    curves = {}
    for codec, setting in (("HEVC", "LDB"), ("VVC", "LDB"), ("EHVC", "baseline")):
        p = sorted((float(r["bitrate_kbps"]), float(r["y_psnr_db"])) for r in PTS
                   if r["experiment"] == "main" and r["sequence"] == seq and r["codec"] == codec and r["setting"] == setting)
        curves[codec] = p
    lo = max(min(y for _, y in p) for p in curves.values())
    hi = min(max(curves["EHVC"])[1], max(max(y for _, y in curves[a]) for a in ("HEVC", "VVC")))
    ax.axhspan(lo, hi, color="#f1f1f1", zorder=0)
    lab = {"HEVC": "HEVC (HM-18.0)", "VVC": "VVC (VTM-24.0)", "EHVC": "EHVC (NEVC-1.0)"}
    for codec, p in curves.items():
        ax.plot(*zip(*p), color=C[codec], marker=MK[codec], markersize=8, linewidth=2,
                markeredgecolor="white", markeredgewidth=1.2, label=lab[codec])
    xmax = max(x for p in curves.values() for x, _ in p)
    ax.text(xmax, lo + 0.03 * (hi - lo), "PSNR range used for BD-rate", ha="right", va="bottom",
            fontsize=10.5, color=INK2)
    ax.set_xlim(0, xmax * 1.04)
    ax.set_xlabel("Bitrate (kbps)")
    ax.set_ylabel("Y-PSNR (dB)")
    ax.set_title(NAME[seq])
    if legend:
        ax.legend(loc="lower right", fontsize=11.5)


def fig_rd():
    for seq in NAME:
        fig, ax = plt.subplots(figsize=(8, 5.2))
        rd_axes(ax, seq)
        save(fig, f"01_rd_{seq}.png")
    fig, axes = plt.subplots(1, 3, figsize=(19, 5.4))
    for i, (ax, seq) in enumerate(zip(axes, NAME)):
        rd_axes(ax, seq, legend=(i == 2))
    fig.tight_layout(w_pad=2.5)
    save(fig, "01_rd_all.png")


# ---------------------------------------------------------------------------------------------
def pct(v):
    return f"{v:+.1f}%".replace("-", "−")


def hbar_panels(panels, row_names, values, title, name, sharex=False, figsize=None, note=None):
    """values[panel][row] = (vs_hevc, vs_vvc) or a single float (drawn in the EHVC colour)."""
    n = len(panels)
    fig, axes = plt.subplots(1, n, figsize=figsize or (6.2 * n, 1.2 + 0.95 * len(row_names)), sharex=sharex)
    axes = [axes] if n == 1 else list(axes)
    for k, (ax, pn) in enumerate(zip(axes, panels)):
        vals = [values[pn][r] for r in row_names]
        pair = isinstance(vals[0], tuple)
        flat = [x for v in vals for x in (v if pair else (v,)) if x is not None]
        if sharex:
            flat = [x for q in panels for v in values[q].values() for x in (v if pair else (v,)) if x is not None]
        lo, hi = min(flat + [0]), max(flat + [0])
        span = (hi - lo) or 1
        for i, v in enumerate(vals):
            y0 = len(row_names) - 1 - i
            items = [(y0 + 0.19, v[0], C["HEVC"]), (y0 - 0.19, v[1], C["VVC"])] if pair else [(y0, v, C["EHVC"])]
            for y, x, col in items:
                if x is None:
                    ax.text(0.02 * span, y, "no overlap", va="center", fontsize=10.5, color=INK2)
                    continue
                ax.barh(y, x, height=0.34 if pair else 0.5, color=col)
                ax.text(x + (0.02 if x >= 0 else -0.02) * span, y, pct(x), va="center",
                        ha="left" if x >= 0 else "right", fontsize=11.5)
        ax.axvline(0, color="#8a8a8a", linewidth=1)
        ax.set_xlim(lo - (0.24 * span if lo < 0 else 0.03 * span), hi + 0.26 * span)
        ax.set_yticks(range(len(row_names)))
        ax.set_yticklabels(row_names[::-1] if k == 0 else [], color=INK, fontsize=12.5)
        ax.set_ylim(-0.6, len(row_names) - 0.4)
        ax.grid(axis="y", visible=False)
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0)
        ax.set_title(pn, fontsize=13.5)
        ax.set_xlabel("BD-rate (%)")
        ax.xaxis.set_major_formatter(lambda x, _: f"{x:+.0f}".replace("-", "−") if x else "0")
    if isinstance(next(iter(values[panels[0]].values())), tuple):
        h = [plt.Rectangle((0, 0), 1, 1, color=C["HEVC"]), plt.Rectangle((0, 0), 1, 1, color=C["VVC"])]
        fig.legend(h, ["EHVC vs. HEVC", "EHVC vs. VVC"], loc="upper right", ncol=2, fontsize=12,
                   bbox_to_anchor=(0.995, 1.0))
    fig.suptitle(title, x=0.01, ha="left", fontsize=16, fontweight="bold")
    if n > 1 and not sharex:
        note = (note + "  " if note else "") + "The x scale differs between panels."
    if note:
        fig.text(0.01, -0.01, note, fontsize=11, color=INK2, ha="left", va="top")
    fig.tight_layout(rect=(0, 0, 1, 0.95), w_pad=2.0)
    save(fig, name)


def fig_bd_main():
    bd = {(r["sequence"], r["comparison"].split()[-1]): float(r["bd_rate_percent"]) for r in rows("bd_rate.csv")}
    vals = {"": {NAME[s]: (bd[s, "HEVC"], bd[s, "VVC"]) for s in NAME}}
    hbar_panels([""], list(NAME.values()), vals, "BD-rate of EHVC (Y-PSNR, PCHIP)", "02_bd_rate_main.png",
                figsize=(10, 4.6), note="Positive: EHVC needs more bitrate than the anchor at the same Y-PSNR.")


def fig_bd_metrics():
    t = {(r["sequence"], r["anchor"]): r for r in rows("extra/bd_rate_metrics.csv")}
    cols = [("Y-PSNR", "Y-PSNR"), ("YUV-PSNR (6:1:1)", "YUV-PSNR (6:1:1)"), ("RGB-PSNR", "RGB-PSNR"),
            ("MS-SSIM(Y) in dB", "MS-SSIM (Y)")]

    def g(s, a, c):
        v = t[s, a][c]
        return float(v) if v not in ("", "n/a", "nan") else None
    vals = {NAME[s]: {lab: (g(s, "HEVC", c), g(s, "VVC", c)) for c, lab in cols} for s in NAME}
    hbar_panels(list(NAME.values()), [lab for _, lab in cols], vals,
                "BD-rate of EHVC under different quality metrics", "03_bd_rate_metrics.png",
                note="Y-PSNR is the assignment metric. HM / VTM RGB-PSNR and MS-SSIM are computed from their reconstructed pictures.")


def bdrate(anchor, test):
    import bjontegaard as bd
    return bd.bd_rate([a[0] for a in anchor], [a[1] for a in anchor], [a[0] for a in test], [a[1] for a in test],
                      method="pchip", require_matching_points=False, min_overlap=0)


def fig_bd_ip():
    """Intra frame only / inter frames only, recomputed from per_frame.csv (same definition as analyze_extra.py)."""
    def curve(seq, codec, setting, sel):
        out = []
        for r in PTS:
            if r["experiment"] == "main" and r["sequence"] == seq and r["codec"] == codec and r["setting"] == setting:
                fr = [x for x in frames(seq, codec, setting, r["point"]) if sel(int(x["frame"]))]
                kbps = sum(int(x["bits"]) for x in fr) * float(r["fps"]) / len(fr) / 1000
                out.append((kbps, sum(float(x["y_psnr_db"]) for x in fr) / len(fr)))
        return sorted(out)
    vals = {}
    for s in NAME:
        d = {}
        for lab, sel in (("I frame only", lambda i: i == 0), ("P frames only", lambda i: i > 0), ("All frames", lambda i: True)):
            e = curve(s, "EHVC", "baseline", sel)
            d[lab] = tuple(bdrate(curve(s, a, "LDB", sel), e) for a in ("HEVC", "VVC"))
        vals[NAME[s]] = d
        print("  ", s, {k: tuple(round(x, 2) for x in v) for k, v in d.items()})
    hbar_panels(list(NAME.values()), ["I frame only", "P frames only", "All frames"], vals,
                "Where the gap comes from: intra frame vs. inter frames (Y-PSNR BD-rate)", "04_bd_rate_intra_inter.png")


def fig_synth():
    t = {}
    for r in rows("extra/synthetic_motion.csv"):
        t.setdefault(r["clip"], {})[r["codec"]] = [tuple(float(x) for x in r[k].split("/")) for k in list(r)[2:]]
    lab = {"static": "Static", "pan1.0": "Pan, 1 px / frame", "pan0.5": "Pan, 0.5 px / frame"}
    vals = {}
    for s, nm in (("TestSeq1", "Frame 0 of Mobcal"), ("TestSeq3", "Frame 0 of FourPeople")):
        vals[nm] = {lab[m]: tuple(bdrate(sorted(t[f"{s}_{m}"][a]), sorted(t[f"{s}_{m}"]["EHVC"])) for a in ("HM", "VTM"))
                    for m in lab}
        print("  ", s, {k: tuple(round(x, 2) for x in v) for k, v in vals[nm].items()})
    hbar_panels(list(vals), list(lab.values()), vals, "Synthetic clips (512x320, 120 frames): Y-PSNR BD-rate of EHVC",
                "06_synthetic_bd_rate.png",
                note="EHVC is furthest behind when nothing moves; sub-pixel motion narrows the gap.")


def fig_variants():
    lab = [("no_lookahead", "No encoder lookahead"), ("flat_hier", "No hierarchy (all frames level 1)"),
           ("ip32", "Intra period 32"), ("no_reset", "No feature reset"),
           ("iq3", "I frame at highest rate point"), ("iq3_no_reset", "I frame at q3 + no reset")]
    t = {}
    for r in rows("extra/ablation.csv"):
        if r["bd_rate_vs_default_percent"]:
            t[r["sequence"], r["variant"]] = float(r["bd_rate_vs_default_percent"])
    vals = {NAME[s]: {l: t[s, v] for v, l in lab} for s in NAME}
    hbar_panels(list(NAME.values()), [l for _, l in lab], vals,
                "EHVC inference settings: BD-rate against the default setting", "07_variants.png", sharex=True,
                note="Positive: the changed setting needs more bitrate, i.e. the default (paper) design is better. "
                     "Inference only, no retraining.")


# ---------------------------------------------------------------------------------------------
def frame_plot(specs, title, name, note=None):
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(11, 6.6), sharex=True, gridspec_kw={"height_ratios": [1, 1.15]})
    for seq, codec, setting, point, label in specs:
        fr = frames(seq, codec, setting, point)
        y = [float(r["y_psnr_db"]) for r in fr]
        b = [int(r["bits"]) / 1000 for r in fr]
        a1.plot(y, color=C[codec], linewidth=2, label=label)
        a2.semilogy(b, color=C[codec], linewidth=2)
    a1.set_ylabel("Y-PSNR (dB)")
    a2.set_ylabel("kbit per frame (log)")
    a2.set_xlabel("Frame")
    a2.set_xlim(0, 119)
    a1.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, fontsize=11.5, borderaxespad=0.2,
              handlelength=1.6, columnspacing=1.6)
    fig.suptitle(title, x=0.01, ha="left", fontsize=16, fontweight="bold")
    if note:
        fig.text(0.01, -0.01, note, fontsize=11, color=INK2, ha="left", va="top")
    fig.tight_layout(rect=(0, 0, 1, 0.97))
    save(fig, name)


def kb(seq, codec, setting, point):
    r = next(r for r in PTS if (r["sequence"], r["codec"], r["setting"], r["point"]) == (seq, codec, setting, point))
    return f"{float(r['bitrate_kbps']):.0f} kbps, {float(r['y_psnr_db']):.2f} dB"


def fig_frames():
    s = "TestSeq1"
    frame_plot([(s, "HEVC", "LDB", "QP27", f"HEVC QP27 ({kb(s, 'HEVC', 'LDB', 'QP27')})"),
                (s, "VVC", "LDB", "QP27", f"VVC QP27 ({kb(s, 'VVC', 'LDB', 'QP27')})"),
                (s, "EHVC", "baseline", "q1", f"EHVC q1 ({kb(s, 'EHVC', 'baseline', 'q1')})")],
               "TestSeq1 (Mobcal): per-frame quality and bits at similar Y-PSNR", "05_per_frame_TestSeq1.png")
    s = "TestSeq1_static"
    frame_plot([(s, "HEVC", "LDB", "QP27", f"HEVC QP27 ({kb(s, 'HEVC', 'LDB', 'QP27')})"),
                (s, "VVC", "LDB", "QP27", f"VVC QP27 ({kb(s, 'VVC', 'LDB', 'QP27')})"),
                (s, "EHVC", "baseline", "q1", f"EHVC q1 ({kb(s, 'EHVC', 'baseline', 'q1')})")],
               "Static clip (frame 0 of Mobcal repeated 120 times)", "06_synthetic_static_per_frame.png",
               note="HM / VTM code a good I frame once and skip the rest. EHVC starts lower, keeps spending bits, "
                    "and pays again at each feature reset (every 32 frames).")


if __name__ == "__main__":
    fig_rd()
    fig_bd_main()
    fig_bd_metrics()
    fig_bd_ip()
    fig_frames()
    fig_synth()
    fig_variants()
