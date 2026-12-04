## 1. Our anchor encodes vs. the TA reference (QP 22/27/32) and vs. our first QP 37 run
  18 of 18 re-encoded TA points are identical (bitrate and Y-PSNR).
  Y-PSNR from the written reconstruction vs. the encoder log: max difference 0.0000 dB.
  EHVC default run repeated a third time: per-frame bits and Y-PSNR identical to the main run: True

## 2. BD-rate of EHVC under different quality metrics (negative = EHVC saves bitrate)
| Sequence | Anchor | Y-PSNR | U-PSNR | V-PSNR | YUV-PSNR (6:1:1) | RGB-PSNR | MS-SSIM(Y) in dB |
|---|---|---|---|---|---|---|---|
| TestSeq1 (Mobcal) | HEVC | +105.56% | +41.07% | -51.34% | +75.67% | +56.89% | +40.93% |
| TestSeq1 (Mobcal) | VVC | +256.81% | +182.28% | +69.37% | +232.58% | +183.17% | +156.87% |
| TestSeq2 (ParkRun) | HEVC | +5.03% | -50.05% | -41.22% | -1.76% | -3.04% | -30.71% |
| TestSeq2 (ParkRun) | VVC | +25.08% | -31.36% | +56.63% | +21.95% | +16.83% | -18.37% |
| TestSeq3 (FourPeople) | HEVC | -26.33% | -61.89% | n/a | -37.75% | -36.05% | -28.29% |
| TestSeq3 (FourPeople) | VVC | +5.32% | -35.00% | -54.15% | -7.33% | -5.47% | -1.77% |

## 3. Intra frame and inter frames separately (Y-PSNR BD-rate of EHVC)
| Sequence | Anchor | frame 0 only (intra) | frames 1-119 only (inter) | all frames |
|---|---|---|---|---|
| TestSeq1 (Mobcal) | HEVC | -5.87% | +178.52% | +105.56% |
| TestSeq1 (Mobcal) | VVC | +12.12% | +540.70% | +256.81% |
| TestSeq2 (ParkRun) | HEVC | -2.88% | +6.43% | +5.03% |
| TestSeq2 (ParkRun) | VVC | +10.05% | +27.40% | +25.08% |
| TestSeq3 (FourPeople) | HEVC | -27.51% | -19.64% | -26.33% |
| TestSeq3 (FourPeople) | VVC | -5.16% | +18.06% | +5.32% |

Share of the intra frame in the total bits, and average bits of a P frame relative to the I frame:
| Sequence | Codec / point | I-frame share of all bits | mean P-frame bits / I-frame bits | Y-PSNR (dB) |
|---|---|---|---|---|
| TestSeq1 | EHVC q0 | 9.2% | 8.31% | 34.69 |
| TestSeq1 | EHVC q1 | 8.5% | 9.07% | 35.62 |
| TestSeq1 | EHVC q2 | 7.2% | 10.85% | 36.49 |
| TestSeq1 | EHVC q3 | 5.5% | 14.34% | 37.19 |
| TestSeq1 | HEVC QP22 | 11.2% | 6.67% | 37.76 |
| TestSeq1 | HEVC QP27 | 40.1% | 1.25% | 35.32 |
| TestSeq1 | HEVC QP32 | 59.6% | 0.57% | 32.76 |
| TestSeq1 | HEVC QP37 | 63.3% | 0.49% | 29.94 |
| TestSeq1 | VVC QP22 | 15.3% | 4.67% | 37.98 |
| TestSeq1 | VVC QP27 | 52.6% | 0.76% | 35.74 |
| TestSeq1 | VVC QP32 | 69.7% | 0.37% | 33.39 |
| TestSeq1 | VVC QP37 | 71.6% | 0.33% | 30.71 |
| TestSeq2 | EHVC q0 | 3.4% | 23.60% | 29.97 |
| TestSeq2 | EHVC q1 | 3.4% | 23.53% | 31.09 |
| TestSeq2 | EHVC q2 | 3.2% | 25.05% | 32.17 |
| TestSeq2 | EHVC q3 | 2.9% | 28.17% | 33.02 |
| TestSeq2 | HEVC QP22 | 2.6% | 31.19% | 36.87 |
| TestSeq2 | HEVC QP27 | 4.9% | 16.23% | 32.03 |
| TestSeq2 | HEVC QP32 | 7.5% | 10.32% | 28.58 |
| TestSeq2 | HEVC QP37 | 11.0% | 6.82% | 25.66 |
| TestSeq2 | VVC QP22 | 2.8% | 29.70% | 37.10 |
| TestSeq2 | VVC QP27 | 5.3% | 15.11% | 32.30 |
| TestSeq2 | VVC QP32 | 8.1% | 9.54% | 28.82 |
| TestSeq2 | VVC QP37 | 11.7% | 6.33% | 25.91 |
| TestSeq3 | EHVC q0 | 9.8% | 7.70% | 40.25 |
| TestSeq3 | EHVC q1 | 9.6% | 7.92% | 41.27 |
| TestSeq3 | EHVC q2 | 8.3% | 9.25% | 42.30 |
| TestSeq3 | EHVC q3 | 6.7% | 11.75% | 43.14 |
| TestSeq3 | HEVC QP22 | 13.7% | 5.30% | 42.50 |
| TestSeq3 | HEVC QP27 | 21.5% | 3.07% | 40.21 |
| TestSeq3 | HEVC QP32 | 25.8% | 2.42% | 37.64 |
| TestSeq3 | HEVC QP37 | 28.4% | 2.12% | 34.77 |
| TestSeq3 | VVC QP22 | 15.0% | 4.76% | 42.79 |
| TestSeq3 | VVC QP27 | 22.7% | 2.86% | 40.71 |
| TestSeq3 | VVC QP32 | 27.0% | 2.28% | 38.34 |
| TestSeq3 | VVC QP37 | 29.3% | 2.03% | 35.61 |

