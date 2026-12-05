#!/usr/bin/env bash
# Step E of amendment 5 on a rented box (PROTOCOL-AMEND5.md 2.2): the five writers in turn, each on the box's GPU. For each writer:
# its weights are checked against the pinned revision (box/fetch_models.py; downloaded first if absent, in the background while an
# earlier writer works), vLLM is started at the writer's settings (box/serve_writer.sh), the server's sampling defaults are checked
# against the model's generation configuration (box/check_sampling.py), the versions are written (harness/write_versions.py, which
# checks the settings files, the served model and the context length before it sends anything), and the server is stopped. Start and
# end times, the server log and metrics, the checks and the client's log and summary go to box-out/writers/. Then every writer's
# SHA256SUMS is verified and versions/MANIFEST-SHA256.txt is written. Any failed check stops the stage with exit 1 and the server
# stopped (box-out/writers/STOPPED.txt says why); the script deletes nothing, and a writer whose requests are all closed (a reply, a
# rejection, or no answer after the retries) is not served again, so the script can be started again after a stop. write_versions.py
# stops a writer's run at the first rejection (HTTP 4xx), so the stage stops there too. Not part of this script: the rental, the
# laptop's watchdog and the cost guard.
# Layout: this amendment's directory inside the main capsule (MAIN, default the parent directory, holds harness/models.json and
# amend4/harness/models-added.json, and box/uv-0.11.3.sha256); freeze 1 must be in AMEND5-SHA256.txt here (paths relative to here).
# Start with:  mkdir -p logs && nohup setsid bash box/writers.sh > logs/writers.log 2>&1 &
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
W=${WORK:-/workspace}
MAIN=${MAIN:-$(cd "$ROOT/.." && pwd)}
export PATH="$W/bin:$PATH" UV_CACHE_DIR="$W/uv-cache" UV_PYTHON_INSTALL_DIR="$W/uv-python" WORK="$W"
WRITERS=${WRITERS:-"gpt-oss-120b qwen3.6-35b-a3b gemma-4-26b-a4b qwen3.6-27b gemma-4-31b"}
CONCURRENCY=${CONCURRENCY:-8}
PORT=${PORT:-8000}
PY=${PY:-python3}                         # write_versions.py and check_sampling.py need only the standard library
TOOLS_PY=$W/tools/bin/python               # huggingface_hub, for the downloads (the main capsule's box/setup.sh makes the same venv)
OUT=${WRITER_OUT:-$ROOT/box-out/writers}
VERS=${VERS:-$ROOT/versions}
mkdir -p logs "$OUT" "$VERS"
exec 8> logs/writers.lock
flock -n 8 || { echo "writers.sh is already running here; not starting again"; exit 1; }
stamp() { date -u +%FT%TZ; }
note() { echo "$(stamp) $*" | tee -a "$OUT/progress.txt"; }
fail() { echo "$(stamp) STOPPED: $*" | tee -a "$OUT/STOPPED.txt" "$OUT/progress.txt"; PORT=$PORT bash box/serve_writer.sh stop 8>&- || true; exit 1; }
FETCH_PID=
trap '[ -z "$FETCH_PID" ] || { pkill -P "$FETCH_PID" 2>/dev/null; kill "$FETCH_PID" 2>/dev/null; } || true' EXIT
note "writers.sh started for: $WRITERS (concurrency $CONCURRENCY, port $PORT)"
[ ! -f "$OUT/WRITERS-DONE" ] || mv "$OUT/WRITERS-DONE" "$OUT/WRITERS-DONE.before-$(date -u +%Y%m%dT%H%M%SZ)"   # an earlier start's mark

# checks before anything is served
[ -s AMEND5-SHA256.txt ] || fail "AMEND5-SHA256.txt is missing: freeze 1 comes before any version is written"
sha256sum --quiet -c AMEND5-SHA256.txt > "$OUT/freeze1-check.txt" 2>&1 || fail "files differ from AMEND5-SHA256.txt (see freeze1-check.txt)"
for f in "$MAIN/harness/models.json" "$MAIN/amend4/harness/models-added.json"; do [ -s "$f" ] || fail "$f is missing (set MAIN)"; done
for M in $WRITERS; do
  case " gpt-oss-120b qwen3.6-35b-a3b gemma-4-26b-a4b qwen3.6-27b gemma-4-31b " in *" $M "*) ;; *) fail "unknown writer $M" ;; esac
done

# uv and the tools venv, as the main capsule's box/setup.sh makes them, if they are not here yet (uv also installs vLLM 0.32.0 when
# the image has no such engine; box/serve_writer.sh)
need_uv() {
  if ! command -v uv > /dev/null || [ "$(uv --version | awk '{print $2}')" != "0.11.3" ]; then
    mkdir -p "$W/bin"
    curl -sSL --retry 5 -o "$W/uv.tgz" https://github.com/astral-sh/uv/releases/download/0.11.3/uv-x86_64-unknown-linux-gnu.tar.gz
    echo "$(awk '{print $1}' "$MAIN/box/uv-0.11.3.sha256")  $W/uv.tgz" | sha256sum -c - || fail "the uv download does not match its digest"
    tar -xzf "$W/uv.tgz" -C "$W"
    cp "$W/uv-x86_64-unknown-linux-gnu/uv" "$W/uv-x86_64-unknown-linux-gnu/uvx" "$W/bin/"
  fi
}
if [ ! -x "$TOOLS_PY" ]; then
  need_uv
  uv venv -q -p 3.12 "$W/tools"
  uv pip install -q -p "$TOOLS_PY" --exclude-newer 2026-11-01 huggingface_hub==2.4.0
