"""Collect completed Slurm runs into a NEW directory, then merge their CSV shards.
Usage: python3 tools/collect_run.py --output DIRECTORY RUN [RUN ...]
No partial runs or duplicate shard names are accepted.
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--output', required=True, type=Path)
p.add_argument('runs', nargs='+', type=Path)
a = p.parse_args()
files = {}
for run in a.runs:
    voltages = (run / 'vdds.txt').read_text().splitlines()
    for task in range(len(voltages)):
        if not (run / 'logs' / f'{task}.ok').is_file():
            p.error(f'{run}: task {task} did not complete successfully')
    for src in (run / 'data').glob('*.csv'):
        if src.name in files:
            p.error(f'duplicate shard {src.name}; collect one run per measurement type')
        files[src.name] = src
if not files:
    p.error('no CSV shards found (smoke runs only produce logs)')
# Never overwrite existing data or silently mix in older shards.
a.output.mkdir(parents=True, exist_ok=False)
for name, src in files.items():
    shutil.copy2(src, a.output / name)
subprocess.run([sys.executable, str(Path(__file__).with_name('merge_data.py')),
                '--data-dir', str(a.output)], check=True)
