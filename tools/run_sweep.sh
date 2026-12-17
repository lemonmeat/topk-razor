#!/bin/bash
# Submit an isolated Slurm array; usage: tools/run_sweep.sh smoke|delay|energy|scalars|razor|recovery [max-running] [sbatch options...]
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
if [[ -n ${TOPK_CONFIG:-} ]]; then source "$TOPK_CONFIG"; fi
WHAT=${1:?usage: run_sweep.sh smoke|delay|energy|scalars|razor|recovery [max-running] [sbatch options...]}
JOBS=${2:-4}
shift "$(( $# >= 2 ? 2 : 1 ))"
[[ $JOBS =~ ^[1-9][0-9]*$ ]] || { echo 'max-running must be positive' >&2; exit 2; }
case $WHAT in
  smoke) SCRIPT=smoke; DEFAULT_VDDS=1.00 ;;
  delay) SCRIPT=delay_table ;;
  energy) SCRIPT=energy_adder ;;
  scalars) SCRIPT=scalars ;;
  razor) SCRIPT=razor_func ;;
  recovery) SCRIPT=recovery; DEFAULT_VDDS=1.00 ;;
  *) echo "unknown sweep: $WHAT" >&2; exit 2 ;;
esac
: "${CADENCE_PROFILE:?Set CADENCE_PROFILE to a readable shell environment script}"
: "${GPDK045_MODEL:?Set GPDK045_MODEL to the gpdk045 Spectre model file}"
[[ -r $CADENCE_PROFILE && -r $GPDK045_MODEL ]] || { echo 'profile/model is not readable' >&2; exit 2; }
CADENCE_PROFILE=$(realpath "$CADENCE_PROFILE")
GPDK045_MODEL=$(realpath "$GPDK045_MODEL")
case ${PART:-all} in dff|razor|buf|all) ;; *) echo "Invalid PART" >&2; exit 2 ;; esac
NADD=${NADD:-100}
[[ $NADD =~ ^[1-9][0-9]*$ ]] || { echo 'NADD must be positive' >&2; exit 2; }
read -r -a VOLTAGES <<< "${VDDS:-${DEFAULT_VDDS:-0.60 0.65 0.70 0.75 0.80 0.85 0.90 0.95 1.00 1.05 1.10}}"
python3 -c 'import sys; v=list(map(float,sys.argv[1:])); assert v and all(0 < x < 2 for x in v) and len({"%.3f" % x for x in v}) == len(v)' "${VOLTAGES[@]}"
mkdir -p "${TOPK_RUNS:-$ROOT/runs}"
RUNS=$(cd "${TOPK_RUNS:-$ROOT/runs}" && pwd)
if [[ $RUNS =~ [[:space:]] ]]; then
  echo 'Cadence requires a run directory without whitespace; set TOPK_RUNS to a shared home/scratch path without spaces.' >&2
  exit 2
fi
RUN=$(mktemp -d "$RUNS/${WHAT}-$(date +%Y%m%d-%H%M%S)-XXXXXX")
mkdir -p "$RUN/src/netlists" "$RUN/data" "$RUN/logs"
cp -R tools ocean model "$RUN/src/"
cp -R netlists/cells "$RUN/src/netlists/"
printf '%s\n' "${VOLTAGES[@]}" > "$RUN/vdds.txt"
# Capture explicit configuration: run7 does not reliably inherit the host environment.
for name in CADENCE_PROFILE GPDK045_MODEL GPDK045_SECTION TOPK_CONTAINER QUICK NADD PART; do
  printf 'export %s=%q\n' "$name" "${!name-}" >> "$RUN/job.env"
done
printf '%s\n' "$SCRIPT" > "$RUN/script.txt"
GEN=(--nprot "${NPROT:-17}" --npen "${NPEN:-2}")
[[ -z ${RAZOR_FILE:-} ]] || GEN+=(--razor-file "$(realpath "$RAZOR_FILE")")
[[ -z ${RAZOR_SUBCKT:-} ]] || GEN+=(--razor-subckt "$RAZOR_SUBCKT")
[[ -z ${RAZOR_PINS:-} ]] || GEN+=(--razor-pins "$RAZOR_PINS")
# Copy a custom cell into the snapshot too. Its includes must remain accessible to compute nodes.
if [[ -n ${RAZOR_FILE:-} ]]; then
  cp "$RAZOR_FILE" "$RUN/src/netlists/cells/custom_razor.scs"
  GEN+=(--razor-file "$RUN/src/netlists/cells/custom_razor.scs")
fi
BENCHES=()
[[ $WHAT != recovery ]] || BENCHES=(recovery)
python3 "$RUN/src/tools/gen_netlists.py" "${BENCHES[@]}" --nadd "$NADD" "${GEN[@]}" > "$RUN/logs/generate.log"
printf 'Run directory: %s\n' "$RUN"
JOB_ID=$(sbatch --parsable --job-name="topk-$WHAT" --nodes=1 --ntasks=1 --cpus-per-task=1 \
  --mem=4G --time=02:00:00 --array="0-$((${#VOLTAGES[@]}-1))%$JOBS" \
  --chdir="$RUN/src" --output="$RUN/logs/%A_%a.log" "$@" "$RUN/src/tools/slurm_job.sh" "$RUN")
printf '%s\n' "$JOB_ID" | tee "$RUN/jobid.txt"
