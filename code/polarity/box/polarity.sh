#!/usr/bin/env bash
# The polarity experiment on a fresh server (PROTOCOL-POLARITY.md, section 6). Runs from /workspace/v3/polarity inside the uploaded
# bundle: the main capsule (/workspace/v3), the extension capsule (/workspace/v3/ext) and amendment 4's capsule (/workspace/v3/amend4),
# all three as uploaded for earlier rentals, plus this directory. Checks and setup first; any failure there stops the run before a model
# is served: the digests of all four parts, both capsules' environments from their locks, every reference decision of the main study
# and the extension recomputed and compared with the recorded values, and the flipped references of the inverted wording re-derived
# from the recorded ones. The queue (harness/make_jobs.py) is then run by amendment 4's dispatcher through box/dispatch.py, one model
# server per GPU, each model downloaded when its jobs are next. Last: scoring with exposure replay in each capsule, each wording
# against its own references; collect; POLARITY-DONE. The analysis is not run here (harness/analysis_polarity.py on the laptop). From
# the queue on, a failure is recorded in box-out/errors.txt and the script goes on. Amendment 4's cost guard runs beside it.
# Start with:  mkdir -p logs && CAP_HOURS=<the rental's hour cap> nohup setsid bash box/polarity.sh > logs/polarity.log 2>&1 &
# Rehearsal on the laptop only: REHEARSAL_ENVS (existing environments instead of the setup) and DISPATCH_EXTRA (stand-in engine and
# GPUs); both are unset on a server.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
MAIN=$(cd "$ROOT/.." && pwd)
EXT=$MAIN/ext
cd "$ROOT"
W=${WORK:-/workspace}
export WORK="$W" PATH="$W/bin:$PATH" UV_CACHE_DIR="$W/uv-cache" UV_PYTHON_INSTALL_DIR="$W/uv-python" PYTHONDONTWRITEBYTECODE=1
OUT=$ROOT/box-out
for f in POLARITY-SHA256.txt; do [ -s "$f" ] || { echo "$f is missing from the bundle; not starting"; exit 1; }; done
if [ -f queue/dispatch.pid ] && grep -qa "dispatch.py" "/proc/$(cat queue/dispatch.pid)/cmdline" 2>/dev/null; then
  echo "a dispatcher (pid $(cat queue/dispatch.pid)) is running on this queue; not starting again"; exit 1
fi
mkdir -p logs "$OUT"
exec 8> logs/polarity.lock                 # one copy of this script at a time
flock -n 8 || { echo "this script is already running here; not starting again"; exit 1; }
rm -f "$OUT/queue-end.txt" "$OUT/POLARITY-DONE" "$OUT/QUEUE-LEFT.txt" "$OUT/dispatch-status.json"
[ -f "$OUT/polarity-start.txt" ] || date -u +%FT%TZ > "$OUT/polarity-start.txt"
date -u +%FT%TZ >> "$OUT/polarity-starts.txt"
# amendment 4's guard and collect script, run from here (each resolves its folder from its own path)
cp "$MAIN/amend4/box/guard.sh" "$MAIN/amend4/box/collect.sh" box/
pkill -f "[b]ox/guard[.]sh polarity" 2>/dev/null || true
CAP_HOURS=${CAP_HOURS:-12} nohup setsid bash box/guard.sh polarity > logs/guard.log 2>&1 8>&- &
sha256sum -c POLARITY-SHA256.txt > "$OUT/manifest-check-polarity.txt"
(cd "$MAIN" && sha256sum -c MANIFEST-SHA256.txt && sha256sum -c AMENDMENT-1-SHA256.txt) > "$OUT/manifest-check-main.txt"
(cd "$MAIN/amend4" && sha256sum -c AMEND4-SHA256.txt) > "$OUT/manifest-check-amend4.txt"
(cd "$EXT" && sha256sum -c MANIFEST-EXT-SHA256.txt) > "$OUT/manifest-check-ext.txt"
cmp "$MAIN/amend4/box/guard.sh" box/guard.sh && cmp "$MAIN/amend4/box/collect.sh" box/collect.sh

