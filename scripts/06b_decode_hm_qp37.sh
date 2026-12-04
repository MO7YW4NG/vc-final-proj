#!/usr/bin/env bash
# Shortcut for 06: the HM QP 37 bitstreams already exist from script 01, so their reconstruction
# can be obtained by decoding instead of encoding again. Also checks, on one stream that 06 did
# encode, that the decoder output is bit-identical to the encoder reconstruction.
# Usage: bash 06b_decode_hm_qp37.sh [work_dir]
set -euo pipefail
WORK=${1:-$HOME/nevc_final}
cd "$WORK"
for seq in TestSeq1 TestSeq2 TestSeq3; do
  tag=${seq}_HM_LDB_QP37
  [ -f "anchor_rec/logs/$tag.done" ] && continue
  hm/bin/TAppDecoder -b "hm/out/$tag.bin" -o "anchor_rec/rec/$tag.yuv" -d 0 > "anchor_rec/logs/$tag.declog" 2>&1
  cp "hm/logs/$tag.log" "anchor_rec/logs/$tag.log"
  cp "hm/out/$tag.bin" "anchor_rec/bin/$tag.bin"
  touch "anchor_rec/logs/$tag.done"
  echo "decoded $tag"
done
chk=TestSeq3_HM_LDB_QP32
if [ -f "anchor_rec/logs/$chk.done" ]; then
  hm/bin/TAppDecoder -b "anchor_rec/bin/$chk.bin" -o /tmp/chk.yuv -d 0 > /dev/null 2>&1
  cmp /tmp/chk.yuv "anchor_rec/rec/$chk.yuv" && echo "decoder output == encoder reconstruction ($chk)"
  rm -f /tmp/chk.yuv
fi
ls -la anchor_rec/rec | awk '{print $5, $9}'
