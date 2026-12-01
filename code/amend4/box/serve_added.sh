#!/usr/bin/env bash
# Start (or stop) the vLLM OpenAI-compatible server for one model and wait until it answers. PORT (default 8000) and
# CUDA_VISIBLE_DEVICES choose the port and the GPUs, so several servers can run side by side, one per GPU (box/dispatch.py).
# The serve script of the main study and the extension with added cases: two dense models (flags as for the same developer's model in
# the main study) and one large model (flags from the serving engine's published recipe, without speculative decoding).
# Usage: [PORT=8001 CUDA_VISIBLE_DEVICES=1] box/serve_added.sh MODEL | [PORT=8001] box/serve_added.sh stop
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
W=${WORK:-/workspace}
PORT=${PORT:-8000}
PIDF=logs/vllm-$PORT.pid
mkdir -p logs

# The server is started with setsid, so its pid is also the id of its process group and session: the engine's workers (one per GPU
# for a model on several GPUs) are stopped with it. Then wait until this slot's GPUs have given their memory back, because a
# server started while a worker still holds memory fails to load.
gpus_free() {
  command -v nvidia-smi > /dev/null 2>&1 || return 0
  [ -n "${CUDA_VISIBLE_DEVICES:-}" ] || return 0
  local used
  used=$(nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits -i "$CUDA_VISIBLE_DEVICES" 2>/dev/null | sort -n | tail -1)
  [ -z "$used" ] || [ "$used" -lt 2000 ]
}
started() { cut -d')' -f2- "/proc/$1/stat" 2>/dev/null | awk '{print $20}'; }     # start time of a process, in clock ticks since boot
stop_server() {
  if [ -f $PIDF ]; then
    local pid born; read -r pid born < $PIDF || true
    # a pid file can outlive its server (a restarted container, a reused pid): act only if the process with this pid started at
    # the recorded time and leads its own group
    if [ -n "$pid" ] && [ -n "${born:-}" ] && [ "$(started "$pid")" = "$born" ] && [ "$(ps -o pgid= -p "$pid" 2>/dev/null | tr -d ' ')" = "$pid" ]; then
      kill -- "-$pid" 2>/dev/null || kill "$pid" 2>/dev/null || true
      for _ in $(seq 1 60); do pgrep -s "$pid" > /dev/null 2>&1 || kill -0 "$pid" 2>/dev/null || break; sleep 2; done
      kill -9 -- "-$pid" 2>/dev/null || true
      pkill -9 -s "$pid" 2>/dev/null || true
      kill -9 "$pid" 2>/dev/null || true
    fi
    rm -f $PIDF
  fi
  for _ in $(seq 1 60); do gpus_free && return 0; sleep 2; done
  # memory is still held on this slot's GPUs: stop what holds it (only this script's servers use them), then look once more
  # (the pids reported can be the host's: only a pid that is an engine process here is touched)
  for p in $(nvidia-smi --query-compute-apps=pid --format=csv,noheader -i "$CUDA_VISIBLE_DEVICES" 2>/dev/null); do
    grep -qa vllm "/proc/$p/cmdline" 2>/dev/null && kill -9 "$p" 2>/dev/null || true
  done
  sleep 5
  gpus_free || echo "warning: GPU memory on $CUDA_VISIBLE_DEVICES is still in use after the stop"
}
if [ "${1:-}" = "stop" ]; then stop_server; exit 0; fi

