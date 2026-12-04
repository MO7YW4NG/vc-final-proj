#!/usr/bin/env bash
# Metrics, BD-rate tables and plots of the extra experiments (06, 07) -> results/extra
# Usage: bash 08_analyze_extra.sh <TA_material_dir> [work_dir]
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
TA=${1:?give the TA material folder}
WORK=${2:-$HOME/nevc_final}
. "$WORK/venv/bin/activate"
python "$HERE/analyze_extra.py" --work "$WORK" \
    --ref_csv "$TA/Reference RD Data/reference_rd_data.csv" \
    --main_json "$HERE/results/ehvc.json" --out_dir "$HERE/results/extra"
