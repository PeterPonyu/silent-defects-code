#!/usr/bin/env bash
# This experiment on a fresh server (PROTOCOL-AMEND4.md). Runs from /workspace/amend4 beside the main capsule (/workspace/v3) and the
# extension capsule (/workspace/ext), both uploaded unchanged. PARTS (file PARTS, fixed with the protocol for each server) lists what
# this server starts with: B (the eight variants with the three main models), C (two dense models, arms A and D), D (one large model,
# arms A and D). Checks and setup first; any failure there stops the run before a model is served: the digests of all three capsules,
# both capsules' environments from their locks, every reference decision of the main study and the extension recomputed and compared
# with the recorded values, and the tolerances recomputed. Then the parts become a queue of jobs (harness/make_jobs.py) that
# box/dispatch.py runs on the server's GPUs, one model server per GPU, downloading each model when its jobs are next. Last: scoring
# with exposure replay in each capsule, collect, AMEND4-DONE. The analysis is not run here (harness/analysis_amend4.py). From the
# queue on, a failure is recorded in box-out/errors.txt and the script goes on. A cost guard runs beside it (box/guard.sh): it stops
# this instance half an hour after the rental's hour cap, or half an hour after this script has ended, if the laptop has not.
# Start with:  mkdir -p logs && CAP_HOURS=<the rental's hour cap> nohup setsid bash box/amend4.sh > logs/amend4.log 2>&1 &
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
W=${WORK:-/workspace}
export PATH="$W/bin:$PATH" UV_CACHE_DIR="$W/uv-cache" UV_PYTHON_INSTALL_DIR="$W/uv-python" WORK="$W"
MAIN=$W/v3
EXT=$W/ext
OUT=$ROOT/box-out
# the capsule build writes both files (box/build_capsule.py); without them nothing may start
for f in PARTS AMEND4-SHA256.txt; do [ -s "$f" ] || { echo "$f is missing from the capsule; not starting"; exit 1; }; done
PARTS=" $(cat PARTS) "
VARIANTS="rerun shared swap gate gateshared gateswap"
# a second start while a dispatcher is working on the queue would score and report unfinished work: refuse it
if [ -f queue/dispatch.pid ] && grep -qa "dispatch.py" "/proc/$(cat queue/dispatch.pid)/cmdline" 2>/dev/null; then
  echo "a dispatcher (pid $(cat queue/dispatch.pid)) is running on this queue; not starting again"; exit 1
fi
mkdir -p logs "$OUT"
exec 8> logs/amend4.lock                 # one copy of this script at a time, also before the dispatcher exists
flock -n 8 || { echo "this script is already running here; not starting again"; exit 1; }
# marks of an earlier, ended start; the old status would make the laptop read hours without progress into this start
rm -f "$OUT/queue-end.txt" "$OUT/AMEND4-DONE" "$OUT/QUEUE-LEFT.txt" "$OUT/dispatch-status.json"
[ -f "$OUT/amend4-start.txt" ] || date -u +%FT%TZ > "$OUT/amend4-start.txt"
date -u +%FT%TZ >> "$OUT/amend4-starts.txt"
pkill -f "[b]ox/guard[.]sh" 2>/dev/null || true                           # one guard, with this start's cap
# (8>&-: the guard and the dispatcher must not inherit this script's lock, or a later start would be refused while they live)
CAP_HOURS=${CAP_HOURS:-12} nohup setsid bash box/guard.sh amend4 > logs/guard.log 2>&1 8>&- &
echo "$PARTS" > "$OUT/parts.txt"
sha256sum -c AMEND4-SHA256.txt > "$OUT/manifest-check-amend4.txt"
(cd "$MAIN" && sha256sum -c MANIFEST-SHA256.txt && sha256sum -c AMENDMENT-1-SHA256.txt) > "$OUT/manifest-check-main.txt"
(cd "$EXT" && sha256sum -c MANIFEST-EXT-SHA256.txt) > "$OUT/manifest-check-ext.txt"

