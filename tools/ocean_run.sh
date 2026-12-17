#!/bin/bash
# Run inside the configured container; normally invoked by slurm_job.sh.
set -eo pipefail
: "${CADENCE_PROFILE:?Set CADENCE_PROFILE}"
source "$CADENCE_PROFILE"
export TOPK_ROOT=${TOPK_ROOT:-$(cd "$(dirname "$0")/.." && pwd)}
export TOPK_DATA=${TOPK_DATA:-$TOPK_ROOT/data}
export TOPK_SIM=${TOPK_SIM:-$TOPK_ROOT/simulation}
export GPDK045_SECTION=${GPDK045_SECTION:-tt}
: "${GPDK045_MODEL:?Set GPDK045_MODEL}"
[[ -r $GPDK045_MODEL ]] || { echo "Cannot read model: $GPDK045_MODEL" >&2; exit 2; }
cd "$TOPK_ROOT"
mkdir -p "$TOPK_DATA" "$TOPK_SIM"
ocean -nograph -restore "${1:?OCEAN script required}" < /dev/null 2>&1 | tee "$TOPK_SIM/ocean.log"
# OCEAN can exit zero after a load/parse error before topkMain is reached.
grep -qx "TOPK SUCCESS" "$TOPK_SIM/ocean.log" || { echo "OCEAN did not report success" >&2; exit 1; }
