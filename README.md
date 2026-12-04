## 從哪裡開始

| 你想要 | 看這裡 |
|---|---|
| 先了解我們做了什麼、發現什麼 | [`docs/team_notes.md`](docs/team_notes.md)（中文摘要，含每個人報告可以切入的方向） |
| 查任何一個數字 | [`results/DATA.md`](results/DATA.md)（全部數據總表與欄位說明） |
| 自己做表格或畫圖 | `results/data/rate_points.csv`（180 個碼率點）、`results/data/per_frame.csv`（21,600 幀） |
| 簡報用的圖 | `figures_slides/`（11 張，配色統一：HEVC 藍、VVC 橘、EHVC 綠；要改就改 `make_slide_figures.py` 再重跑） |
| 其他現成的圖 | `results/RD_*.png`（主結果）、`results/extra/*.png`（額外實驗） |
| 查原始 log | `results/raw/`（HM、VTM 編碼 log 與 EHVC 輸出） |
| 畫自己的圖 | `python plot_example.py`（只需要 matplotlib，用法寫在檔案開頭） |
| 自己重跑或加新實驗 | 下面英文部分的 How to reproduce 與 Extra experiments |

# NEVC-1.0 (EHVC) vs. HEVC / VVC: reproduction details

Category B, Fully Learned Video Coding.

| Item | Value |
|---|---|
| Paper | Liao et al., "EHVC: Efficient Hierarchical Reference and Quality Structure for Neural Video Coding", ACM MM 2025, arXiv:2509.04118 |
| Repository | https://github.com/bytedance/NEVC (folder `NEVC-1.0-EHVC`) |
| Version | NEVC-1.0, commit `52a4c95e37b93729608079a9565cb0587f496dec` |
| Pretrained models | https://huggingface.co/ByteDance/NEVC1.0, revision `44d8db51b826d2f7aad05506b388ef3fde4bb90c` (`nevc1.0_intra.pth.tar`, `nevc1.0_inter.pth.tar`) |
| HEVC anchor | HM-18.0, `encoder_lowdelay_main10.cfg` (TA files, unmodified) |
| VVC anchor | VTM-24.0, `encoder_lowdelay_vtm.cfg` (TA files, unmodified) |

The NEVC source code is **not modified**. This folder only adds a driver that feeds raw YUV to
the released models and measures bitrate and Y-PSNR the same way HM/VTM do.

## Files

| File | Purpose |
|---|---|
| `scripts/01_setup_anchors.sh` | Builds HM-18.0 and VTM-24.0, encodes the three sequences at QP 37 (LDB) |
| `scripts/02_setup_ehvc.sh` | Clones NEVC at the commit above, creates the Python env, builds the rANS extension, downloads the checkpoints |
| `scripts/03_run_ehvc.sh` | Encodes and decodes the three sequences with EHVC at its 4 rate points |
| `scripts/04_verify_against_official.sh` | Optional check: driver vs. the official `test.py` on the first 17 frames |
| `scripts/05_analyze.sh` | RD table, RD curves, BD-rate (PCHIP) |
| `run_ehvc_yuv.py` | The YUV driver around the NEVC models |
| `analyze.py` | Parses logs and results, plots, computes BD-rate with the `bjontegaard` package |
| `scripts/06_anchor_recon.sh`, `06b_decode_hm_qp37.sh` | Extra: HM/VTM at all 4 QPs with reconstructed YUV kept (06b gets the HM QP 37 reconstruction by decoding the stream from 01) |
| `scripts/07_ehvc_extra.sh` | Extra: EHVC default run with more metrics, plus inference-time variants |
| `scripts/09_synthetic_motion.sh`, `make_synth.py` | Extra: synthetic static / panning clips coded with all three codecs |
| `scripts/08_analyze_extra.sh`, `analyze_extra.py` | Extra: tables and plots of 06, 07, 09 -> `results/extra/` |
| `make_slide_figures.py` | Draws the presentation figures in `figures_slides/` from the CSV files |
| `plot_example.py` | Example: RD curve with any metric, or per-frame curves, straight from the CSV files |
| `scripts/10_collect_raw.sh`, `export_data.py` | Copies all raw logs into `results/raw/` and writes `results/data/*.csv` and `results/DATA.md` |
| `docs/team_notes.md` | Summary of all findings for the team (Chinese) |
| `results/DATA.md` | **All experimental data in one place**: every rate point of every codec, setting and clip, with a description of each file and column |
| `results/data/rate_points.csv` | 180 rate points (bitrate, bpp, Y/U/V/RGB-PSNR, MS-SSIM, I-frame bits, mean P-frame bits, time) |
| `results/data/per_frame.csv` | 21,600 coded frames (frame type, bits, Y-PSNR, RGB-PSNR, MS-SSIM) |
| `results/raw/` | Unprocessed HM / VTM encoder logs (all 4 QPs, test sequences and synthetic clips) and EHVC driver outputs (default setting and 6 variants) |
| `results/` | Our raw data: `rd_data.csv`, `bd_rate.csv`, `RD_*.png`, `ehvc.json` (per-frame bits and Y-PSNR), encoder logs |