## 4. Inference-time variants of the released EHVC model (Y-PSNR BD-rate vs. the default run;
   positive = the variant needs more bitrate, i.e. the removed tool was helping)
| Sequence | no lookahead | no hierarchy (frame_idx = 1) | no feature reset | intra period 32 | intra frame at q3 | intra at q3 + no reset |
|---|---|---|---|---|---|---|
| TestSeq1 (Mobcal) | +0.17% | +86.76% | -16.97% | +55.13% | -4.23% | -18.35% |
| TestSeq2 (ParkRun) | -0.34% | +5.21% | -2.39% | +5.13% | +0.38% | -1.93% |
| TestSeq3 (FourPeople) | +1.02% | +89.04% | +1.45% | +39.34% | -2.01% | +0.30% |

The same variants against the anchors (Y-PSNR BD-rate, EHVC variant vs. HEVC / vs. VVC):
| Sequence | default | no lookahead | no hierarchy (frame_idx = 1) | no feature reset | intra period 32 | intra frame at q3 | intra at q3 + no reset |
|---|---|---|---|---|---|---|---|
| TestSeq1 (Mobcal) | +105.56% / +256.81% | +105.16% / +254.91% | +284.75% / +572.57% | +63.44% / +176.59% | +223.59% / +450.32% | +99.23% / +250.17% | +64.81% / +183.13% |
| TestSeq2 (ParkRun) | +5.03% / +25.08% | +4.27% / +24.19% | +24.47% / +47.91% | +1.21% / +20.58% | +11.57% / +32.86% | +6.14% / +26.39% | +2.39% / +21.96% |
| TestSeq3 (FourPeople) | -26.33% / +5.32% | -25.59% / +6.30% | +42.01% / +102.31% | -25.76% / +5.41% | +5.67% / +49.33% | -28.21% / +3.18% | -26.50% / +4.79% |

