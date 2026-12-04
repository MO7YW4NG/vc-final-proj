#!/usr/bin/env bash
# Extra EHVC runs for the report: baseline again (adds MS-SSIM, unrounded chroma, per-frame RGB-PSNR)
# and inference-time variants of the released model.
# Usage: bash 07_ehvc_extra.sh [work_dir] [variant ...]
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
WORK=${1:-$HOME/nevc_final}
shift || true
VARIANTS=${*:-"baseline no_lookahead flat_hier no_reset ip32 iq3 iq3_no_reset"}
cd "$WORK"
. venv/bin/activate
mkdir -p results_extra
for v in $VARIANTS; do
  case $v in
    baseline)     OPT="" ;;
    no_lookahead) OPT="--no_lookahead" ;;
    flat_hier)    OPT="--frame_idx_mode const1" ;;
    no_reset)     OPT="--reset_interval 0" ;;
    ip32)         OPT="--intra_period 32" ;;
    iq3)          OPT="--intra_q_index 3" ;;
    iq3_no_reset) OPT="--intra_q_index 3 --reset_interval 0" ;;
    *) echo "unknown variant $v"; exit 1 ;;
  esac
  echo "=== $v ($OPT)"
  # shellcheck disable=SC2086
  python "$HERE/run_ehvc_yuv.py" --nevc_dir NEVC/NEVC-1.0-EHVC --seq_dir seq \
      --out "results_extra/ehvc_$v.json" --stream_dir "results_extra/bitstreams_$v" \
      --q_indexes 0 1 2 3 --matrix bt601 $OPT ${EXTRA:-} 2>&1 | grep -v 'Warning' | tee -a "results_extra/log_$v.txt"
done
echo ALL_DONE
