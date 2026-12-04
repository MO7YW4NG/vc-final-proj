#!/usr/bin/env bash
# Synthetic motion test on frame 0 of TestSeq1 (Mobcal) and TestSeq3 (FourPeople):
# static / 1 pixel per frame / 0.5 pixel per frame global pan at 512x320, coded with HM, VTM, EHVC.
# Usage: bash 09_synthetic_motion.sh [work_dir] [anchors|ehvc|all]
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)
WORK=${1:-$HOME/nevc_final}
WHAT=${2:-all}
cd "$WORK"
. venv/bin/activate
mkdir -p synth/logs synth/bin
for s in TestSeq1 TestSeq3; do
  [ -f "synth/${s}_pan0.5.yuv" ] || python "$HERE/make_synth.py" "seq/$s.yuv" synth
done
CLIPS="TestSeq1_static TestSeq1_pan1.0 TestSeq1_pan0.5 TestSeq3_static TestSeq3_pan1.0 TestSeq3_pan0.5"

enc_one() {
  codec=$1; clip=$2; qp=$3
  tag=${clip}_${codec}_QP${qp}
  [ -f "synth/logs/$tag.done" ] && return 0
  # the TA sequence cfg supplies bit depth / chroma format / frame rate 50; size and input are overridden
  if [ "$codec" = HM ]; then
    hm/bin/TAppEncoder -c hm/cfg/encoder_lowdelay_main10.cfg -c hm/cfg/TestSeq1.cfg -i "synth/$clip.yuv" \
        -wdt 512 -hgt 320 -q "$qp" -b "synth/bin/$tag.bin" -o "" > "synth/logs/$tag.log" 2>&1
  else
    vtm/VVCSoftware_VTM/bin/EncoderAppStatic -c vtm/cfg/encoder_lowdelay_vtm.cfg -c vtm/cfg/TestSeq1.cfg \
        -i "synth/$clip.yuv" -wdt 512 -hgt 320 -q "$qp" -b "synth/bin/$tag.bin" -o "" > "synth/logs/$tag.log" 2>&1
  fi
  touch "synth/logs/$tag.done"
}
export -f enc_one
if [ "$WHAT" != ehvc ]; then
  for codec in VTM HM; do for clip in $CLIPS; do for qp in 22 27 32 37; do echo "$codec $clip $qp"; done; done; done \
    | xargs -P "${JOBS:-6}" -L 1 bash -c 'enc_one "$0" "$1" "$2"'
fi
if [ "$WHAT" != anchors ]; then
  SPEC=""
  for clip in $CLIPS; do SPEC="$SPEC --seq_spec $clip:512:320:50:120"; done
  # shellcheck disable=SC2086
  python "$HERE/run_ehvc_yuv.py" --nevc_dir NEVC/NEVC-1.0-EHVC --seq_dir synth --out synth/ehvc_synth.json \
      --stream_dir synth/ehvc_bitstreams $SPEC 2>&1 | grep -v 'Warning' | tee synth/ehvc_synth.log
fi
echo ALL_DONE
