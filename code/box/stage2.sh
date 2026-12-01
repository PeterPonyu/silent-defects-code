#!/usr/bin/env bash
# Stage 2 on the box (only after the freeze, the independent review and the user's approval): the main runs for each model, then
# scoring with exposure replay. Run from the capsule root with:  nohup setsid bash box/stage2.sh > logs/stage2.log 2>&1 &
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
W=${WORK:-/workspace}
export PATH="$W/bin:$PATH" UV_CACHE_DIR="$W/uv-cache" UV_PYTHON_INSTALL_DIR="$W/uv-python" WORK="$W"
MODELS=${MODELS:-"gpt-oss-120b qwen3.6-35b-a3b gemma-4-26b-a4b"}
declare -A CONC=([gpt-oss-120b]=24 [qwen3.6-35b-a3b]=48 [gemma-4-26b-a4b]=48 [gpt-oss-20b]=48)
mkdir -p logs box-out
H=s1/envs/HARNESS/bin/python
bash box/setup.sh > logs/setup2.log 2>&1
"$W/tools/bin/python" box/fetch_models.py $MODELS > logs/fetch_models2.log 2>&1
sha256sum -c MANIFEST-SHA256.txt > box-out/manifest-check.txt
for M in $MODELS; do
  bash box/serve.sh "$M" > "logs/serve2-$M.log" 2>&1
  date -u +%FT%TZ > "box-out/main-$M-start.txt"
  $H harness/agent.py --model "$M" --manifest manifest-main.jsonl --out "box-out/main-runs-$M.jsonl" --concurrency "${CONC[$M]:-32}" > "logs/main-$M.log" 2>&1 || true
  # one more pass for runs that ended in a server error
  $H harness/agent.py --model "$M" --manifest manifest-main.jsonl --out "box-out/main-runs-$M.jsonl" --concurrency "${CONC[$M]:-32}" >> "logs/main-$M.log" 2>&1 || true
  date -u +%FT%TZ > "box-out/main-$M-end.txt"
  curl -s http://127.0.0.1:8000/metrics > "box-out/vllm-metrics-main-$M.txt" || true
  bash box/serve.sh stop
done
python3 harness/score.py box-out/main-runs-*.jsonl --out box-out/scored-main.jsonl --replay > logs/score.log 2>&1
python3 harness/analysis.py box-out/scored-main.jsonl --out box-out/analysis-main.json > logs/analysis.log 2>&1
bash box/collect.sh stage2
date -u +%FT%TZ > box-out/STAGE2-DONE
