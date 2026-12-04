#!/usr/bin/env bash
# Build HM-18.0 and VTM-24.0 and encode the QP=37 LDB anchor points.
# Usage: bash 01_setup_anchors.sh <TA_material_dir> [work_dir]
#   <TA_material_dir> contains "Test Sequences", "HEVC Reference Encoders", "VVC Reference Encoders"
# Needs: git, cmake, g++, make  (Ubuntu: sudo apt install build-essential cmake git)
set -euo pipefail
TA=${1:?give the TA material folder}
WORK=${2:-$HOME/nevc_final}
QPS=${QPS:-37}
JOBS=${JOBS:-$(nproc)}
mkdir -p "$WORK" && cd "$WORK"

# ---- sequences
mkdir -p seq
for s in TestSeq1 TestSeq2 TestSeq3; do [ -f seq/$s.yuv ] || cp "$TA/Test Sequences/$s.yuv" seq/; done
cp "$TA/Test Sequences/SHA256SUMS" seq/
(cd seq && sha256sum -c SHA256SUMS)

# ---- TA encoder folders (configs are used unmodified)
[ -d hm ]  || cp -r "$TA/HEVC Reference Encoders" hm
[ -d vtm ] || cp -r "$TA/VVC Reference Encoders" vtm
sed -i 's/\r$//' hm/*.sh vtm/*.sh hm/cfg/*.cfg vtm/cfg/*.cfg

# ---- HM-18.0: build + encode (sequential, in background)
(
  cd hm
  [ -x bin/TAppEncoder ] || bash build_hm.sh
  SEQ_DIR=../seq QPS="$QPS" bash hm_commands.sh
) > hm_run.log 2>&1 &
HM_PID=$!

# ---- VTM-24.0: build
(
  cd vtm
  [ -d VVCSoftware_VTM/.git ] || git clone -q --branch VTM-24.0 --depth 1 \
      https://vcgit.hhi.fraunhofer.de/jvet/VVCSoftware_VTM.git
  if [ ! -x VVCSoftware_VTM/bin/EncoderAppStatic ]; then
    mkdir -p VVCSoftware_VTM/build && cd VVCSoftware_VTM/build
    # -Wno-error: newer GCC emits false-positive warnings; codec source is untouched
    cmake .. -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_FLAGS=-Wno-error
    make -j "$JOBS" EncoderApp
  fi
) > vtm_build.log 2>&1

# ---- VTM-24.0: encode the three sequences in parallel (each encoder is single-threaded)
mkdir -p vtm/out vtm/logs
cd vtm
for seq in TestSeq1 TestSeq2 TestSeq3; do
  for qp in $QPS; do
    tag=${seq}_VTM_LDB_QP${qp}
    VVCSoftware_VTM/bin/EncoderAppStatic -c cfg/encoder_lowdelay_vtm.cfg -c cfg/$seq.cfg \
        -i ../seq/$seq.yuv -q "$qp" -b out/$tag.bin -o "" > logs/$tag.log 2>&1 &
  done
done
wait
wait $HM_PID || true
cd ..
echo "== HM =="; grep -hE '^\s*[0-9]+\s+a\s' hm/logs/*QP37.log || true
echo "== VTM =="; grep -hE '^\s*[0-9]+\s+a\s' vtm/logs/*QP37.log || true
