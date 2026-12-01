#!/usr/bin/env bash
# Amendment 2 on the box (PROTOCOL-AMEND2.md). Runs from /workspace/amend2 beside the main capsule (/workspace/v3) and the extension
# capsule (/workspace/ext). While the extension run finishes: manifest checks, downloads of the two added models, the main study's
# environments and a box cross-check of the main study's reference solutions. Then, as soon as the extension run has written EXT-DONE:
#   1. reasoning-depth variants (arms A and D, main and extension families): gpt-oss-120b at low and high effort, Qwen3.6 and Gemma 4 with
#      thinking off (the models already on the box, served with the frozen serve.sh);
#   2. added models (full design, main and extension families): Ministral 3 14B and Phi-4-mini, each after a tool-calling gate on the
#      development family (the main study's gate: at least 90 % valid decisions and under 10 % errors);
#   3. scoring with exposure replay in each capsule, the analysis, a sha256 manifest of the outputs, AMEND2-DONE.
# From step 1 on, a failure is recorded in box-out/errors.txt and the script goes on. Start with:
#   mkdir -p logs && nohup setsid bash box/amend2.sh > logs/amend2.log 2>&1 &
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
W=${WORK:-/workspace}
export PATH="$W/bin:$PATH" UV_CACHE_DIR="$W/uv-cache" UV_PYTHON_INSTALL_DIR="$W/uv-python" WORK="$W"
MAIN=$W/v3
EXT=$W/ext
OUT=$ROOT/box-out
NEW=${NEW:-"ministral-3-14b phi-4-mini"}
MODELS=$ROOT/harness/models-amend2.json
FETCH_PID=""
SETUP_PID=""
cleanup() {
  for p in $FETCH_PID $SETUP_PID; do pkill -P "$p" 2>/dev/null || true; kill "$p" 2>/dev/null || true; done
}
trap cleanup EXIT
mkdir -p logs "$OUT"
date -u +%FT%TZ > "$OUT/amend2-start.txt"
sha256sum -c AMEND2-SHA256.txt > "$OUT/manifest-check-amend2.txt"
(cd "$MAIN" && sha256sum -c MANIFEST-SHA256.txt && sha256sum -c AMENDMENT-1-SHA256.txt) > "$OUT/manifest-check-main.txt"
( set +e; "$W/tools/bin/python" box/fetch_models.py $NEW > logs/fetch_models.log 2>&1; echo $? > logs/fetch_models.exit ) &
FETCH_PID=$!
( set +e; cd "$MAIN" && mkdir -p s1/envs logs box-out && bash box/setup.sh > "$ROOT/logs/setup-main.log" 2>&1; echo $? > "$ROOT/logs/setup-main.exit" ) &
SETUP_PID=$!
wait "$SETUP_PID" || true
SETUP_PID=""
[ "$(cat logs/setup-main.exit 2>/dev/null)" = 0 ] || { echo "setup of the main study's environments failed"; exit 1; }
(cd "$MAIN" && python3 s2/check_tasks.py --out "$OUT/task-check-main-box.json" > "$ROOT/logs/crosscheck-main.log" 2>&1)
python3 "$MAIN/box/crosscheck.py" "$OUT/task-check-main-box.json" "$MAIN/s2/task-check.json" > "$OUT/crosscheck-main.json"
(cd "$MAIN" && s1/envs/HARNESS/bin/python harness/manifest.py --dev --repeats 2 --out "$OUT/manifest-dev.jsonl") > /dev/null
date -u +%FT%TZ > "$OUT/waiting-for-ext.txt"
until [ -f "$EXT/box-out/EXT-DONE" ]; do sleep 20; done
date -u +%FT%TZ > "$OUT/ext-done-seen.txt"

