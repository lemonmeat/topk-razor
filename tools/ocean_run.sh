#!/bin/bash
# Runs inside run7 on adroit-vis: tools/ocean_run.sh ocean/<script>.ocn   (repo root = cwd or $TOPK_ROOT)
set -e
source ~/ece462/profile
export TOPK_ROOT=${TOPK_ROOT:-$PWD}
cd "$TOPK_ROOT"
[ -f .topk_env ] && source ./.topk_env     # VDD_ONLY=.. QUICK=.. NADD=.. written by tools/try.sh / run_sweep.py
export GPDK045_MODEL=${GPDK045_MODEL:-/home/nverma/Public/cadence_23.1/gpdk045_v_6_0/models/spectre/gpdk045.scs}
export GPDK045_SECTION=${GPDK045_SECTION:-tt}
exec ocean -nograph -restore "$1" < /dev/null