fi
if [ "$(vllm --version 2>/dev/null | tail -1)" != 0.32.0 ] && [ ! -x "$W/vllm-venv/bin/vllm" ]; then need_uv; fi

# requests left per writer (no server needed); writers with none are not served again
TODO=""
for M in $WRITERS; do
  "$PY" harness/write_versions.py --writer "$M" --out "$VERS" --log-dir "$OUT" --capsule "$MAIN" --reconcile-only \
    || fail "$M: previous raw replies, versions, or request history could not be reconciled"
  n=$("$PY" harness/write_versions.py --writer "$M" --out "$VERS" --log-dir "$OUT" --capsule "$MAIN" --count-pending) \
    || fail "$M: could not count its requests"
  if [ "$n" = 0 ]; then note "$M: no request left to send; not served"; else TODO="$TODO $M"; note "$M: $n requests to send"; fi
done
{ nvidia-smi; } > "$OUT/nvidia-smi.txt" 2>&1 || true

# downloads, one model at a time in writer order, while earlier writers work
if [ -n "$TODO" ]; then
  ( "$TOOLS_PY" box/fetch_models.py $TODO --dir "$W/models" >> logs/fetch_models.log 2>&1; echo $? > logs/fetch_models.exit ) 8>&- &
  FETCH_PID=$!
fi

for M in $TODO; do
  resend=()
  if [ "${RESEND_REJECTED_WRITER:-}" = "$M" ]; then
    [ -n "${REJECTION_DEVIATION:-}" ] || fail "record the cause and correction in REJECTION_DEVIATION before resending $M"
    note "$M HTTP 4xx correction: $REJECTION_DEVIATION"
    resend=(--resend-rejected)
  fi
  until [ -f "$W/models/$M/.verified" ] || ! kill -0 "$FETCH_PID" 2>/dev/null; do sleep 20; done
  "$TOOLS_PY" box/fetch_models.py "$M" --dir "$W/models" > "$OUT/$M-weights.txt" 2>&1 \
    || fail "$M: its weights are not the pinned revision or could not be fetched (see $M-weights.txt and logs/fetch_models.log)"
  stamp >> "$OUT/$M-start.txt"
  note "$M: serving"
  PORT=$PORT bash box/serve_writer.sh "$M" >> "$OUT/$M-serve.txt" 2>&1 8>&- || fail "$M: the server did not come up (see $M-serve.txt)"
  LOG=$(cat "logs/vllm-$M.last")
  "$PY" box/check_sampling.py "$W/models/$M" "$LOG" > "$OUT/$M-sampling.txt" 2>&1 \
    || fail "$M: the server's sampling defaults are not the model's generation configuration (see $M-sampling.txt)"
  RC=0
  "$PY" harness/write_versions.py --writer "$M" --base-url "http://127.0.0.1:$PORT/v1" --concurrency "$CONCURRENCY" --out "$VERS" \
    --log-dir "$OUT" --capsule "$MAIN" "${resend[@]}" >> "$OUT/$M-client.log" 2>&1 8>&- || RC=$?
  curl --noproxy '*' -s "http://127.0.0.1:$PORT/metrics" > "$OUT/$M-vllm-metrics-$(date -u +%Y%m%dT%H%M%SZ).txt" || true
  PORT=$PORT bash box/serve_writer.sh stop 8>&- || true
  stamp >> "$OUT/$M-end.txt"
  cp "$LOG" "$OUT/"
  [ "$RC" = 0 ] || fail "$M: write_versions.py ended with status $RC (2: a check failed; 3: requests left; see $M-client.log)"
  note "$M: done"
done
[ -z "$FETCH_PID" ] || wait "$FETCH_PID" || true

# every writer's digests verified, then the manifest of versions/ (dot files are locks and temporary files)
for M in $WRITERS; do
  [ -f "$VERS/SHA256SUMS-$M.txt" ] || fail "$M has no SHA256SUMS-$M.txt"
  (cd "$VERS" && sha256sum --quiet -c "SHA256SUMS-$M.txt") > "$OUT/$M-sums-check.txt" 2>&1 || fail "$M: files differ from SHA256SUMS-$M.txt"
done
(cd "$VERS" && find . -type f ! -name 'MANIFEST-SHA256.txt' ! -name '.*' -printf '%P\0' | sort -z | xargs -0 -r sha256sum) > "$VERS/.MANIFEST-SHA256.txt.tmp"
mv "$VERS/.MANIFEST-SHA256.txt.tmp" "$VERS/MANIFEST-SHA256.txt"
for M in $WRITERS; do
  p=$(find "$VERS" -path "$VERS/raw" -prune -o -path "*/$M/s*.py" -print | wc -l)
  c=$(find "$VERS" -path "$VERS/raw" -prune -o -path "*/$M/s*.nocode" -print | wc -l)
  why=$(find "$VERS" -path "$VERS/raw" -prune -o -path "*/$M/s*.nocode" -print0 | xargs -0 -r cat | { grep -o '"reason": "[^"]*"' || true; } \
        | cut -d'"' -f4 | sort | uniq -c | awk '{n = $1; $1 = ""; printf "%s%s %d", s, substr($0, 2), n; s = ", "}')
  echo "$M: $p modules, $c without code (${why:-none}); $((95 - p - c)) of 95 requests not closed"
done | tee "$OUT/WRITERS-SUMMARY.txt"
cp "$VERS/MANIFEST-SHA256.txt" "$OUT/versions-MANIFEST-SHA256-$(date -u +%Y%m%dT%H%M%SZ).txt"
cat "$W"/models/*/.verified > "$OUT/model-revisions.txt" 2>/dev/null || true
note "manifest of versions/ written: $(wc -l < "$VERS/MANIFEST-SHA256.txt") files"
stamp > "$OUT/WRITERS-DONE"