set +e
err() { echo "$(date -u +%FT%TZ) $*" >> "$OUT/errors.txt"; }
run_pair() {          # model key, main manifest, extension manifest, concurrency; two passes (the second redoes runs that ended in an error)
  local M=$1 MM=$2 ME=$3 C=$4
  for pass in 1 2; do
    (cd "$MAIN" && s1/envs/HARNESS/bin/python harness/agent.py --model "$M" --models "$MODELS" --manifest "$MM" \
      --out "$OUT/main-runs-$M.jsonl" --concurrency "$C") >> "logs/main-$M.log" 2>&1
    (cd "$EXT" && s1/envs/HARNESS/bin/python harness/agent.py --model "$M" --models "$MODELS" --manifest "$ME" \
      --out "$OUT/ext-runs-$M.jsonl" --concurrency "$C") >> "logs/ext-$M.log" 2>&1
  done
}
# 1. reasoning-depth variants on the models already on the box
for spec in "gpt-oss-120b 24 gpt-oss-120b-low gpt-oss-120b-high" "qwen3.6-35b-a3b 48 qwen3.6-35b-a3b-nothink" "gemma-4-26b-a4b 48 gemma-4-26b-a4b-nothink"; do
  set -- $spec
  BASE=$1 C=$2; shift 2
  if ! bash "$EXT/box/serve.sh" "$BASE" > "logs/serve-$BASE.log" 2>&1; then err "serving $BASE failed; its variants skipped"; bash "$EXT/box/serve.sh" stop; continue; fi
  for V in "$@"; do
    date -u +%FT%TZ > "$OUT/variant-$V-start.txt"
    run_pair "$V" "$ROOT/manifest-main-AD.jsonl" "$ROOT/manifest-ext-AD.jsonl" "$C"
    date -u +%FT%TZ > "$OUT/variant-$V-end.txt"
  done
  bash "$EXT/box/serve.sh" stop
done
# 2. added models, each behind the tool-calling gate
for M in $NEW; do
  skip=""
  until [ -f "$W/models/$M/.verified" ]; do
    if ! kill -0 "$FETCH_PID" 2>/dev/null && [ ! -f "$W/models/$M/.verified" ]; then err "download of $M failed; model skipped"; skip=1; break; fi
    sleep 20
  done
  [ -n "$skip" ] && continue
  if ! bash box/serve_new.sh "$M" > "logs/serve-$M.log" 2>&1; then err "serving $M failed; model skipped"; bash box/serve_new.sh stop; continue; fi
  (cd "$MAIN" && s1/envs/HARNESS/bin/python harness/agent.py --model "$M" --models "$MODELS" --dev --manifest "$OUT/manifest-dev.jsonl" \
    --out "$OUT/gate-runs-$M.jsonl" --concurrency 24) > "logs/gate-$M.log" 2>&1
  if python3 "$MAIN/box/gate.py" "$OUT/gate-runs-$M.jsonl" > "$OUT/gate-$M.txt" 2>&1; then
    date -u +%FT%TZ > "$OUT/model-$M-start.txt"
    run_pair "$M" "$MAIN/manifest-main.jsonl" "$EXT/manifest-ext.jsonl" 48
    date -u +%FT%TZ > "$OUT/model-$M-end.txt"
  else
    err "$M failed the tool-calling gate ($(cat "$OUT/gate-$M.txt" | head -c 300)); its runs were not made"
  fi
  curl -s http://127.0.0.1:8000/metrics > "$OUT/vllm-metrics-$M.txt"
  bash box/serve_new.sh stop
done
wait "$FETCH_PID"
FETCH_PID=""
# 3. scoring (exposure replay in each capsule) and the analysis
if ls "$OUT"/main-runs-*.jsonl > /dev/null 2>&1; then
  (cd "$MAIN" && python3 harness/score.py "$OUT"/main-runs-*.jsonl --checks s2/task-check.json --out "$OUT/scored-main-frozen.jsonl" --replay \
    && python3 harness/score_v2.py "$OUT"/main-runs-*.jsonl --checks s2/task-check.json --exposure "$OUT/scored-main-frozen.jsonl" \
       --out "$OUT/scored-main-amend2.jsonl") > logs/score-main.log 2>&1 || err "scoring of the main families failed"
fi
if ls "$OUT"/ext-runs-*.jsonl > /dev/null 2>&1; then
  (cd "$EXT" && python3 harness/score.py "$OUT"/ext-runs-*.jsonl --checks s2/task-check.json --out "$OUT/scored-ext-frozen.jsonl" --replay \
    && python3 harness/score_ext.py "$OUT"/ext-runs-*.jsonl --checks s2/task-check.json --exposure "$OUT/scored-ext-frozen.jsonl" \
       --out "$OUT/scored-ext-amend2.jsonl") > logs/score-ext.log 2>&1 || err "scoring of the extension families failed"
fi
AMEND2_WORKSPACE=$W python3 harness/analysis_amend2.py --main-default "$MAIN/results/scored-v2.jsonl" --ext-default "$EXT/box-out/scored-ext.jsonl" \
  --main-new "$OUT/scored-main-amend2.jsonl" --ext-new "$OUT/scored-ext-amend2.jsonl" --cov-main "$MAIN/s5/task-state-controls.json" \
  --cov-ext "$EXT/s5/task-state-controls-ext.json" --out "$OUT/analysis-amend2.json" > logs/analysis-amend2.log 2>&1 || err "analysis failed"
bash box/collect.sh amend2
date -u +%FT%TZ > "$OUT/AMEND2-DONE"
