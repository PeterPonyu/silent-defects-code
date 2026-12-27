#!/usr/bin/env bash
# Amendment 3 on a fresh box (PROTOCOL-AMEND3.md). Runs from /workspace/amend3 beside the main capsule (/workspace/v3) and the extension
# capsule (/workspace/ext), both uploaded unchanged. Checks and setup first; any failure there stops the run before a model is served:
#   the digests of all three capsules; both capsules' environments from their locks; a box cross-check of every reference decision of the
#   main study and the extension against the laptop's values.
# Then, for each model as soon as its download is verified, the frozen serve script and the four variants (rerun, rewrite, neutral,
# rule) on the main and extension manifests, two passes each (the second redoes runs that ended in an error). With PART_C=1 (fixed in the
# frozen protocol), the two dense models follow, each behind the main study's tool-calling gate, on the arms-A-and-D manifests of
# amendment 2. Last: scoring with exposure replay for each variant in its own capsule, collect, AMEND3-DONE. The analysis runs on the
# laptop (harness/analysis_amend3.py). From the model loop on, a failure is recorded in box-out/errors.txt and the script goes on.
# Start with:  mkdir -p logs && nohup setsid bash box/amend3.sh > logs/amend3.log 2>&1 &
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
W=${WORK:-/workspace}
export PATH="$W/bin:$PATH" UV_CACHE_DIR="$W/uv-cache" UV_PYTHON_INSTALL_DIR="$W/uv-python" WORK="$W"
MAIN=$W/v3
EXT=$W/ext
OUT=$ROOT/box-out
PART_C=$(cat PART_C)
MODELS="gpt-oss-120b qwen3.6-35b-a3b gemma-4-26b-a4b"
DENSE="qwen3.6-27b gemma-4-31b"
VARIANTS="rerun rewrite neutral rule"
declare -A CONC=([gpt-oss-120b]=24 [qwen3.6-35b-a3b]=48 [gemma-4-26b-a4b]=48 [qwen3.6-27b]=32 [gemma-4-31b]=16)
FETCH_PID=""
cleanup() {
  for p in $FETCH_PID; do pkill -P "$p" 2>/dev/null || true; kill "$p" 2>/dev/null || true; done
}
trap cleanup EXIT
mkdir -p logs "$OUT"
date -u +%FT%TZ > "$OUT/amend3-start.txt"
sha256sum -c AMEND3-SHA256.txt > "$OUT/manifest-check-amend3.txt"
(cd "$MAIN" && sha256sum -c MANIFEST-SHA256.txt && sha256sum -c AMENDMENT-1-SHA256.txt) > "$OUT/manifest-check-main.txt"
(cd "$EXT" && sha256sum -c MANIFEST-EXT-SHA256.txt) > "$OUT/manifest-check-ext.txt"

# setup: the main capsule first (it installs uv and the tools venv used for the downloads), then the extension capsule
(cd "$MAIN" && mkdir -p s1/envs logs box-out && bash box/setup.sh) > logs/setup-main.log 2>&1
( set +e
  "$W/tools/bin/python" "$MAIN/box/fetch_models.py" $MODELS > logs/fetch_models.log 2>&1; rc=$?
  if [ "$PART_C" = 1 ]; then "$W/tools/bin/python" box/fetch_models.py $DENSE >> logs/fetch_models.log 2>&1 || rc=1; fi
  echo $rc > logs/fetch_models.exit ) &
FETCH_PID=$!
(cd "$EXT" && mkdir -p s1/envs logs box-out && bash box/setup.sh) > logs/setup-ext.log 2>&1

# reference decisions recomputed on the box and compared with the laptop's (a mismatch stops the run)
(cd "$MAIN" && python3 s2/check_tasks.py --out "$OUT/task-check-main-box.json") > logs/crosscheck-main.log 2>&1
python3 "$MAIN/box/crosscheck.py" "$OUT/task-check-main-box.json" "$MAIN/s2/task-check.json" > "$OUT/crosscheck-main.json"
(cd "$EXT" && python3 s2/check_tasks.py --out "$OUT/task-check-ext-box.json") > logs/crosscheck-ext.log 2>&1
(cd "$EXT" && python3 box/crosscheck.py "$OUT/task-check-ext-box.json") > "$OUT/crosscheck-ext.json"
(cd "$MAIN" && s1/envs/HARNESS/bin/python harness/manifest.py --dev --repeats 2 --out "$OUT/manifest-dev.jsonl") > /dev/null