M=$1
ENGINE=0.32.0                          # the serving engine of the main study and the extension; a model may need a later one
ENVX=()
case "$M" in
  gpt-oss-120b) SERVED=openai/gpt-oss-120b; ARGS=(--tool-call-parser openai --enable-auto-tool-choice) ;;
  gpt-oss-20b) SERVED=openai/gpt-oss-20b; ARGS=(--tool-call-parser openai --enable-auto-tool-choice) ;;
  qwen3.6-35b-a3b) SERVED=Qwen/Qwen3.6-35B-A3B-FP8; ENVX=(VLLM_USE_DEEP_GEMM=0)
                   ARGS=(--enable-auto-tool-choice --tool-call-parser qwen3_coder --reasoning-parser qwen3 --language-model-only) ;;
  gemma-4-26b-a4b) SERVED=google/gemma-4-26B-A4B-it
                   TPL=$(ls /vllm-workspace/examples/tool_chat_template_gemma4.jinja 2>/dev/null || find /usr /opt /vllm-workspace -name tool_chat_template_gemma4.jinja 2>/dev/null | head -1 || true)
                   if [ -z "$TPL" ]; then
                     TPL=$W/tool_chat_template_gemma4.jinja
                     ( flock 9; [ -s "$TPL" ] || { curl -sSL --retry 5 -o "$TPL.part" https://raw.githubusercontent.com/vllm-project/vllm/v0.32.0/examples/tool_chat_template_gemma4.jinja && mv "$TPL.part" "$TPL"; } ) 9> "$W/.template.lock"
                   fi
                   ARGS=(--enable-auto-tool-choice --tool-call-parser gemma4 --reasoning-parser gemma4 --chat-template "$TPL" --language-model-only) ;;
  qwen3.6-27b) SERVED=Qwen/Qwen3.6-27B-FP8; ENVX=(VLLM_USE_DEEP_GEMM=0)
               ARGS=(--enable-auto-tool-choice --tool-call-parser qwen3_coder --reasoning-parser qwen3 --language-model-only) ;;
  gemma-4-31b) SERVED=google/gemma-4-31B-it
                   TPL=$(ls /vllm-workspace/examples/tool_chat_template_gemma4.jinja 2>/dev/null || find /usr /opt /vllm-workspace -name tool_chat_template_gemma4.jinja 2>/dev/null | head -1 || true)
                   if [ -z "$TPL" ]; then
                     TPL=$W/tool_chat_template_gemma4.jinja
                     ( flock 9; [ -s "$TPL" ] || { curl -sSL --retry 5 -o "$TPL.part" https://raw.githubusercontent.com/vllm-project/vllm/v0.32.0/examples/tool_chat_template_gemma4.jinja && mv "$TPL.part" "$TPL"; } ) 9> "$W/.template.lock"
                   fi
                   ARGS=(--enable-auto-tool-choice --tool-call-parser gemma4 --reasoning-parser gemma4 --chat-template "$TPL" --language-model-only) ;;
  beam-1.0) SERVED=reflection/Beam-1.0-501B-A23B-NVFP4
            # The engine supports this model from 0.33.0 on (its model class and both parsers are absent from 0.32.0), on four
            # data-centre Blackwell GPUs or eight Hopper GPUs; Hopper runs the quantized experts through the Marlin backend, and
            # the first start tunes kernels for about ten minutes (the engine's published recipe, read 2026-11-19). NOT YET RUN.
            ENGINE=0.34.0; ENVX=(VLLM_ENGINE_READY_TIMEOUT_S=3600)
            ARGS=(--tensor-parallel-size "${TP:-4}" --max-num-seqs 64 --reasoning-parser beam --tool-call-parser beam --enable-auto-tool-choice
                  --kv-cache-dtype fp8)
            if nvidia-smi --query-gpu=name --format=csv,noheader 2>/dev/null | grep -Eq "H100|H200"; then ARGS+=(--moe-backend marlin); fi ;;
  *) echo "unknown model $M"; exit 2 ;;
esac

VLLM=$(command -v vllm || true)
if [ -n "$VLLM" ] && [ "$ENGINE" != 0.32.0 ]; then VLLM=""; fi           # the image's own engine is 0.32.0
if [ -z "$VLLM" ]; then
  VENV=$W/vllm-venv; [ "$ENGINE" = 0.32.0 ] || VENV=$W/vllm-venv-$ENGINE
  (                                    # several servers may start at once: only one installs, the others wait for it
    flock 9
    if [ ! -x "$VENV/bin/vllm" ]; then
      uv venv -q -p 3.12 "$VENV"
      uv pip install -q -p "$VENV/bin/python" "vllm==$ENGINE" --torch-backend=auto
    fi
  ) 9> "$W/.vllm-install.lock"
  VLLM="$VENV/bin/vllm"
fi

stop_server
start() {
  nohup setsid env ${ENVX[@]+"${ENVX[@]}"} "$VLLM" serve "$W/models/$M" --served-model-name "$SERVED" --port "$PORT" --max-model-len 65536 \
    --gpu-memory-utilization 0.92 --generation-config auto "${ARGS[@]}" "$@" > "logs/vllm-$M-$PORT.log" 2>&1 &
  echo "$! $(started $!)" > $PIDF
}
start --no-async-scheduling
sleep 20
if ! kill -0 "$(cut -d" " -f1 $PIDF)" 2>/dev/null && grep -q -i "unrecognized arguments\|no such option" "logs/vllm-$M-$PORT.log"; then
  echo "retrying without --no-async-scheduling"; start
fi
for i in $(seq 1 "${START_TRIES:-240}"); do
  if curl -sf http://127.0.0.1:$PORT/v1/models >/dev/null; then echo "server up for $M after $((i * 10)) s"; exit 0; fi
  if ! kill -0 "$(cut -d" " -f1 $PIDF)" 2>/dev/null; then echo "server died"; tail -40 "logs/vllm-$M-$PORT.log"; exit 1; fi
  sleep 10
done
echo "server did not come up in $(( ${START_TRIES:-240} / 6 )) min"; tail -40 "logs/vllm-$M-$PORT.log"; exit 1