## How to reproduce

Tested on Ubuntu 24.04 (WSL2), GCC 13.3, CMake 3.28, RTX 3070 8 GB, Python 3.11, PyTorch 2.3.1 + cu121.
Requirements: `git cmake g++ make` (`sudo apt install build-essential cmake git`), [`uv`](https://docs.astral.sh/uv/), an NVIDIA GPU.

`<TA>` is the folder with the TA material (`Test Sequences/`, `HEVC Reference Encoders/`,
`VVC Reference Encoders/`, `Reference RD Data/`). Everything is built in `~/nevc_final`
(pass another work directory as the last argument to change it).

```bash
bash scripts/01_setup_anchors.sh "<TA>"     # HM under 1 h; VTM about 2.5 h (TestSeq2 is the slow one)
bash scripts/02_setup_ehvc.sh               # about 5 min, downloads about 3 GB
bash scripts/03_run_ehvc.sh                 # about 35 min on an RTX 3070
bash scripts/04_verify_against_official.sh  # optional, about 10 min
bash scripts/05_analyze.sh "<TA>"           # writes results/
```

Scripts 01 and 02 are independent and can run at the same time.

## Experimental setup

| | HEVC | VVC | EHVC |
|---|---|---|---|
| Software | HM-18.0 | VTM-24.0 | NEVC-1.0 |
| Configuration | LDB, IntraPeriod -1 | LDB, IntraPeriod -1 | low delay, intra period -1 (first frame intra only), 1-frame encoder lookahead, feature reset interval 32 (repo default) |
| Rate points | QP 22, 27, 32 (TA data), 37 (ours) | same | the 4 rate points stored in the checkpoints (`q_index` 0-3) |
| Frames | 120 | 120 | 120 |

The released inter model only contains 4 quantisation scales, so these are the only 4 bitrates
it can produce; no finer rate control is available in this release.

How EHVC is measured (`run_ehvc_yuv.py`):

- **Input.** The released models are RGB models. Each 8-bit YUV 4:2:0 frame is converted to RGB
  with bilinear chroma upsampling and the full-range BT.601 matrix, kept in floating point.
- **Coding loop.** Same as `run_test()` in the official `test.py`: same DPB handling, reset
  interval, hierarchical frame index (`frame_idx % 4`) and next-frame lookahead.
- **Bitrate.** Real bitstreams are written (one file per frame) and decoded again.
  kbps = total file bytes x 8 x fps / 120 / 1000. Per-frame headers are included.
- **Y-PSNR.** The decoded RGB frame is converted back to YCbCr (BT.601) and the PSNR of Y is
  computed per frame against the original 8-bit Y plane, then averaged over the 120 frames
  (per-frame average, as in the HM/VTM summary line). Two variants are recorded:
  - *unrounded* (main result): Y is used as decoded, in floating point. HM/VTM report the PSNR
    of their 10-bit internal reconstruction, which also has no 8-bit output rounding, so this is
    the closest match to the anchor numbers.
  - *8-bit output*: Y is first rounded to 8 bit, as in a written 8-bit YUV file. This is
    0.006 - 0.114 dB lower and is reported next to the main result.
- **BD-rate.** `bjontegaard.bd_rate(..., method="pchip")`, anchor = HEVC or VVC (4 points), test
  = EHVC (4 points), integrated over the overlapping Y-PSNR range.

## Results

Bitrate (kbps) / Y-PSNR (dB). QP 22/27/32 are the TA reference values; the rest is ours.
EHVC Y-PSNR is the unrounded variant; the 8-bit-output values are in `results/rd_data.csv`.

| Sequence | Codec | Point 1 | Point 2 | Point 3 | Point 4 |
|---|---|---|---|---|---|
| TestSeq1 | HEVC (QP 37/32/27/22) | 275.64 / 29.9359 | 553.31 / 32.7632 | 1398.02 / 35.3244 | 8277.99 / 37.7583 |
| | VVC (QP 37/32/27/22) | 231.21 / 30.7071 | 443.46 / 33.3904 | 1013.02 / 35.7422 | 5773.18 / 37.9792 |
| | EHVC (q0-q3) | 1985.38 / 34.6888 | 3370.22 / 35.6229 | 6030.05 / 36.4879 | 10820.29 / 37.1857 |
| TestSeq2 | HEVC | 2518.56 / 25.6630 | 6340.14 / 28.5799 | 15354.84 / 32.0306 | 43439.51 / 36.8678 |
| | VVC | 2302.25 / 25.9134 | 5659.90 / 28.8200 | 13768.39 / 32.3013 | 39010.17 / 37.1003 |
| | EHVC | 8146.66 / 29.9672 | 11949.88 / 31.0945 | 18143.42 / 32.1706 | 26731.17 / 33.0209 |
| TestSeq3 | HEVC | 227.28 / 34.7736 | 410.64 / 37.6367 | 786.68 / 40.2082 | 2000.47 / 42.5039 |
| | VVC | 193.62 / 35.6053 | 345.16 / 38.3378 | 663.44 / 40.7146 | 1609.79 / 42.7887 |
| | EHVC | 595.52 / 40.2456 | 841.98 / 41.2727 | 1365.32 / 42.3042 | 2373.47 / 43.1429 |

BD-rate of EHVC (negative = EHVC saves bitrate):

| Sequence | vs. HEVC | vs. VVC | Y-PSNR range used |
|---|---|---|---|
| TestSeq1 (Mobcal) | **+105.56%** | **+256.81%** | 34.69 - 37.19 dB |
| TestSeq2 (ParkRun) | **+5.03%** | **+25.08%** | 29.97 - 33.02 dB |
| TestSeq3 (FourPeople) | **-26.33%** | **+5.32%** | 40.25 - 42.50 dB (HEVC), 40.25 - 42.79 dB (VVC) |

With the 8-bit-output Y-PSNR instead, the same six numbers are +108.53%, +261.58%, +5.23%,
+25.32%, -23.76% and +9.35%. The ranking of the codecs is the same either way.

RD curves: `results/RD_TestSeq1.png`, `RD_TestSeq2.png`, `RD_TestSeq3.png`, `RD_all.png`.

![RD curves](results/RD_all.png)

## Checks

- **HM and VTM builds.** Re-encoding TestSeq3 at QP 32 gives 410.6360 kbps / 37.6367 dB with
  our HM-18.0 build and 345.1560 kbps / 38.3378 dB with our VTM-24.0 build, both identical to
  the TA reference (`results/logs/TestSeq3_HM_LDB_QP32.log`, `TestSeq3_VTM_LDB_QP32.log`).
- **Repeatability.** The full EHVC run was done twice; per-frame bits and per-frame Y-PSNR of
  all 12 encodes were identical.
- **Driver vs. official `test.py`.** On the first 17 frames of each sequence, at all 4 rate
  points, the driver's bpp is within -0.38% .. +0.18% of the official script and RGB-PSNR is
  within +0.09 dB (`results/verify_*_17f.json`). The small difference comes from the official
  path reading 8-bit PNG input while the driver keeps the RGB input in floating point.
- **Bitstreams.** Every EHVC frame is decoded from the file that was written; the reported bits
  are the file sizes.

## Notes for interpreting the numbers

- The EHVC rate points sit at the high-quality end, so the BD-rate integration covers only the
  upper 27-35% of the anchors' PSNR range (roughly QP 22-29). Nothing can be said about EHVC at
  the QP 32/37 operating points.
- EHVC is trained and evaluated in RGB in the paper (bpp vs. RGB-PSNR). Here it is scored on
  Y-PSNR of 4:2:0 material, the domain HM/VTM optimise for, and the model also spends bits on
  full-resolution chroma. Our numbers are therefore not comparable with the paper's tables.
- This is not a reproduction of the paper's own tables: the paper's datasets (HEVC B-E, UVG,
  MCL-JCV) and its RGB protocol were not run. What is reproduced is the released code and
  weights running on the three course sequences.
- The YUV -> RGB conversion (BT.601, bilinear chroma upsampling) is our choice; the paper does
  not prescribe one for YUV input.
- Using BT.709 instead of BT.601 for the colour conversion changed Y-PSNR by about -0.05 to
  -0.11 dB and bitrate by under +1% in a 9-frame test, so the matrix choice does not explain
  the gaps above.
- The EHVC encoder reads one future frame (lookahead); HM/VTM LDB do not.
- EHVC P-frame time on the RTX 3070 at 720p: about 0.68 s encode, 0.56 s decode per frame,
  including entropy coding and file I/O.

## Extra experiments (not required by the assignment)

Run after the main steps; results go to `results/extra/` (`extra_report.md` holds all tables).

```bash
bash scripts/06_anchor_recon.sh             # several hours; 5 encoders in parallel
bash scripts/06b_decode_hm_qp37.sh          # optional shortcut for the HM QP 37 reconstructions
bash scripts/07_ehvc_extra.sh               # about 35 min per variant, 7 variants
bash scripts/09_synthetic_motion.sh         # about 1 h
bash scripts/08_analyze_extra.sh "<TA>"
```

What they cover, with the main outcome of each:

- **Other quality metrics.** BD-rate under U/V-PSNR, YUV-PSNR (6:1:1), RGB-PSNR and MS-SSIM(Y),
  with RGB-PSNR and MS-SSIM of HM/VTM computed from their 10-bit reconstructions. On TestSeq3,
  EHVC goes from +5.32% (Y-PSNR) to -5.47% (RGB-PSNR) against VVC; on TestSeq1 it stays behind
  under every metric.
- **Intra frame vs. inter frames.** EHVC's intra frame is within about 12% of VVC on all three
  sequences; the TestSeq1 loss comes from the inter frames (+178.52% vs. HEVC).
- **Synthetic motion.** On clips made from one frame (static, 1 px/frame, 0.5 px/frame pan) EHVC
  is furthest behind on the static clip, where HM codes the later frames with about 130 bits
  each and EHVC keeps spending bits.
- **Inference-time variants.** No lookahead, no hierarchy (`frame_idx` fixed to 1; the model was
  not trained this way), no feature reset, intra period 32, intra frame at the highest rate
  point. BD-rate against the default run is in `results/extra/extra_report.md`, section 4.
- **Per-frame PSNR and bits, complexity.**

All 18 TA reference points (HM and VTM, QP 22/27/32) were re-encoded in script 06 and are
identical to the TA data in bitrate and Y-PSNR. The scripts skip finished work when run again.

The driver options added for these runs (`--no_lookahead`, `--frame_idx_mode`, `--intra_q_index`,
`--seq_spec`) default to the official behaviour; the default run was repeated with the extended
driver and is bit-identical to the main run.
