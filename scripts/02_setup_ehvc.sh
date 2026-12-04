#!/usr/bin/env bash
# Set up NEVC-1.0 (EHVC): clone, python env, build the rANS C++ extension, download checkpoints.
# Usage: bash 02_setup_ehvc.sh [work_dir]
# Needs: git, cmake, g++, make, uv (https://docs.astral.sh/uv/) and an NVIDIA GPU with CUDA 12.1 capable driver.
set -euo pipefail
WORK=${1:-$HOME/nevc_final}
NEVC_COMMIT=52a4c95e37b93729608079a9565cb0587f496dec
mkdir -p "$WORK" && cd "$WORK"

[ -d NEVC/.git ] || git clone -q https://github.com/bytedance/NEVC.git
git -C NEVC checkout -q $NEVC_COMMIT

export UV_HTTP_TIMEOUT=300
[ -d venv ] || uv venv -q --python 3.11 venv
. venv/bin/activate
uv pip install -q torch==2.3.1 torchvision==0.18.1 --index-url https://download.pytorch.org/whl/cu121
uv pip install -q 'numpy<2' scipy matplotlib pytorch-msssim==0.2.0 tqdm bd-metric ptflops \
    bjontegaard huggingface_hub pillow

cd NEVC/NEVC-1.0-EHVC
# same as the repo's build_entropy.sh, but pointing at this venv's interpreter
PY=$(python -c 'import sys; print(sys.executable)')
rm -rf src/build && mkdir -p src/build
( cd src/build && cmake ../cpp -DCMAKE_BUILD_TYPE=Release -DPYTHON_EXECUTABLE="$PY" && make -j 8 ) > build_entropy.log 2>&1 \
  || { tail -30 build_entropy.log; exit 1; }
ls src/models/*.so

python - <<'EOF'
from huggingface_hub import hf_hub_download
for f in ['models/nevc1.0_inter.pth.tar', 'models/nevc1.0_intra.pth.tar']:
    print(hf_hub_download('ByteDance/NEVC1.0', f, revision='44d8db51b826d2f7aad05506b388ef3fde4bb90c',
                          local_dir='checkpoints'))
EOF
python -c "import torch; print('torch', torch.__version__, 'cuda', torch.cuda.is_available())"
