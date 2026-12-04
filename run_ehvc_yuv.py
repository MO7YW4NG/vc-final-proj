#!/usr/bin/env python3
"""Evaluate NEVC-1.0 (EHVC) on raw 8-bit YUV 4:2:0 sequences.

This is a thin driver around the *unmodified* NEVC-1.0-EHVC code (models, entropy coder,
bitstream I/O).  The coding loop is the same as `run_test()` of the official test.py
(same DPB handling, reset interval, hierarchical frame index and one-frame lookahead).
The only differences are in I/O and measurement, so that the numbers are directly
comparable with the HM / VTM logs:

  input    raw yuv420p  -> chroma upsampled 2x (bilinear) -> full-range BT.601 RGB (float, no
           8-bit rounding) -> codec.  The released EHVC weights are RGB models.
  output   decoded RGB -> BT.601 YCbCr -> Y plane rounded to 8 bit (what a decoder writing an
           8-bit YUV file would deliver); chroma averaged 2x2 back to 4:2:0.
  Y-PSNR   per-frame PSNR of that 8-bit Y against the original 8-bit Y, averaged over frames
           (same definition as the HM/VTM summary line).
  bitrate  bytes of the really written per-frame bitstreams * 8 * fps / frames / 1000  [kbps]

Run from anywhere:
  python run_ehvc_yuv.py --nevc_dir <NEVC>/NEVC-1.0-EHVC --seq_dir <dir with TestSeq*.yuv> --out results/ehvc.json
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import scipy.ndimage
import torch
import torch.nn.functional as F
from pytorch_msssim import ms_ssim

SEQS = {  # name: (width, height, fps, frames)
    "TestSeq1": (1280, 720, 50, 120),
    "TestSeq2": (1280, 720, 50, 120),
    "TestSeq3": (1280, 720, 60, 120),
}
MATRICES = {"bt601": (0.299, 0.587, 0.114), "bt709": (0.2126, 0.7152, 0.0722)}


def read_yuv420(f, w, h):
    y = np.frombuffer(f.read(w * h), dtype=np.uint8).reshape(h, w)
    uv = np.frombuffer(f.read(w * h // 2), dtype=np.uint8).reshape(2, h // 2, w // 2)
    return y, uv


def yuv420_to_rgb(y, uv, matrix):
    """uint8 Y (h,w), UV (2,h/2,w/2) -> float32 RGB (3,h,w) in [0,1]."""
    kr, kg, kb = MATRICES[matrix]
    yf = y.astype(np.float32) / 255.0
    uvf = scipy.ndimage.zoom(uv.astype(np.float32) / 255.0, (1, 2, 2), order=1)
    cb, cr = uvf[0], uvf[1]
    r = yf + (2 - 2 * kr) * (cr - 0.5)
    b = yf + (2 - 2 * kb) * (cb - 0.5)
    g = (yf - kr * r - kb * b) / kg
    return np.clip(np.stack([r, g, b]), 0.0, 1.0)


def rgb_to_yuv420_u8(rgb, matrix):
    """float RGB tensor (1,3,h,w) -> uint8 Y (h,w), UV (2,h/2,w/2)."""
    kr, kg, kb = MATRICES[matrix]
    r, g, b = rgb[:, 0:1].double(), rgb[:, 1:2].double(), rgb[:, 2:3].double()
    y = kr * r + kg * g + kb * b
    cb = 0.5 * (b - y) / (1 - kb) + 0.5
    cr = 0.5 * (r - y) / (1 - kr) + 0.5
    uv = F.avg_pool2d(torch.cat([cb, cr], dim=1), 2)

    def to_u8(t):
        return torch.round(t.clamp(0, 1) * 255).to(torch.uint8).cpu().numpy()
    return to_u8(y)[0, 0], to_u8(uv)[0]


def psnr_u8(a, b):
    mse = np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2)
    return 99.99 if mse == 0 else 10 * np.log10(255.0 ** 2 / mse)


def to_tensor(rgb, device, pad):
    x = torch.from_numpy(rgb).unsqueeze(0).to(device)
    return F.pad(x, pad, mode="replicate")


def code_sequence(i_net, p_net, yuv_path, w, h, fps, frames, q_index, bin_dir, args, device,
                  get_padding_size):
    os.makedirs(bin_dir, exist_ok=True)
    pl, pr, pt, pb = get_padding_size(h, w, 16)
    pad = (pl, pr, pt, pb)
    intra_period = args.intra_period if args.intra_period > 0 else frames
    rec_f = open(args.save_recon_fmt.format(seq=os.path.basename(yuv_path)[:-4], q=q_index), "wb") \
        if args.save_recon_fmt else None

    bits, types, psnr_y, psnr_u, psnr_v, psnr_rgb = [], [], [], [], [], []
    psnr_y_f, psnr_u_f, psnr_v_f, msssim_y = [], [], [], []
    if device != "cpu":
        torch.cuda.reset_peak_memory_stats()
    t_enc = t_dec = 0.0
    t0 = time.time()
    with open(yuv_path, "rb") as f, torch.no_grad():
        nxt = read_yuv420(f, w, h)
        for idx in range(frames):
            y, uv = nxt
            rgb = yuv420_to_rgb(y, uv, args.matrix)
            x = to_tensor(rgb, device, pad)
            x_next = None
            if idx != frames - 1:
                nxt = read_yuv420(f, w, h)
                x_next = to_tensor(yuv420_to_rgb(nxt[0], nxt[1], args.matrix), device, pad)
            bin_path = os.path.join(bin_dir, f"{idx}.bin")

            if idx % intra_period == 0:
                iq = q_index if args.intra_q_index < 0 else args.intra_q_index
                res = i_net.encode_decode(x, True, iq, bin_path, pic_height=h, pic_width=w)
                dpb = {"ref_frame": res["x_hat"], "ref_feature": None, "ref_mv_feature": None,
                       "ref_y": None, "ref_mv_y": None, "key_feature": None, "key_mvs": []}
                types.append("I")
            else:
                if args.reset_interval > 0 and idx % args.reset_interval == 1:
                    dpb["ref_feature"] = None
                    dpb["key_feature"] = None
                    dpb["key_mvs"] = []
                # ablations (defaults reproduce the official loop):
                #   --no_lookahead      : the encoder does not see the next frame
                #   --frame_idx_mode const1 : every P frame is coded as hierarchy position 1
                #       (one quality layer, key reference = previous frame); the model was not
                #       trained this way
                fi = idx % 4 if args.frame_idx_mode == "hier" else 1
                res = p_net.encode_decode(x, dpb, True, q_index,
                                          None if args.no_lookahead else x_next, bin_path,
                                          pic_height=h, pic_width=w, frame_idx=fi)
                dpb = res["dpb"]
                t_enc += res["encoding_time"]
                t_dec += res["decoding_time"]
                types.append("P")
            assert res["bit"] == os.path.getsize(bin_path) * 8
            bits.append(res["bit"])

            x_hat = F.pad(dpb["ref_frame"].clamp(0, 1), (-pl, -pr, -pt, -pb))
            y_rec, uv_rec = rgb_to_yuv420_u8(x_hat, args.matrix)
            psnr_y.append(psnr_u8(y, y_rec))
            # same Y before the 8-bit rounding (HM/VTM report PSNR of their 10-bit internal
            # reconstruction, i.e. also without 8-bit output rounding)
            kr, kg, kb = MATRICES[args.matrix]
            xd = x_hat.double()
            y_f = (kr * xd[0, 0] + kg * xd[0, 1] + kb * xd[0, 2]).clamp(0, 1) * 255
            mse_f = torch.mean((y_f - torch.from_numpy(y.astype(np.float64)).to(device)) ** 2).item()
            psnr_y_f.append(10 * np.log10(255.0 ** 2 / mse_f))
            # unrounded 4:2:0 chroma (2x2 average) and MS-SSIM of the unrounded Y
            cb_f = 0.5 * (xd[:, 2:3] - y_f[None, None] / 255) / (1 - kb) + 0.5
            cr_f = 0.5 * (xd[:, 0:1] - y_f[None, None] / 255) / (1 - kr) + 0.5
            uv_f = F.avg_pool2d(torch.cat([cb_f, cr_f], dim=1), 2).clamp(0, 1)[0] * 255
            uv_o = torch.from_numpy(uv.astype(np.float64)).to(device)
            psnr_u_f.append(10 * np.log10(255.0 ** 2 / torch.mean((uv_f[0] - uv_o[0]) ** 2).item()))
            psnr_v_f.append(10 * np.log10(255.0 ** 2 / torch.mean((uv_f[1] - uv_o[1]) ** 2).item()))
            y_o = torch.from_numpy(y.astype(np.float32)).to(device)[None, None]
            msssim_y.append(ms_ssim(y_f[None, None].float(), y_o, data_range=255.0).item())
            psnr_u.append(psnr_u8(uv[0], uv_rec[0]))
            psnr_v.append(psnr_u8(uv[1], uv_rec[1]))
            mse_rgb = torch.mean((x_hat - torch.from_numpy(rgb).unsqueeze(0).to(device)) ** 2).item()
            psnr_rgb.append(10 * np.log10(1.0 / mse_rgb))
            if rec_f:
                rec_f.write(y_rec.tobytes())
                rec_f.write(uv_rec.tobytes())
    if rec_f:
        rec_f.close()

    total_bits = int(sum(bits))
    n_p = max(1, types.count("P"))
    return {
        "q_index": q_index, "frames": frames, "fps": fps,
        "total_bytes": total_bits // 8,
        "bitrate_kbps": total_bits * fps / frames / 1000.0,
        "bpp": total_bits / frames / (w * h),
        "y_psnr_db": float(np.mean(psnr_y)),
        "y_psnr_unrounded_db": float(np.mean(psnr_y_f)),
        "u_psnr_db": float(np.mean(psnr_u)),
        "v_psnr_db": float(np.mean(psnr_v)),
        "rgb_psnr_db": float(np.mean(psnr_rgb)),
        "u_psnr_unrounded_db": float(np.mean(psnr_u_f)),
        "v_psnr_unrounded_db": float(np.mean(psnr_v_f)),
        "msssim_y": float(np.mean(msssim_y)),
        "peak_gpu_mem_mb": torch.cuda.max_memory_allocated() / 2 ** 20 if device != "cpu" else None,
        "no_lookahead": args.no_lookahead, "intra_q_index": args.intra_q_index, "frame_idx_mode": args.frame_idx_mode,
        "intra_period": args.intra_period, "reset_interval": args.reset_interval,
        "i_frame_bits": int(sum(b for b, t in zip(bits, types) if t == "I")),
        "avg_p_enc_ms": 1000 * t_enc / n_p, "avg_p_dec_ms": 1000 * t_dec / n_p,
        "wall_time_s": time.time() - t0,
        "frame_bits": bits, "frame_y_psnr": [round(p, 4) for p in psnr_y], "frame_type": types,
        "frame_y_psnr_unrounded": [round(p, 4) for p in psnr_y_f],
        "frame_rgb_psnr": [round(p, 4) for p in psnr_rgb],
        "frame_msssim_y": [round(p, 6) for p in msssim_y],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nevc_dir", required=True, help="path to NEVC/NEVC-1.0-EHVC")
    ap.add_argument("--seq_dir", required=True)
    ap.add_argument("--out", required=True, help="output json")
    ap.add_argument("--stream_dir", default=None, help="where bitstreams go (default: next to --out)")
    ap.add_argument("--seqs", nargs="+", default=list(SEQS))
    ap.add_argument("--q_indexes", type=int, nargs="+", default=[0, 1, 2, 3],
                    help="rate points stored in the checkpoints (0 = lowest rate ... 3 = highest)")
    ap.add_argument("--frames", type=int, default=-1)
    ap.add_argument("--intra_period", type=int, default=-1, help="-1: only the first frame is intra")
    ap.add_argument("--reset_interval", type=int, default=32, help="official test.py default")
    ap.add_argument("--matrix", choices=list(MATRICES), default="bt601")
    ap.add_argument("--save_recon_fmt", default=None,
                    help="e.g. rec/{seq}_q{q}.yuv to store decoded 8-bit yuv420p")
    ap.add_argument("--i_ckpt", default="checkpoints/models/nevc1.0_intra.pth.tar")
    ap.add_argument("--p_ckpt", default="checkpoints/models/nevc1.0_inter.pth.tar")
    ap.add_argument("--cpu", action="store_true")
    ap.add_argument("--intra_q_index", type=int, default=-1,
                    help="variant: rate point of the intra frame (-1 = same as the P frames, the official behaviour)")
    ap.add_argument("--no_lookahead", action="store_true", help="ablation: no next-frame input")
    ap.add_argument("--frame_idx_mode", choices=["hier", "const1"], default="hier",
                    help="ablation: const1 = no hierarchical quality/reference structure")
    ap.add_argument("--seq_spec", action="append", default=[], metavar="NAME:W:H:FPS:FRAMES",
                    help="add another raw yuv420p sequence <seq_dir>/NAME.yuv")
    args = ap.parse_args()
    for spec in args.seq_spec:
        nm, *dims = spec.split(":")
        SEQS[nm] = tuple(int(v) for v in dims)
    if args.seq_spec and args.seqs == ["TestSeq1", "TestSeq2", "TestSeq3"]:
        args.seqs = [spec.split(":")[0] for spec in args.seq_spec]

    nevc = os.path.abspath(args.nevc_dir)
    sys.path.insert(0, nevc)
    os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
    from src.models.video_model import DMC
    from src.models.image_model import IntraNoAR
    from src.utils.stream_helper import get_padding_size, get_state_dict

    # same determinism settings as the official test.py
    torch.backends.cudnn.enabled = True
    torch.backends.cudnn.benchmark = False
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(0)
    torch.set_num_threads(1)
    np.random.seed(0)
    device = "cpu" if args.cpu else "cuda:0"

    def ckpt(p):
        return p if os.path.isabs(p) else os.path.join(nevc, p)
    i_net = IntraNoAR(ec_thread=False, stream_part=1, inplace=True)
    i_net.load_state_dict(get_state_dict(ckpt(args.i_ckpt)))
    i_net = i_net.to(device).eval()
    p_net = DMC(ec_thread=False, stream_part=1, inplace=True)
    p_net.load_state_dict(get_state_dict(ckpt(args.p_ckpt)))
    p_net = p_net.to(device).eval()
    p_net.update(force=True)
    print(f"parameters: intra {sum(p.numel() for p in i_net.parameters())/1e6:.2f} M, "
          f"inter {sum(p.numel() for p in p_net.parameters())/1e6:.2f} M", flush=True)
    i_net.update(force=True)

    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)
    stream_dir = args.stream_dir or os.path.join(out_dir, "ehvc_bitstreams")
    if args.save_recon_fmt:
        os.makedirs(os.path.dirname(os.path.abspath(args.save_recon_fmt)), exist_ok=True)

    results = {}
    if os.path.exists(args.out):
        with open(args.out) as fp:
            results = json.load(fp)
    for seq in args.seqs:
        w, h, fps, n = SEQS[seq]
        if args.frames > 0:
            n = args.frames
        results.setdefault(seq, {})
        for q in args.q_indexes:
            r = code_sequence(i_net, p_net, os.path.join(args.seq_dir, seq + ".yuv"), w, h, fps, n, q,
                              os.path.join(stream_dir, seq, f"q{q}"), args, device, get_padding_size)
            r["matrix"] = args.matrix
            results[seq][f"q{q}"] = r
            print(f"{seq} q{q}: {r['bitrate_kbps']:10.2f} kbps  Y-PSNR {r['y_psnr_db']:.4f} dB (unrounded {r['y_psnr_unrounded_db']:.4f})  "
                  f"(U {r['u_psnr_db']:.2f} V {r['v_psnr_db']:.2f} RGB {r['rgb_psnr_db']:.2f})  "
                  f"enc {r['avg_p_enc_ms']:.0f} ms dec {r['avg_p_dec_ms']:.0f} ms  "
                  f"{r['wall_time_s']:.0f}s", flush=True)
            with open(args.out, "w") as fp:
                json.dump(results, fp, indent=1)


if __name__ == "__main__":
    main()
