#!/usr/bin/env bash
# Amendment 2: start (or stop) the vLLM server for one of the two added models, with the main study's serving flags and each
# model's documented tool-calling flags (copy of the frozen box/serve.sh; only the model cases differ).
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
  ministral-3-14b) SERVED=mistralai/Ministral-3-14B-Instruct-2512
                   ARGS=(--tokenizer-mode mistral --config-format mistral --load-format mistral --enable-auto-tool-choice --tool-call-parser mistral) ;;
  phi-4-mini) SERVED=microsoft/Phi-4-mini-instruct
              TPL=$(ls /vllm-workspace/examples/tool_chat_template_phi4_mini.jinja 2>/dev/null || find /usr /opt /vllm-workspace -name tool_chat_template_phi4_mini.jinja 2>/dev/null | head -1 || true)
              if [ -z "$TPL" ]; then
                TPL=$W/tool_chat_template_phi4_mini.jinja
                curl -sSL --retry 5 -o "$TPL" https://raw.githubusercontent.com/vllm-project/vllm/v0.32.0/examples/tool_chat_template_phi4_mini.jinja
              fi
              ARGS=(--enable-auto-tool-choice --tool-call-parser phi4_mini_json --chat-template "$TPL") ;;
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
