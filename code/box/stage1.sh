#!/usr/bin/env bash
# Stage 1 on the box: setup and cross-check, agent-free evaluation (S5), and a development dry run (S6) for each model.
# Run from the capsule root (v3/) with:  nohup setsid bash box/stage1.sh > logs/stage1.log 2>&1 &
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
W=${WORK:-/workspace}
export PATH="$W/bin:$PATH" UV_CACHE_DIR="$W/uv-cache" UV_PYTHON_INSTALL_DIR="$W/uv-python" WORK="$W"
MODELS=${MODELS:-"gpt-oss-120b qwen3.6-35b-a3b gemma-4-26b-a4b"}
mkdir -p logs box-out
date -u +%FT%TZ > box-out/stage1-start.txt
bash box/setup.sh > logs/setup.log 2>&1
H=s1/envs/HARNESS/bin/python
# model downloads run in the background, one model at a time, while the CPU work goes on
( "$W/tools/bin/python" box/fetch_models.py $MODELS > logs/fetch_models.log 2>&1; echo $? > logs/fetch_models.exit ) &
FETCH_PID=$!
python3 s2/check_tasks.py --out box-out/task-check-box.json > logs/crosscheck-tasks.log 2>&1
python3 s2/check_tasks.py --dev D28 --out box-out/task-check-box-dev.json >> logs/crosscheck-tasks.log 2>&1
python3 box/crosscheck.py box-out/task-check-box.json > box-out/crosscheck.json
python3 s5/agent_free.py --n 40 --out box-out/agent-free.json > logs/agent-free.log 2>&1
$H harness/manifest.py --dev --repeats 2 --out box-out/manifest-dev.jsonl
for M in $MODELS; do
  until [ -f "$W/models/$M/.verified" ]; do
    if ! kill -0 $FETCH_PID 2>/dev/null && [ ! -f "$W/models/$M/.verified" ]; then echo "download of $M failed"; exit 1; fi
    sleep 20
  done
  bash box/serve.sh "$M" > "logs/serve-$M.log" 2>&1
  date -u +%FT%TZ > "box-out/dev-$M-start.txt"
  $H harness/agent.py --model "$M" --dev --manifest box-out/manifest-dev.jsonl --out "box-out/dev-runs-$M.jsonl" --concurrency 24 > "logs/dev-$M.log" 2>&1 || true
  date -u +%FT%TZ > "box-out/dev-$M-end.txt"
  curl -s http://127.0.0.1:8000/metrics > "box-out/vllm-metrics-$M.txt" || true
  bash box/serve.sh stop
done
wait $FETCH_PID || true
bash box/collect.sh stage1
date -u +%FT%TZ > box-out/STAGE1-DONE
