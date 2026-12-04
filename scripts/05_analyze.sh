#!/usr/bin/env bash
# RD table, RD curves (PNG) and BD-rate (PCHIP) -> <out_dir>
# Usage: bash 05_analyze.sh <TA_material_dir> [work_dir] [out_dir]
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
TA=${1:?give the TA material folder}
WORK=${2:-$HOME/nevc_final}
OUT=${3:-$HERE/results}
. "$WORK/venv/bin/activate"
python "$HERE/analyze.py" \
    --ref_csv "$TA/Reference RD Data/reference_rd_data.csv" \
    --hm_logs "$WORK/hm/logs" --vtm_logs "$WORK/vtm/logs" \
    --ehvc_json "$WORK/results/ehvc.json" --out_dir "$OUT"