# setup: the main capsule first (it installs uv and the tools venv used for the downloads), then the extension capsule
(cd "$MAIN" && mkdir -p s1/envs logs box-out && timeout 2400 bash box/setup.sh) > logs/setup-main.log 2>&1
# the queue: one job per model, capsule and repeat (or added-model step); jobs already in the queue in any state are left alone,
# so this script can be started again, and jobs can be added to or taken from queue/pending while it runs. The dispatcher starts
# now so that downloads run during the remaining setup and checks; it serves no model until CHECKS-OK exists.
python3 harness/make_jobs.py --parts "$PARTS" --queue queue > "$OUT/jobs.txt"
rm -f "$OUT/CHECKS-OK"
python3 box/dispatch.py --main "$MAIN" --ext "$EXT" --queue queue --out "$OUT" --wait-for "$OUT/CHECKS-OK" > logs/dispatch.log 2>&1 8>&- &
DISPATCH_PID=$!
trap 'pkill -P "$DISPATCH_PID" 2>/dev/null; kill "$DISPATCH_PID" 2>/dev/null' EXIT
(cd "$EXT" && mkdir -p s1/envs logs box-out && timeout 2400 bash box/setup.sh) > logs/setup-ext.log 2>&1

# reference decisions recomputed here and compared with the recorded ones (a mismatch stops the run)
(cd "$MAIN" && timeout 1800 python3 s2/check_tasks.py --out "$OUT/task-check-main-box.json") > logs/crosscheck-main.log 2>&1
python3 "$MAIN/box/crosscheck.py" "$OUT/task-check-main-box.json" "$MAIN/s2/task-check.json" > "$OUT/crosscheck-main.json"
(cd "$EXT" && timeout 1800 python3 s2/check_tasks.py --out "$OUT/task-check-ext-box.json") > logs/crosscheck-ext.log 2>&1
(cd "$EXT" && python3 box/crosscheck.py "$OUT/task-check-ext-box.json") > "$OUT/crosscheck-ext.json"
(cd "$MAIN" && s1/envs/HARNESS/bin/python harness/manifest.py --dev --repeats 2 --out "$OUT/manifest-dev.jsonl") > /dev/null
# the per-family tolerances recomputed here must equal the fixed ones (correct releases only; a mismatch stops the run)
cp tolerances.json "$OUT/tolerances-fixed.json"
timeout 1800 "$MAIN/s1/envs/HARNESS/bin/python" harness/calibrate_tolerances.py --capsule "$MAIN" --capsule "$EXT" --out "$OUT/tolerances-box.json" > logs/tolerances.log 2>&1
python3 -c "import json,sys; a=json.load(open('tolerances.json'))['tolerance']; b=json.load(open('$OUT/tolerances-box.json'))['tolerance']; sys.exit(0 if a==b else 'tolerances differ: %s' % {k:(a[k],b.get(k)) for k in a if a[k]!=b.get(k)})"

set +e
err() { echo "$(date -u +%FT%TZ) $*" >> "$OUT/errors.txt"; }
date -u +%FT%TZ > "$OUT/CHECKS-OK"
wait "$DISPATCH_PID" || err "the queue ended with failed or unrun jobs (see dispatch-status.json and queue/failed)"
trap - EXIT
date -u +%FT%TZ > "$OUT/queue-end.txt"
mkdir -p "$OUT/queue" && cp -r queue/done queue/failed queue/skipped queue/pending queue/moved "$OUT/queue/" 2>/dev/null
# scoring: the original scorer's exposure replay, then the amended scorer of each capsule, separately for every variant
score() {             # label (variant or "added"), run-file prefix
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
score added added-
# AMEND4-DONE means that this script has ended and the outputs are collected, not that every job ran: QUEUE-LEFT lists what did not
ls queue/pending queue/running queue/failed queue/skipped 2>/dev/null | grep -c "\.json$" > "$OUT/QUEUE-LEFT.txt"
ls queue/pending queue/running queue/failed queue/skipped 2>/dev/null >> "$OUT/QUEUE-LEFT.txt"
bash box/collect.sh amend4
date -u +%FT%TZ > "$OUT/AMEND4-DONE"
