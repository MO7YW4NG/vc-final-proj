#!/usr/bin/env bash
# Extra experiment: re-encode all three sequences with HM and VTM at QP 22/27/32/37 and keep the
# reconstructed YUV (10-bit) and the full per-frame logs. Needed for the RGB-PSNR / chroma /
# MS-SSIM comparison and the per-frame analysis. Also re-checks the 9 TA reference points.
# Usage: bash 06_anchor_recon.sh [work_dir] [parallel_jobs]     (run 01 first)
set -euo pipefail
WORK=${1:-$HOME/nevc_final}
JOBS=${2:-5}
cd "$WORK"
mkdir -p anchor_rec/logs anchor_rec/bin anchor_rec/rec

run_one() {
  codec=$1; seq=$2; qp=$3
  tag=${seq}_${codec}_LDB_QP${qp}
  [ -f "anchor_rec/logs/$tag.done" ] && return 0
  if [ "$codec" = HM ]; then
    hm/bin/TAppEncoder -c hm/cfg/encoder_lowdelay_main10.cfg -c "hm/cfg/$seq.cfg" -i "seq/$seq.yuv" \
        -q "$qp" -b "anchor_rec/bin/$tag.bin" -o "anchor_rec/rec/$tag.yuv" > "anchor_rec/logs/$tag.log" 2>&1
  else
    vtm/VVCSoftware_VTM/bin/EncoderAppStatic -c vtm/cfg/encoder_lowdelay_vtm.cfg -c "vtm/cfg/$seq.cfg" \
        -i "seq/$seq.yuv" -q "$qp" -b "anchor_rec/bin/$tag.bin" -o "anchor_rec/rec/$tag.yuv" \
        > "anchor_rec/logs/$tag.log" 2>&1
  fi
  touch "anchor_rec/logs/$tag.done"
  echo "done $tag"
}
export -f run_one

# longest jobs first
{
  for qp in 22 27 32 37; do for seq in TestSeq2 TestSeq1 TestSeq3; do echo "VTM $seq $qp"; done; done
  for qp in 22 27 32 37; do for seq in TestSeq2 TestSeq1 TestSeq3; do echo "HM $seq $qp"; done; done
} | xargs -P "$JOBS" -L 1 bash -c 'run_one "$0" "$1" "$2"'
echo ALL_DONE