setup() {             # capsule directory
  if [ -n "${REHEARSAL_ENVS:-}" ]; then ln -sfn "$REHEARSAL_ENVS" "$1/s1/envs"; return; fi
  (cd "$1" && mkdir -p s1/envs logs box-out && timeout 2400 bash box/setup.sh)
}
# setup: the main capsule first (it installs uv and the tools venv used for the downloads), then the extension capsule
mkdir -p "$MAIN/s1" "$EXT/s1"
setup "$MAIN" > logs/setup-main.log 2>&1
# the queue: one job per model, capsule and repeat; jobs already in the queue in any state are left alone, so this script can be
# started again. The dispatcher starts now so that downloads run during the remaining setup and checks; it serves no model until
# CHECKS-OK exists.
python3 harness/make_jobs.py --queue queue > "$OUT/jobs.txt"
rm -f "$OUT/CHECKS-OK"
# shellcheck disable=SC2086
python3 box/dispatch.py --main "$MAIN" --ext "$EXT" --queue queue --out "$OUT" --wait-for "$OUT/CHECKS-OK" ${DISPATCH_EXTRA:-} > logs/dispatch.log 2>&1 8>&- &
DISPATCH_PID=$!
trap 'pkill -P "$DISPATCH_PID" 2>/dev/null; kill "$DISPATCH_PID" 2>/dev/null' EXIT
setup "$EXT" > logs/setup-ext.log 2>&1

# reference decisions recomputed here and compared with the recorded ones; the inverted wording's references re-derived from the
# recorded ones (a mismatch stops the run)
(cd "$MAIN" && timeout 1800 python3 s2/check_tasks.py --out "$OUT/task-check-main-box.json") > logs/crosscheck-main.log 2>&1
python3 "$MAIN/box/crosscheck.py" "$OUT/task-check-main-box.json" "$MAIN/s2/task-check.json" > "$OUT/crosscheck-main.json"
(cd "$EXT" && timeout 1800 python3 s2/check_tasks.py --out "$OUT/task-check-ext-box.json") > logs/crosscheck-ext.log 2>&1
(cd "$EXT" && python3 box/crosscheck.py "$OUT/task-check-ext-box.json") > "$OUT/crosscheck-ext.json"
python3 harness/flip_checks.py "$MAIN/s2/task-check.json" --verify tasks/task-check-inverted-main.json > "$OUT/flip-check.txt"
python3 harness/flip_checks.py "$EXT/s2/task-check.json" --verify tasks/task-check-inverted-ext.json >> "$OUT/flip-check.txt"

set +e
err() { echo "$(date -u +%FT%TZ) $*" >> "$OUT/errors.txt"; }
date -u +%FT%TZ > "$OUT/CHECKS-OK"
wait "$DISPATCH_PID" || err "the queue ended with failed or unrun jobs (see dispatch-status.json and queue/failed)"
trap - EXIT
date -u +%FT%TZ > "$OUT/queue-end.txt"
mkdir -p "$OUT/queue" && cp -r queue/done queue/failed queue/skipped queue/pending queue/moved "$OUT/queue/" 2>/dev/null
# scoring: the original scorer's exposure replay, then the amended scorer of each capsule, each wording against its own references
score() {             # capsule (main or ext), variant, references
  local C=$1 V=$2 CHK=$3 DIR=$MAIN AMENDED=score_v2.py
  if [ "$C" = ext ]; then DIR=$EXT; AMENDED=score_ext.py; fi
  if ls "$OUT"/"$C"-runs-"$V"-*.jsonl > /dev/null 2>&1; then
    (cd "$DIR" && python3 harness/score.py "$OUT"/"$C"-runs-"$V"-*.jsonl --checks "$CHK" --out "$OUT/scored-$C-$V-frozen.jsonl" --replay \
      && python3 harness/$AMENDED "$OUT"/"$C"-runs-"$V"-*.jsonl --checks "$CHK" --exposure "$OUT/scored-$C-$V-frozen.jsonl" \
         --out "$OUT/scored-$C-$V.jsonl") >> "logs/score-$C.log" 2>&1 || err "scoring of $C runs ($V) failed"
  else
    err "no $C runs ($V) to score"
  fi
}
score main rerun "$MAIN/s2/task-check.json"
score main inverted "$ROOT/tasks/task-check-inverted-main.json"
score ext rerun "$EXT/s2/task-check.json"
score ext inverted "$ROOT/tasks/task-check-inverted-ext.json"
# POLARITY-DONE means that this script has ended and the outputs are collected, not that every job ran: QUEUE-LEFT lists what did not
ls queue/pending queue/running queue/failed queue/skipped 2>/dev/null | grep -c "\.json$" > "$OUT/QUEUE-LEFT.txt"
ls queue/pending queue/running queue/failed queue/skipped 2>/dev/null >> "$OUT/QUEUE-LEFT.txt"
# amendment 4's serve script keeps the engine's logs in its own folder: copy them into logs/ so that collect takes them back
mkdir -p logs/engine && cp "$MAIN"/amend4/logs/vllm-*.log logs/engine/ 2>/dev/null
bash box/collect.sh polarity
date -u +%FT%TZ > "$OUT/POLARITY-DONE"
