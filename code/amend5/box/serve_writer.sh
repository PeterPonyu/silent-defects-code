#!/usr/bin/env bash
# Start (or stop) the vLLM server of one writer of amendment 5 (step E) and wait until it answers. Modeled on amend4/box/serve_added.sh,
# whose serving settings it repeats: the main study's box/serve.sh for the three agent models, amendment 4's for Qwen3.6-27B and
# Gemma 4 31B. vLLM 0.32.0 (the main study's engine; the image's if it is that version, else a venv with it), --max-model-len 65536,
# --gpu-memory-utilization 0.92, --generation-config auto (sampling defaults from the model's generation_config.json),
# --no-async-scheduling when the engine accepts it, and the model's parser and template flags; Gemma's tool chat template is checked
# against the digest of vLLM 0.32.0's examples/tool_chat_template_gemma4.jinja. One change, fixed by the protocol
# (PROTOCOL-AMEND5.md 2.2): Gemma 4 31B at --max-model-len 16384. The server log is logs/vllm-<writer>-<start time>.log (never
# overwritten); logs/vllm-<writer>.last names the latest.
# Usage: [PORT=8000] box/serve_writer.sh WRITER | [PORT=8000] box/serve_writer.sh stop
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
W=${WORK:-/workspace}
PORT=${PORT:-8000}
PIDF=logs/vllm-$PORT.pid
ENGINE=0.32.0
GEMMA_TEMPLATE_SHA256=afdbb2abe3667ccde95cc2f86919f05370339399bab5f750950a4390523b8927
mkdir -p logs

# The server is started with setsid, so its pid is also the id of its process group: the engine's workers are stopped with it. Then
# wait until the GPUs have given their memory back (all GPUs when CUDA_VISIBLE_DEVICES is not set), because a server started while
# a worker still holds memory fails to load.
gpus_free() {
  command -v nvidia-smi > /dev/null 2>&1 || return 0
  local used
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits ${CUDA_VISIBLE_DEVICES:+-i "$CUDA_VISIBLE_DEVICES"} 2>/dev/null | sort -n | tail -1)
  [ -z "$used" ] || [ "$used" -lt 2000 ]
}
started() { cut -d')' -f2- "/proc/$1/stat" 2>/dev/null | awk '{print $20}'; }     # start time of a process, in clock ticks since boot
stop_server() {
  if [ -f "$PIDF" ]; then
    local pid born; read -r pid born < "$PIDF" || true
    # a pid file can outlive its server: act only if the process with this pid started at the recorded time and leads its own group
    if [ -n "$pid" ] && [ -n "${born:-}" ] && [ "$(started "$pid")" = "$born" ] && [ "$(ps -o pgid= -p "$pid" 2>/dev/null | tr -d ' ')" = "$pid" ]; then
      kill -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true
      for _ in $(seq 1 60); do pgrep -s "$pid" > /dev/null 2>&1 || kill -0 "$pid" 2>/dev/null || break; sleep 2; done
      kill -9 -- "-$pid" 2>/dev/null || true
      pkill -9 -s "$pid" 2>/dev/null || true
      kill -9 "$pid" 2>/dev/null || true
    fi
    rm -f "$PIDF"
  fi
  for _ in $(seq 1 60); do gpus_free && return 0; sleep 2; done
  # memory is still held: stop what holds it if it is an engine process of this box, then look once more
  for p in $(nvidia-smi --query-compute-apps=pid --format=csv,noheader ${CUDA_VISIBLE_DEVICES:+-i "$CUDA_VISIBLE_DEVICES"} 2>/dev/null); do
    grep -qa vllm "/proc/$p/cmdline" 2>/dev/null && kill -9 "$p" 2>/dev/null || true
  done
  sleep 5
  gpus_free || echo "warning: GPU memory is still in use after the stop"
}
if [ "${1:-}" = "stop" ]; then stop_server; exit 0; fi

