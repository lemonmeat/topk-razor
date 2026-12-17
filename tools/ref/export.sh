#!/bin/bash
# usage: export.sh NAME   (inside run7) -> runs/NAME/NAME.csv
set -e
source ~/ece462/profile
D=~/ece462/claude_sim/runs/$1
cd $D/out
ARGS=()
for i in $(seq 0 15); do
  ARGS+=(-signal "\\S\\<$i\\> " -signal "\\net1\\<$i\\> " -signal "\\net2\\<$i\\> " -signal "\\A\\<$i\\> " -signal "\\B\\<$i\\> ")
done
ARGS+=(-signal "\\Co\\<15\\> " -signal "net5" -signal "Ci" -signal "\\V0:p " -signal "\\V2:p ")
simvisdbutil $1.trn -csv -output $D/$1.csv -overwrite -nocopyright -logfile $D/export.log "${ARGS[@]}" > /dev/null
head -1 $D/$1.csv | tr ',' '\n' | wc -l
wc -l < $D/$1.csv
