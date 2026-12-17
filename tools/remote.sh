#!/bin/bash
# Sync source to any SSH host/path, then submit a Slurm job. Never deletes remote files.
# Configure TOPK_HOST, TOPK_RDIR and remote TOPK_CONFIG; remaining args go to run_sweep.sh.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
: "${TOPK_HOST:=adroit}"
: "${TOPK_RDIR:?Set TOPK_RDIR to an absolute remote repository directory}"
: "${TOPK_CONFIG:?Set TOPK_CONFIG to an absolute remote configuration file}"
printf -v DEST '%q' "$TOPK_RDIR"
ssh "$TOPK_HOST" "mkdir -p $DEST"
rsync -a --exclude .git --exclude simulation --exclude runs --exclude figures --exclude __pycache__ --exclude netlists/tb --exclude data --exclude logs "$ROOT/" "$TOPK_HOST:$TOPK_RDIR/"
printf -v CONFIG '%q' "$TOPK_CONFIG"
printf -v ARGS ' %q' "${@:-smoke}"
ssh "$TOPK_HOST" "cd $DEST && TOPK_CONFIG=$CONFIG bash tools/run_sweep.sh$ARGS"
