#!/bin/bash
# Run an OCEAN script once per VDD in parallel (shards), on adroit-vis, then merge the CSVs.
# usage (on adroit-vis, repo root):  tools/run_sweep.sh delay|energy|scalars|razor [jobs]
# Outputs: data/*_<vdd>.csv shards, logs/<script>_<vdd>.log, merged data/delay_table.csv and data/scalars.csv.
set -e
cd "$(dirname "$0")/.."
WHAT=$1; JOBS=${2:-4}
case $WHAT in
  delay)   SCRIPT=ocean/delay_table.ocn ;;
  energy)  SCRIPT=ocean/energy_adder.ocn ;;
  scalars) SCRIPT=ocean/scalars.ocn ;;
  razor)   SCRIPT=ocean/razor_func.ocn ;;
  *) echo "usage: $0 delay|energy|scalars|razor [jobs]"; exit 1 ;;
esac
VDDS=${VDDS:-"0.60 0.65 0.70 0.75 0.80 0.85 0.90 0.95 1.00 1.05 1.10"}
rm -f .topk_env
mkdir -p logs
python3 tools/gen_netlists.py $GENARGS $GENWHICH > /dev/null
one() {
  v=$1; log=logs/$(basename $SCRIPT .ocn)_$v.log
  echo "start vdd=$v"; run7 env VDD_ONLY=$v QUICK=$QUICK NADD=$NADD bash tools/ocean_run.sh $SCRIPT > $log 2>&1 || echo "FAILED vdd=$v (see $log)"
  echo "done vdd=$v"
}
export -f one; export SCRIPT QUICK NADD
printf '%s\n' $VDDS | xargs -P $JOBS -I{} bash -c 'one {}'
python3 tools/merge_data.py
