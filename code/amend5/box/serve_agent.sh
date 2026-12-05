#!/usr/bin/env bash
# The dispatcher invokes this on a rented instance after its inputs have been checked.
set -euo pipefail
box=$(cd "$(dirname "$0")" && pwd)
if [[ "$1" == stop ]]; then exec bash "$box/serve_writer.sh" stop; fi
# The dispatcher treats a cached model as ready when its marker exists.
# Recheck that marker, file sizes and recorded Git blob IDs when reusing the writers' disk.
models=${WORK:-/workspace}/models
[[ -f "$models/$1/.verified" ]] || { echo "missing verified model $1"; exit 1; }
python3 -B "$box/fetch_models.py" "$1" --dir "$models"
if [[ "$1" == qwen3-235b-a22b-instruct-2507 ]]; then
  # This limit includes startup and a tool-call smoke check. Either failure ends the scale stage.
  if timeout 900 bash -c 'bash "$1/serve_writer.sh" "$2" && python3 "$1/check_scale.py"' _ "$box" "$1"; then
    exit 0
  fi
  bash "$box/serve_writer.sh" stop
  exit 1
fi
exec bash "$box/serve_writer.sh" "$1"

