#!/usr/bin/env bash
# Encode + decode TestSeq1~3 (120 frames each) with NEVC-1.0 (EHVC) at its 4 rate points.
# Usage: bash 03_run_ehvc.sh [work_dir]     (run 01 and 02 first)
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
WORK=${1:-$HOME/nevc_final}
cd "$WORK"
. venv/bin/activate
python "$HERE/run_ehvc_yuv.py" \
    --nevc_dir NEVC/NEVC-1.0-EHVC \
    --seq_dir seq \
    --out results/ehvc.json \
    --q_indexes 0 1 2 3 \
    --intra_period -1 \
    --reset_interval 32 \
    --matrix bt601 2>&1 | grep -v 'Warning' | tee results_ehvc.log
