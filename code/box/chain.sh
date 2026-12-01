#!/usr/bin/env bash
# Started during stage 1 at the user's request (no idle rental time): wait for stage 1, gate each model on its dry run, then run
# stage 2 for the models that pass. The freeze manifest is checked by stage2.sh before any main run.
set -uo pipefail
cd /workspace/v3
until [ -f box-out/STAGE1-DONE ]; do sleep 10; done
OK=""
for M in gpt-oss-120b qwen3.6-35b-a3b gemma-4-26b-a4b; do
  if [ -f "box-out/dev-runs-$M.jsonl" ] && python3 box/gate.py "box-out/dev-runs-$M.jsonl" > "box-out/gate-$M.txt" 2>&1; then OK="$OK $M"; fi
done
echo "models passing the dry-run gate:$OK" > box-out/gate-summary.txt
date -u +%FT%TZ >> box-out/gate-summary.txt
if [ -n "$OK" ]; then MODELS="${OK# }" bash box/stage2.sh > logs/stage2.log 2>&1; fi
