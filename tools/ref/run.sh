#!/bin/bash
# usage: run.sh NAME VDD input|worst STOP_NS PERIOD_NS [mode] [speed]
# runs inside run7 (RHEL7 container) on adroit-vis
set -e
NAME=$1; VDD=$2; KIND=$3; STOP=$4; PER=$5; MODE=${6:-s}; SPEED=${7:-2}
source ~/ece462/profile
W=~/ece462/claude_sim
D=$W/runs/$NAME
rm -rf $D; mkdir -p $D
cd $D
python3 $W/vecs.py $KIND $VDD $D/$NAME.vec
python3 $W/gen.py --vdd $VDD --vec $D/$NAME.vec --stop $STOP --period $PER --out $D/$NAME.scs --mode $MODE --speed $SPEED $GENARGS
ultrasim $NAME.scs -outdir out > run.out 2>&1 || { tail -40 run.out; exit 1; }
grep -i "completed successfully" run.out
