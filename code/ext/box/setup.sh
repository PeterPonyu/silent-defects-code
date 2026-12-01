#!/usr/bin/env bash
# Box setup, run from the capsule root (v3/). uv from a pinned, checksummed release; one venv per lock file in box/locks
# (never the system pip); a tools venv for the model downloads. Idempotent: existing venvs are kept.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
W=${WORK:-/workspace}
mkdir -p "$W/bin" "$W/uv-cache" logs box-out
export UV_CACHE_DIR="$W/uv-cache" UV_PYTHON_INSTALL_DIR="$W/uv-python" PATH="$W/bin:$PATH"

if ! command -v uv >/dev/null || [ "$(uv --version | awk '{print $2}')" != "0.11.3" ]; then
  curl -sSL --retry 5 -o "$W/uv.tgz" https://github.com/astral-sh/uv/releases/download/0.11.3/uv-x86_64-unknown-linux-gnu.tar.gz
  echo "$(awk '{print $1}' box/uv-0.11.3.sha256)  $W/uv.tgz" | sha256sum -c -
  tar -xzf "$W/uv.tgz" -C "$W"
  cp "$W/uv-x86_64-unknown-linux-gnu/uv" "$W/uv-x86_64-unknown-linux-gnu/uvx" "$W/bin/"
fi
uv --version

while read -r env py; do
  if [ -x "s1/envs/$env/bin/python" ] && [ -f "s1/envs/$env/.ok" ]; then continue; fi
  echo "== $env (Python $py)"
  uv venv -q --clear -p "$py" "s1/envs/$env"
  uv pip install -q -p "s1/envs/$env/bin/python" -r "box/locks/$env.txt"
  uv pip freeze -p "s1/envs/$env/bin/python" > "s1/envs/$env/freeze-box.txt"
  if diff <(grep -v '^#' "box/locks/$env.txt" | sort) <(sort "s1/envs/$env/freeze-box.txt") >/dev/null; then
    touch "s1/envs/$env/.ok"
  else
    echo "LOCK MISMATCH in $env"; diff <(grep -v '^#' "box/locks/$env.txt" | sort) <(sort "s1/envs/$env/freeze-box.txt") || true; exit 1
  fi
done < box/locks/pythons.txt

if [ ! -x "$W/tools/bin/python" ]; then
  uv venv -q -p 3.12 "$W/tools"
  uv pip install -q -p "$W/tools/bin/python" --exclude-newer 2026-11-01 huggingface_hub==2.4.0
fi
echo "setup done"
