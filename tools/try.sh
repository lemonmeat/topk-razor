#!/bin/bash
# Dev loop: sync, regenerate netlists, run one OCEAN script, print the filtered log.  usage: tools/try.sh ocean/x.ocn [bench ...]
cd "$(dirname "$0")/.."
S=$1; shift
rsync -a --exclude .git --exclude simulation --exclude figures --exclude __pycache__ ./ adroit:topk-razor/ || exit 1
E=""; for v in VDD_ONLY QUICK NADD; do [ -n "${!v}" ] && E="$E export $v=${!v};"; done
ssh adroit "cd topk-razor && echo '$E' > .topk_env && python3 tools/gen_netlists.py $* >/dev/null && ssh adroit-vis 'cd topk-razor && timeout ${TIMEOUT:-600} run7 bash tools/ocean_run.sh $S' 2>&1" \
  | grep -v '^Loading\|OS\|COPYRIGHT\|UNIX\|Reproduced\|proprietary\|as authorized\|RESTRICTED\|set forth\|^$\|squashfuse\|Timeouts can\|fatal X IO\|IO Error 11\|SIGABRT\|Local time\|amap\|Schematics for nets'
