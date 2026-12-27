#!/usr/bin/env bash
# Start (or stop) the vLLM OpenAI-compatible server for one model on port 8000 and wait until it answers.
# Amendment 3: the frozen box/serve.sh of the main study and the extension, byte for byte, with two added cases for the dense models
# (flags as for the same developer's model in the main study).
# Usage: box/serve.sh MODEL | box/serve.sh stop
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
W=${WORK:-/workspace}
mkdir -p logs

stop_server() {
  if [ -f logs/vllm.pid ]; then
    local pid; pid=$(cat logs/vllm.pid)
    kill "$pid" 2>/dev/null || true
    for _ in $(seq 1 60); do kill -0 "$pid" 2>/dev/null || break; sleep 2; done
    kill -9 "$pid" 2>/dev/null || true
    rm -f logs/vllm.pid
  fi
}
if [ "${1:-}" = "stop" ]; then stop_server; exit 0; fi

M=$1
VLLM=$(command -v vllm || true)
if [ -z "$VLLM" ]; then
  if [ ! -x "$W/vllm-venv/bin/vllm" ]; then
    uv venv -q -p 3.12 "$W/vllm-venv"
    uv pip install -q -p "$W/vllm-venv/bin/python" vllm==0.32.0 --torch-backend=auto
  fi
  VLLM="$W/vllm-venv/bin/vllm"
fi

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
                     curl -sSL --retry 5 -o "$TPL" https://raw.githubusercontent.com/vllm-project/vllm/v0.32.0/examples/tool_chat_template_gemma4.jinja
                   fi
                   ARGS=(--enable-auto-tool-choice --tool-call-parser gemma4 --reasoning-parser gemma4 --chat-template "$TPL" --language-model-only) ;;
  qwen3.6-27b) SERVED=Qwen/Qwen3.6-27B-FP8; ENVX=(VLLM_USE_DEEP_GEMM=0)
               ARGS=(--enable-auto-tool-choice --tool-call-parser qwen3_coder --reasoning-parser qwen3 --language-model-only) ;;
  gemma-4-31b) SERVED=google/gemma-4-31B-it
                   TPL=$(ls /vllm-workspace/examples/tool_chat_template_gemma4.jinja 2>/dev/null || find /usr /opt /vllm-workspace -name tool_chat_template_gemma4.jinja 2>/dev/null | head -1 || true)
                   if [ -z "$TPL" ]; then
                     TPL=$W/tool_chat_template_gemma4.jinja
                     curl -sSL --retry 5 -o "$TPL" https://raw.githubusercontent.com/vllm-project/vllm/v0.32.0/examples/tool_chat_template_gemma4.jinja
                   fi
                   ARGS=(--enable-auto-tool-choice --tool-call-parser gemma4 --reasoning-parser gemma4 --chat-template "$TPL" --language-model-only) ;;
  *) echo "unknown model $M"; exit 2 ;;
esac

stop_server
start() {
  nohup setsid env ${ENVX[@]+"${ENVX[@]}"} "$VLLM" serve "$W/models/$M" --served-model-name "$SERVED" --port 8000 --max-model-len 65536 \
    --gpu-memory-utilization 0.92 --generation-config auto "${ARGS[@]}" "$@" > "logs/vllm-$M.log" 2>&1 &
  echo $! > logs/vllm.pid
}
start --no-async-scheduling
sleep 20
if ! kill -0 "$(cat logs/vllm.pid)" 2>/dev/null && grep -q -i "unrecognized arguments\|no such option" "logs/vllm-$M.log"; then
  echo "retrying without --no-async-scheduling"; start
fi
for i in $(seq 1 240); do
  if curl -sf http://127.0.0.1:8000/v1/models >/dev/null; then echo "server up for $M after $((i * 10)) s"; exit 0; fi
  if ! kill -0 "$(cat logs/vllm.pid)" 2>/dev/null; then echo "server died"; tail -40 "logs/vllm-$M.log"; exit 1; fi
  sleep 10
done
echo "server did not come up in 40 min"; tail -40 "logs/vllm-$M.log"; exit 1