set +e
err() { echo "$(date -u +%FT%TZ) $*" >> "$OUT/errors.txt"; }
wait_model() {        # returns 1 if the model's download failed
  until [ -f "$W/models/$1/.verified" ]; do
    if ! kill -0 "$FETCH_PID" 2>/dev/null && [ ! -f "$W/models/$1/.verified" ]; then return 1; fi
    sleep 20
  done
}
run_variant() {       # model, variant, concurrency; main then extension manifest; two passes
  local M=$1 V=$2 C=$3
  for pass in 1 2; do
    "$MAIN/s1/envs/HARNESS/bin/python" harness/run_variant.py --capsule "$MAIN" --variant "$V" -- --model "$M" \
      --models "$MAIN/harness/models.json" --manifest "$ROOT/manifest-main-$V.jsonl" --out "$OUT/main-runs-$V-$M.jsonl" \
      --concurrency "$C" >> "logs/main-$V-$M.log" 2>&1
    "$EXT/s1/envs/HARNESS/bin/python" harness/run_variant.py --capsule "$EXT" --variant "$V" -- --model "$M" \
      --models "$EXT/harness/models.json" --manifest "$ROOT/manifest-ext-$V.jsonl" --out "$OUT/ext-runs-$V-$M.jsonl" \
      --concurrency "$C" >> "logs/ext-$V-$M.log" 2>&1
  done
}
# Parts A and B: the three models of the main study at its settings
for M in $MODELS; do
  if ! wait_model "$M"; then err "download of $M failed; model skipped"; continue; fi
  if ! bash "$EXT/box/serve.sh" "$M" > "logs/serve-$M.log" 2>&1; then err "serving $M failed; model skipped"; bash "$EXT/box/serve.sh" stop; continue; fi
  for V in $VARIANTS; do
    date -u +%FT%TZ > "$OUT/$V-$M-start.txt"
    run_variant "$M" "$V" "${CONC[$M]}"
    date -u +%FT%TZ > "$OUT/$V-$M-end.txt"
  done
  curl -s http://127.0.0.1:8000/metrics > "$OUT/vllm-metrics-$M.txt"
  bash "$EXT/box/serve.sh" stop
done
# Part C (only if fixed in the frozen protocol): two dense models, each behind the tool-calling gate
if [ "$PART_C" = 1 ]; then
  for M in $DENSE; do
    if ! wait_model "$M"; then err "download of $M failed; model skipped"; continue; fi
    if ! bash box/serve_dense.sh "$M" > "logs/serve-$M.log" 2>&1; then err "serving $M failed; model skipped"; bash box/serve_dense.sh stop; continue; fi
    (cd "$MAIN" && s1/envs/HARNESS/bin/python harness/agent.py --model "$M" --models "$ROOT/harness/models-dense.json" --dev \
      --manifest "$OUT/manifest-dev.jsonl" --out "$OUT/gate-runs-$M.jsonl" --concurrency "${CONC[$M]}") > "logs/gate-$M.log" 2>&1
    if python3 "$MAIN/box/gate.py" "$OUT/gate-runs-$M.jsonl" > "$OUT/gate-$M.txt" 2>&1; then
      date -u +%FT%TZ > "$OUT/dense-$M-start.txt"
      for pass in 1 2; do
        (cd "$MAIN" && s1/envs/HARNESS/bin/python harness/agent.py --model "$M" --models "$ROOT/harness/models-dense.json" \
          --manifest "$ROOT/manifest-main-AD.jsonl" --out "$OUT/main-runs-dense-$M.jsonl" --concurrency "${CONC[$M]}") >> "logs/main-dense-$M.log" 2>&1
        (cd "$EXT" && s1/envs/HARNESS/bin/python harness/agent.py --model "$M" --models "$ROOT/harness/models-dense.json" \
          --manifest "$ROOT/manifest-ext-AD.jsonl" --out "$OUT/ext-runs-dense-$M.jsonl" --concurrency "${CONC[$M]}") >> "logs/ext-dense-$M.log" 2>&1
      done
      date -u +%FT%TZ > "$OUT/dense-$M-end.txt"
    else
      err "$M failed the tool-calling gate ($(head -c 300 "$OUT/gate-$M.txt")); its runs were not made"
    fi
    curl -s http://127.0.0.1:8000/metrics > "$OUT/vllm-metrics-$M.txt"
    bash box/serve_dense.sh stop
  done
fi
wait "$FETCH_PID"
FETCH_PID=""
# scoring: the frozen scorer's exposure replay, then the amendment-1 scorer of each capsule, separately for every variant
score() {             # label (variant or "dense"), run-file prefix
  local L=$1 P=$2
  if ls "$OUT"/main-runs-$P*.jsonl > /dev/null 2>&1; then
    (cd "$MAIN" && python3 harness/score.py "$OUT"/main-runs-$P*.jsonl --checks s2/task-check.json --out "$OUT/scored-main-$L-frozen.jsonl" --replay \
      && python3 harness/score_v2.py "$OUT"/main-runs-$P*.jsonl --checks s2/task-check.json --exposure "$OUT/scored-main-$L-frozen.jsonl" \
         --out "$OUT/scored-main-$L.jsonl") >> logs/score-main.log 2>&1 || err "scoring of main-study runs ($L) failed"
  fi
  if ls "$OUT"/ext-runs-$P*.jsonl > /dev/null 2>&1; then
    (cd "$EXT" && python3 harness/score.py "$OUT"/ext-runs-$P*.jsonl --checks s2/task-check.json --out "$OUT/scored-ext-$L-frozen.jsonl" --replay \
      && python3 harness/score_ext.py "$OUT"/ext-runs-$P*.jsonl --checks s2/task-check.json --exposure "$OUT/scored-ext-$L-frozen.jsonl" \
         --out "$OUT/scored-ext-$L.jsonl") >> logs/score-ext.log 2>&1 || err "scoring of extension runs ($L) failed"
  fi
}
for V in $VARIANTS; do score "$V" "$V-"; done
[ "$PART_C" = 1 ] && score dense dense-
bash box/collect.sh amend3
date -u +%FT%TZ > "$OUT/AMEND3-DONE"
