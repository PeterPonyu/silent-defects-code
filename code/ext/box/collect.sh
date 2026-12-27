#!/usr/bin/env bash
# Machine records and a sha256 manifest of everything that goes back to the laptop (results, receipts and logs only).
set -uo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
W=${WORK:-/workspace}
STAGE=${1:-stage}
nvidia-smi > box-out/nvidia-smi.txt 2>&1
nvidia-smi -q > box-out/driver.log 2>&1
lscpu > box-out/lscpu.txt 2>&1
free -g > box-out/memory.txt 2>&1; df -h > box-out/disk.txt 2>&1
(python3 -c "import vllm, torch; print('vllm', vllm.__version__, 'torch', torch.__version__, 'cuda', torch.version.cuda)" 2>/dev/null || "$W/vllm-venv/bin/python" -c "import vllm, torch; print('vllm', vllm.__version__, 'torch', torch.__version__)") > box-out/vllm-version.txt 2>&1
(pip freeze 2>/dev/null || true) > box-out/pip-freeze-system.txt
cat "$W"/models/*/.verified > box-out/model-revisions.txt 2>/dev/null
cp logs/*.log box-out/ 2>/dev/null
tar -czf "box-out/logs-$STAGE.tgz" logs 2>/dev/null
(cd box-out && find . -type f ! -name "OUT-SHA256-$STAGE.txt" -print0 | sort -z | xargs -0 sha256sum > "OUT-SHA256-$STAGE.txt")
echo "collected $(wc -l < box-out/OUT-SHA256-$STAGE.txt) files"
