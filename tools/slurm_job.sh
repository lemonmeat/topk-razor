#!/bin/bash
# Internal array worker. All paths are on a filesystem shared with compute nodes.
set -euo pipefail
RUN=${1:?run directory required}
source "$RUN/job.env"
export TOPK_ROOT="$RUN/src"
export TOPK_DATA="$RUN/data"
export TOPK_SIM="$RUN/simulation/${SLURM_ARRAY_TASK_ID:?}"
VDD_ONLY=$(sed -n "$((SLURM_ARRAY_TASK_ID+1))p" "$RUN/vdds.txt")
SCRIPT=$(cat "$RUN/script.txt")
# Feed a quoted script through stdin: the site run7 wrapper expands its argv
# without quotes, so passing paths or environment assignments in argv loses spaces.
COMMAND="$RUN/logs/container-$SLURM_ARRAY_TASK_ID.sh"
: > "$COMMAND"
for name in TOPK_ROOT TOPK_DATA TOPK_SIM CADENCE_PROFILE GPDK045_MODEL GPDK045_SECTION VDD_ONLY QUICK NADD PART; do
  printf 'export %s=%q\n' "$name" "${!name-}" >> "$COMMAND"
done
printf 'exec bash %q %q\n' "$TOPK_ROOT/tools/ocean_run.sh" "ocean/$SCRIPT.ocn" >> "$COMMAND"
printf 'host=%s job=%s task=%s vdd=%s start=%s\n' "$(hostname)" "$SLURM_ARRAY_JOB_ID" "$SLURM_ARRAY_TASK_ID" "$VDD_ONLY" "$(date -Is)"
if [[ ${TOPK_CONTAINER:-run7} == none ]]; then
  bash -s < "$COMMAND"
else
  "${TOPK_CONTAINER:-run7}" bash -s < "$COMMAND"
fi
printf 'completed=%s\n' "$(date -Is)"
touch "$RUN/logs/$SLURM_ARRAY_TASK_ID.ok"
