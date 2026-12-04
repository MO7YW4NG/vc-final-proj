#!/usr/bin/env bash
# Copy the raw logs / driver outputs of all experiments from the work directory into results/raw/
# and regenerate results/data/*.csv and results/DATA.md. Run after 06, 07, 08 and 09.
# Usage: bash 10_collect_raw.sh [work_dir]
set -euo pipefail
WORK=${1:-$HOME/nevc_final}
HERE=$(cd "$(dirname "$0")/.." && pwd)
D=$HERE/results/raw
mkdir -p "$D/ehvc_variants" "$D/anchor_logs" "$D/synthetic/anchor_logs"
cp "$WORK"/results_extra/ehvc_*.json "$WORK"/results_extra/log_*.txt "$D/ehvc_variants/"
cp "$WORK"/anchor_rec/logs/*.log "$D/anchor_logs/"
cp "$WORK"/synth/logs/*.log "$D/synthetic/anchor_logs/"
cp "$WORK"/synth/ehvc_synth.json "$WORK"/synth/ehvc_synth.log "$D/synthetic/"
python3 "$HERE/export_data.py" "$HERE/results"
