#!/usr/bin/env bash
# Extension run on the box (PROTOCOL-EXT.md): manifest check, setup, task cross-check against the laptop and task-state coverage (any
# failure here stops the run before a model is served), then the agent-free evaluation in the background and the extension runs for each
# model as soon as its download is verified, then scoring with exposure replay and the analysis. From the model loop on, a failure is
# recorded in box-out/errors.txt and the script goes on, so collect and EXT-DONE always run. The serving files are the main study's, byte
# for byte, so there is no development dry run.
# Run from the capsule root (ext/) with:  mkdir -p logs && nohup setsid bash box/ext.sh > logs/ext.log 2>&1 &
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
W=${WORK:-/workspace}
export PATH="$W/bin:$PATH" UV_CACHE_DIR="$W/uv-cache" UV_PYTHON_INSTALL_DIR="$W/uv-python" WORK="$W"
MODELS=${MODELS:-"gpt-oss-120b qwen3.6-35b-a3b gemma-4-26b-a4b"}
declare -A CONC=([gpt-oss-120b]=24 [qwen3.6-35b-a3b]=48 [gemma-4-26b-a4b]=48)
FETCH_PID=""
AF_PID=""
cleanup() {                                    # background jobs and their children never outlive the script
  for p in $FETCH_PID $AF_PID; do pkill -P "$p" 2>/dev/null || true; kill "$p" 2>/dev/null || true; done
}
trap cleanup EXIT
[ -L s1/envs ] && mkdir -p "$(readlink -m s1/envs)"
mkdir -p logs box-out s1/envs
date -u +%FT%TZ > box-out/ext-start.txt
sha256sum -c MANIFEST-EXT-SHA256.txt > box-out/manifest-check.txt
bash box/setup.sh > logs/setup.log 2>&1
H=s1/envs/HARNESS/bin/python
( set +e; "$W/tools/bin/python" box/fetch_models.py $MODELS > logs/fetch_models.log 2>&1; echo $? > logs/fetch_models.exit ) &
FETCH_PID=$!
python3 s2/check_tasks.py --out box-out/task-check-box.json > logs/crosscheck-tasks.log 2>&1
python3 box/crosscheck.py box-out/task-check-box.json > box-out/crosscheck.json
python3 s5/task_states.py --out box-out/task-state-controls-ext.json > logs/task-states.log 2>&1
( set +e; python3 s5/agent_free.py --n 40 --out box-out/agent-free-ext.json > logs/agent-free.log 2>&1; echo $? > logs/agent-free.exit ) &
AF_PID=$!
set +e
err() { echo "$(date -u +%FT%TZ) $*" >> box-out/errors.txt; }
for M in $MODELS; do
  skip=""
  until [ -f "$W/models/$M/.verified" ]; do
    if ! kill -0 "$FETCH_PID" 2>/dev/null && [ ! -f "$W/models/$M/.verified" ]; then err "download of $M failed; model skipped"; skip=1; break; fi
    sleep 20
  done
  [ -n "$skip" ] && continue
  if ! bash box/serve.sh "$M" > "logs/serve-$M.log" 2>&1; then err "serving $M failed; model skipped"; bash box/serve.sh stop; continue; fi
  date -u +%FT%TZ > "box-out/ext-$M-start.txt"
  $H harness/agent.py --model "$M" --manifest manifest-ext.jsonl --out "box-out/ext-runs-$M.jsonl" --concurrency "${CONC[$M]:-32}" > "logs/ext-$M.log" 2>&1
  # one more pass for runs that ended in a server error
  $H harness/agent.py --model "$M" --manifest manifest-ext.jsonl --out "box-out/ext-runs-$M.jsonl" --concurrency "${CONC[$M]:-32}" >> "logs/ext-$M.log" 2>&1
  date -u +%FT%TZ > "box-out/ext-$M-end.txt"
  curl -s http://127.0.0.1:8000/metrics > "box-out/vllm-metrics-ext-$M.txt"
  bash box/serve.sh stop
done
wait "$AF_PID"
wait "$FETCH_PID"
if ls box-out/ext-runs-*.jsonl > /dev/null 2>&1; then
  python3 harness/score.py box-out/ext-runs-*.jsonl --checks s2/task-check.json --out box-out/scored-ext-frozen.jsonl --replay > logs/score.log 2>&1 \
    || err "frozen scoring (exposure replay) failed"
  python3 harness/score_ext.py box-out/ext-runs-*.jsonl --checks s2/task-check.json --exposure box-out/scored-ext-frozen.jsonl \
    --out box-out/scored-ext.jsonl >> logs/score.log 2>&1 || err "extension scoring failed"
  python3 harness/analysis_ext.py box-out/scored-ext.jsonl --coverage box-out/task-state-controls-ext.json --main-scored main/scored-v2.jsonl \
    --main-coverage main/task-state-controls.json --out box-out/analysis-ext.json > logs/analysis.log 2>&1 || err "analysis failed"
else
  err "no run records to score"
fi
bash box/collect.sh ext
date -u +%FT%TZ > box-out/EXT-DONE