M=$1
gemma_template() {         # the template file of the main study's servers, checked against vLLM 0.32.0's
  TPL=$(ls /vllm-workspace/examples/tool_chat_template_gemma4.jinja 2>/dev/null || find /usr /opt /vllm-workspace -name tool_chat_template_gemma4.jinja 2>/dev/null | head -1 || true)
  if [ -z "$TPL" ]; then
    TPL=$W/tool_chat_template_gemma4.jinja
    ( flock 9; [ -s "$TPL" ] || { curl -sSL --retry 5 -o "$TPL.part" "https://raw.githubusercontent.com/vllm-project/vllm/v$ENGINE/examples/tool_chat_template_gemma4.jinja" && mv "$TPL.part" "$TPL"; } ) 9> "$W/.template.lock"
  fi
  [ "$(sha256sum "$TPL" | cut -d' ' -f1)" = "$GEMMA_TEMPLATE_SHA256" ] || { echo "the Gemma chat template $TPL is not vLLM $ENGINE's; not serving"; exit 1; }
}
MAXLEN=65536
ENVX=()
case "$M" in
  qwen3-235b-a22b-instruct-2507)
      SERVED=Qwen/Qwen3-235B-A22B-Instruct-2507-FP8
      [ "${TP:-0}" = 4 ] || { echo "the scale model needs four GPUs"; exit 2; }
      ARGS=(--tensor-parallel-size 4 --enable-auto-tool-choice --tool-call-parser hermes)
      START_TRIES=180 ;;
  gpt-oss-120b) SERVED=openai/gpt-oss-120b; ARGS=(--tool-call-parser openai --enable-auto-tool-choice) ;;
  qwen3.6-35b-a3b) SERVED=Qwen/Qwen3.6-35B-A3B-FP8; ENVX=(VLLM_USE_DEEP_GEMM=0)
                   ARGS=(--enable-auto-tool-choice --tool-call-parser qwen3_coder --reasoning-parser qwen3 --language-model-only) ;;
  gemma-4-26b-a4b) SERVED=google/gemma-4-26B-A4B-it; gemma_template
                   ARGS=(--enable-auto-tool-choice --tool-call-parser gemma4 --reasoning-parser gemma4 --chat-template "$TPL" --language-model-only) ;;
  qwen3.6-27b) SERVED=Qwen/Qwen3.6-27B-FP8; ENVX=(VLLM_USE_DEEP_GEMM=0)
               ARGS=(--enable-auto-tool-choice --tool-call-parser qwen3_coder --reasoning-parser qwen3 --language-model-only) ;;
  gemma-4-31b) SERVED=google/gemma-4-31B-it; MAXLEN=16384; gemma_template
               ARGS=(--enable-auto-tool-choice --tool-call-parser gemma4 --reasoning-parser gemma4 --chat-template "$TPL" --language-model-only) ;;
  *) echo "unknown model $M"; exit 2 ;;
esac
[ -f "$W/models/$M/.verified" ] || { echo "$W/models/$M is not verified (box/fetch_models.py); not serving"; exit 1; }

VLLM=$(command -v vllm || true)
if [ -n "$VLLM" ] && [ "$("$VLLM" --version 2>/dev/null | tail -1)" != "$ENGINE" ]; then VLLM=""; fi
if [ -z "$VLLM" ]; then
  VENV=$W/vllm-venv
  (
    flock 9
    if [ ! -x "$VENV/bin/vllm" ]; then
      uv venv -q -p 3.12 "$VENV"
      uv pip install -q -p "$VENV/bin/python" "vllm==$ENGINE" --torch-backend=auto
    fi
  ) 9> "$W/.vllm-install.lock"
  VLLM="$VENV/bin/vllm"
fi
[ "$("$VLLM" --version 2>/dev/null | tail -1)" = "$ENGINE" ] || { echo "$VLLM is not vLLM $ENGINE; not serving"; exit 1; }

stop_server
LOG=logs/vllm-$M-$(date -u +%Y%m%dT%H%M%SZ).log
echo "$LOG" > "logs/vllm-$M.last"
start() {
  echo "== $(date -u +%FT%TZ) $VLLM serve $W/models/$M --served-model-name $SERVED --port $PORT --max-model-len $MAXLEN $*" >> "$LOG"
  nohup setsid env ${ENVX[@]+"${ENVX[@]}"} "$VLLM" serve "$W/models/$M" --served-model-name "$SERVED" --port "$PORT" --max-model-len "$MAXLEN" \
    --gpu-memory-utilization 0.92 --generation-config auto "${ARGS[@]}" "$@" >> "$LOG" 2>&1 &
  echo "$! $(started $!)" > "$PIDF"
}
start --no-async-scheduling
RETRIED=0
for i in $(seq 1 "${START_TRIES:-480}"); do                    # 480 x 5 s: 40 minutes
  if curl --noproxy '*' -sf "http://127.0.0.1:$PORT/v1/models" > /dev/null; then
    echo "server up for $M ($SERVED, vLLM $ENGINE, max-model-len $MAXLEN) after $((i * 5)) s; log $LOG"; exit 0
  fi
  if ! kill -0 "$(cut -d' ' -f1 "$PIDF")" 2>/dev/null; then
    if [ "$RETRIED" = 0 ] && grep -q -i "unrecognized arguments\|no such option" "$LOG"; then
      echo "retrying without --no-async-scheduling"; RETRIED=1; start; continue
    fi
    echo "server died"; tail -40 "$LOG"; exit 1
  fi
  sleep 5
done
echo "server did not come up in $(( ${START_TRIES:-480} * 5 / 60 )) min"; tail -40 "$LOG"; exit 1