## 5. PSNR drift: mean Y-PSNR of frames 1-30 minus frames 91-119 (dB; positive = quality drops)
| Sequence | Codec / point | first 30 | last 29 | drop |
|---|---|---|---|---|
| TestSeq1 | EHVC q0 | 33.98 | 35.18 | -1.20 |
| TestSeq1 | EHVC q1 | 35.07 | 36.05 | -0.98 |
| TestSeq1 | EHVC q2 | 36.09 | 36.83 | -0.74 |
| TestSeq1 | EHVC q3 | 36.84 | 37.52 | -0.68 |
| TestSeq1 | EHVC q0, no feature reset | 33.98 | 33.76 | +0.21 |
| TestSeq1 | EHVC q1, no feature reset | 35.07 | 34.91 | +0.16 |
| TestSeq1 | EHVC q2, no feature reset | 36.09 | 36.14 | -0.05 |
| TestSeq1 | EHVC q3, no feature reset | 36.84 | 37.43 | -0.59 |
| TestSeq1 | HEVC QP22 | 37.41 | 37.90 | -0.50 |
| TestSeq1 | HEVC QP27 | 34.81 | 35.58 | -0.77 |
| TestSeq1 | VVC QP22 | 37.64 | 38.11 | -0.47 |
| TestSeq1 | VVC QP27 | 35.20 | 36.03 | -0.84 |
| TestSeq2 | EHVC q0 | 29.77 | 30.11 | -0.33 |
| TestSeq2 | EHVC q1 | 30.90 | 31.23 | -0.33 |
| TestSeq2 | EHVC q2 | 31.95 | 32.32 | -0.37 |
| TestSeq2 | EHVC q3 | 32.77 | 33.19 | -0.41 |
| TestSeq2 | EHVC q0, no feature reset | 29.77 | 29.78 | -0.00 |
| TestSeq2 | EHVC q1, no feature reset | 30.90 | 31.06 | -0.16 |
| TestSeq2 | EHVC q2, no feature reset | 31.95 | 32.28 | -0.33 |
| TestSeq2 | EHVC q3, no feature reset | 32.77 | 33.20 | -0.43 |
| TestSeq2 | HEVC QP22 | 36.79 | 36.77 | +0.01 |
| TestSeq2 | HEVC QP27 | 31.90 | 31.95 | -0.04 |
| TestSeq2 | VVC QP22 | 37.02 | 36.98 | +0.04 |
| TestSeq2 | VVC QP27 | 32.16 | 32.16 | -0.00 |
| TestSeq3 | EHVC q0 | 40.28 | 40.13 | +0.15 |
| TestSeq3 | EHVC q1 | 41.35 | 41.14 | +0.21 |
| TestSeq3 | EHVC q2 | 42.42 | 42.17 | +0.26 |
| TestSeq3 | EHVC q3 | 43.27 | 43.00 | +0.27 |
| TestSeq3 | EHVC q0, no feature reset | 40.28 | 38.59 | +1.69 |
| TestSeq3 | EHVC q1, no feature reset | 41.35 | 39.79 | +1.56 |
| TestSeq3 | EHVC q2, no feature reset | 42.42 | 41.11 | +1.31 |
| TestSeq3 | EHVC q3, no feature reset | 43.27 | 42.29 | +0.98 |
| TestSeq3 | HEVC QP22 | 42.48 | 42.38 | +0.10 |
| TestSeq3 | HEVC QP27 | 40.33 | 39.94 | +0.38 |
| TestSeq3 | VVC QP22 | 42.81 | 42.62 | +0.18 |
| TestSeq3 | VVC QP27 | 40.87 | 40.40 | +0.47 |

## 6. Complexity (720p; EHVC on one RTX 3070, HM/VTM single thread while other encodes were running)
| Codec | encode s/frame (median over runs for EHVC) | decode s/frame | note |
|---|---|---|---|
| EHVC | 0.64 | 0.53 | GPU, peak allocated memory 5.0 GB |
| HEVC | 4.4 - 18.4 | not measured | CPU, 1 thread |
| VVC | 8.0 - 186.5 | not measured | CPU, 1 thread |

## 7. Synthetic global pan made from frame 0 (512x320, 120 frames, 50 fps)
| Clip | EHVC vs. HEVC | EHVC vs. VVC | kbps at about equal Y-PSNR: HEVC QP27 / VVC QP27 / EHVC (nearest point) |
|---|---|---|---|
| TestSeq1_pan0.5 | +178.84% | +280.00% | 460 kbps @ 35.32 dB / 347 kbps @ 35.48 dB / 1713 kbps @ 35.70 dB |
| TestSeq1_pan1.0 | +263.58% | +329.41% | 183 kbps @ 37.27 dB / 161 kbps @ 37.59 dB / 939 kbps @ 37.00 dB |
| TestSeq1_static | +294.49% | +344.88% | 126 kbps @ 37.65 dB / 116 kbps @ 37.98 dB / 761 kbps @ 37.72 dB |
| TestSeq3_pan0.5 | +25.56% | +87.44% | 155 kbps @ 39.27 dB / 123 kbps @ 39.89 dB / 188 kbps @ 39.26 dB |
| TestSeq3_pan1.0 | +123.87% | +174.54% | 76 kbps @ 40.45 dB / 67 kbps @ 41.20 dB / 209 kbps @ 41.61 dB |
| TestSeq3_static | +142.94% | +186.36% | 58 kbps @ 40.54 dB / 53 kbps @ 41.33 dB / 174 kbps @ 41.77 dB |
