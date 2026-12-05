#!/usr/bin/env bash
# Run one approved phase on its box. Frozen input files live inside the main capsule's amend5 directory.
# bash box/amend5.sh E|G|H ; use the approved segment's remaining hour cap in CAP_HOURS.
set -euo pipefail
phase=${1:?phase E, G, or H}
case "$phase" in E|G|H) ;; *) exit 2 ;; esac
: "${CAP_HOURS:?use the hour cap of this approved rental segment}"
root=$(cd "$(dirname "$0")/.." && pwd)
main=$(cd "$root/.." && pwd)
ext=$main/ext
work=${WORK:-/workspace}
export WORK="$work" PATH="$work/bin:$PATH" UV_CACHE_DIR="$work/uv-cache" UV_PYTHON_INSTALL_DIR="$work/uv-python" PYTHONDONTWRITEBYTECODE=1
cd "$root"
stage=$root/phases/$phase
out=$stage/box-out
mkdir -p "$out" "$stage/logs" logs
exec 7>logs/amend5.lock
flock -n 7 || { echo "another amendment 5 phase is running"; exit 1; }
sha256sum --quiet -c AMEND5-SHA256.txt
(cd "$main" && sha256sum --quiet -c MANIFEST-SHA256.txt && sha256sum --quiet -c AMENDMENT-1-SHA256.txt)
(cd "$main/amend4" && sha256sum --quiet -c AMEND4-SHA256.txt)
(cd "$ext" && sha256sum --quiet -c MANIFEST-EXT-SHA256.txt)
if [[ "$phase" != E ]]; then sha256sum --quiet -c AMEND5-FREEZE2-SHA256.txt; fi
if [[ -e "$out/AMEND5-DONE" ]]; then
  (cd "$out" && sha256sum --quiet -c OUT-SHA256-amend5.txt)
  echo "phase $phase already completed and verified"
  if [[ -f "$out/dispatch-exit-$phase.txt" ]]; then exit "$(cat "$out/dispatch-exit-$phase.txt")"; fi
  exit 0
fi
# The guard resolves its output directory from its own path. Run the original bytes under this phase.
mkdir -p "$stage/box"
cp "$main/amend4/box/guard.sh" "$stage/box/guard.sh"
nohup setsid flock -n "$stage/guard.lock" bash "$stage/box/guard.sh" amend5 >> "$stage/logs/guard.log" 2>&1 7>&- &
printf '%s\n' "$phase" > "$out/phase.txt"
if [[ "$phase" == E ]]; then
  # Keep even interrupted writer attempts inside the tree copied by the watchdog.
  WRITER_OUT="$out/writers" VERS="$out/versions" bash box/writers.sh 7>&-
else
  for cap in "$main" "$ext"; do
    (cd "$cap" && mkdir -p s1/envs && bash box/setup.sh) >> "$stage/logs/setup.log" 2>&1
    capname=main
    if [[ "$cap" == "$ext" ]]; then capname=ext; fi
    result="$out/references-$capname.json"
    (cd "$cap" && python3 -B s2/check_tasks.py --out "$result" && python3 -B box/crosscheck.py "$result" s2/task-check.json) >> "$stage/logs/reference-check.log"
  done
  python3 -B box/verify_inputs.py --build-envs --replay --workers "${VERIFY_WORKERS:-8}" > "$out/input-check.txt"
  queue=$out/queue-$phase
  python3 -B harness/make_jobs5.py --phase "$phase" --queue "$queue"
  rc=0
  python3 -B box/dispatch.py --main "$main" --ext "$ext" --out "$out" --queue "$queue" >> "$stage/logs/dispatch.log" 2>&1 7>&- || rc=$?
  echo "$rc" > "$out/dispatch-exit-$phase.txt"
  if compgen -G "$queue/pending/*.json" >/dev/null || compgen -G "$queue/running/*.json" >/dev/null; then
    echo "phase $phase has unfinished blocks; their queue and run logs are preserved"
    exit 3
  fi
  if [[ "$rc" != 0 && "$rc" != 3 ]]; then exit "$rc"; fi
  date -u +%FT%TZ > "$out/queue-end.txt"
fi
tar -czf "$out/logs-$phase.tgz" logs "phases/$phase/logs"
# Completion is published only after the digest list is ready to copy.
(cd "$out" && find . -type f ! -name 'OUT-SHA256-amend5.txt' ! -name 'AMEND5-DONE' ! -name '.*' \
  ! -path './guard.txt' ! -path './errors.txt' ! -path './SELF-STOP.txt' -print0 | sort -z | xargs -0 -r sha256sum) > logs/output-digests.tmp
mv logs/output-digests.tmp "$out/OUT-SHA256-amend5.txt"
date -u +%FT%TZ > "$out/AMEND5-DONE"
exit "${rc:-0}"

