#!/usr/bin/env python3
"""Synthetic motion test: turn frame 0 of a sequence into 120-frame clips with a known global pan.

Frame 0 (1280x720, 4:2:0) is upsampled to 4:4:4, a 1024x640 window is moved horizontally by
`step` full-resolution pixels per frame, and the window is 2x2-averaged to 512x320. So
  step 0 -> static,  step 2 -> exactly 1 pixel/frame,  step 1 -> exactly 0.5 pixel/frame
at the output resolution, with identical anti-aliasing in all three clips. Output: 8-bit yuv420p.

  python make_synth.py seq/TestSeq1.yuv synth/
"""
import os
import sys

import numpy as np
import scipy.ndimage

W, H, N = 1280, 720, 120
WW, WH = 1024, 640
src, out_dir = sys.argv[1], sys.argv[2]
os.makedirs(out_dir, exist_ok=True)
name = os.path.basename(src)[:-4]
with open(src, "rb") as f:
    y = np.frombuffer(f.read(W * H), np.uint8).reshape(H, W).astype(np.float64)
    uv = np.frombuffer(f.read(W * H // 2), np.uint8).reshape(2, H // 2, W // 2).astype(np.float64)
planes = np.concatenate([y[None], scipy.ndimage.zoom(uv, (1, 2, 2), order=1)])     # 3 x 720 x 1280


def pool(a, k):
    c, h, w = a.shape
    return a.reshape(c, h // k, k, w // k, k).mean(axis=(2, 4))


for tag, step in (("static", 0), ("pan1.0", 2), ("pan0.5", 1)):
    with open(os.path.join(out_dir, f"{name}_{tag}.yuv"), "wb") as f:
        for i in range(N):
            win = planes[:, 40:40 + WH, i * step:i * step + WW]
            f.write(np.clip(np.round(pool(win[:1], 2)), 0, 255).astype(np.uint8).tobytes())
            f.write(np.clip(np.round(pool(win[1:], 4)), 0, 255).astype(np.uint8).tobytes())
    print("wrote", f"{name}_{tag}.yuv", WW // 2, "x", WH // 2)
