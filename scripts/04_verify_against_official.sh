#!/usr/bin/env bash
# Sanity check: the YUV driver (run_ehvc_yuv.py) must give the same bits / RGB-PSNR as the
# official NEVC test.py on the same frames (official path: RGB PNG input).
# Usage: bash 04_verify_against_official.sh [work_dir] [frames]
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
WORK=${1:-$HOME/nevc_final}
N=${2:-17}
cd "$WORK"
. venv/bin/activate
mkdir -p verify/png

# 1) first N frames of each sequence -> PNG with the same colour conversion the driver uses
DRV="$HERE/run_ehvc_yuv.py" python - "$N" <<'EOF'
import sys, os, importlib.util
import numpy as np
from PIL import Image
n = int(sys.argv[1])
spec = importlib.util.spec_from_file_location("drv", os.environ["DRV"])
drv = importlib.util.module_from_spec(spec); spec.loader.exec_module(drv)
for seq, (w, h, fps, _) in drv.SEQS.items():
    os.makedirs(f"verify/png/TA/{seq}", exist_ok=True)
    with open(f"seq/{seq}.yuv", "rb") as f:
        for i in range(n):
            y, uv = drv.read_yuv420(f, w, h)
            rgb = drv.yuv420_to_rgb(y, uv, "bt601")
            Image.fromarray(np.round(rgb.transpose(1, 2, 0) * 255).astype(np.uint8)).save(
                f"verify/png/TA/{seq}/im{i+1:05d}.png")
cfg = {"root_path": os.path.abspath("verify/png"), "test_classes": {"TA": {
    "test": 1, "base_path": "TA", "src_type": "png",
    "sequences": {s: {"width": 1280, "height": 720, "frames": n, "gop": n} for s in drv.SEQS}}}}
import json; json.dump(cfg, open("verify/cfg.json", "w"), indent=1)
EOF

# 2) official test.py (unmodified), same arguments as the repo's test_video_Fall_G-1.sh
( cd NEVC/NEVC-1.0-EHVC && python test.py \
    --i_frame_model_path checkpoints/models/nevc1.0_intra.pth.tar \
    --p_frame_model_path checkpoints/models/nevc1.0_inter.pth.tar \
    --rate_num 4 --test_config "$WORK/verify/cfg.json" --yuv420 0 --cuda 1 \
    --output_frame_RD 1 --worker 1 --write_stream 1 \
    --output_path "$WORK/verify/official.json" --stream_path "$WORK/verify/official_bin/" ) 2>&1 | grep -v Warning | tail -3

# 3) our driver on the same frames
python "$HERE/run_ehvc_yuv.py" --nevc_dir NEVC/NEVC-1.0-EHVC --seq_dir seq --frames "$N" \
    --out verify/driver.json 2>&1 | grep -v Warning

python - <<'EOF'
import json
o = json.load(open("verify/official.json"))["TA"]; d = json.load(open("verify/driver.json"))
print(f"{'seq':9} {'q':2} {'official bpp':>13} {'driver bpp':>11} {'diff':>7}   {'official RGB-PSNR':>17} {'driver RGB-PSNR':>15}")
for s in d:
    for q in range(4):
        a, b = o[s][f"{q:03d}"], d[s][f"q{q}"]
        print(f"{s:9} {q:2} {a['ave_all_frame_bpp']:13.6f} {b['bpp']:11.6f} "
              f"{100*(b['bpp']/a['ave_all_frame_bpp']-1):+6.2f}%   {a['ave_all_frame_psnr_rgb']:17.4f} {b['rgb_psnr_db']:15.4f}")
EOF
