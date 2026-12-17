#!/bin/bash
# From your laptop: sync the repo to adroit, regenerate netlists there, run an OCEAN script on adroit-vis (run7).
# usage: tools/remote.sh ocean/smoke.ocn [env assignments...]     e.g. VDD_ONLY=0.8 tools/remote.sh ocean/delay_table.ocn
# GENARGS="--razor-file ..." passes options to tools/gen_netlists.py; GENWHICH selects benches.
set -e
cd "$(dirname "$0")/.."
HOST=${TOPK_HOST:-adroit}
RDIR=${TOPK_RDIR:-topk-razor}
rsync -a --delete --exclude .git --exclude simulation --exclude figures --exclude __pycache__ ./ $HOST:$RDIR/
ENVS=""
for v in VDD_ONLY OUT_CSV NADD QUICK; do [ -n "${!v}" ] && ENVS="$ENVS $v=${!v}"; done
ssh $HOST "cd $RDIR && python3 tools/gen_netlists.py $GENARGS $GENWHICH && ssh adroit-vis 'cd $PWD/$RDIR 2>/dev/null; cd ~/$RDIR && env $ENVS run7 bash tools/ocean_run.sh $1'"
rsync -a $HOST:$RDIR/data/ data/
