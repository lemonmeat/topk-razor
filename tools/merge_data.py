"""Merge shard CSVs into the files the model reads.

  data/delay_table_<vdd>.csv      -> data/delay_table.csv (header once, sorted by vdd)
  data/scalars_{cells,razor,energy}[_<vdd>].csv and data/scalars_manual.csv -> data/scalars.csv
For a (vdd, name) pair seen in several files the later file wins (manual last), so hand values can override.
"""
import argparse
import csv
import glob
import sys
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--data-dir", type=Path, default=Path(__file__).resolve().parent.parent / "data")
args = parser.parse_args()
DATA = args.data_dir
DELAY_HDR = ["vdd", "origin_j", "edge", "background", "bit_i", "t_first_ns", "t_last_ns", "final_ok"]


def merge_delay():
    files = sorted(glob.glob(str(DATA / "delay_table_*.csv")))
    if not files:
        print("no delay shards (data/delay_table_<vdd>.csv) found")
        return
    rows = []
    for f in files:
        with open(f, newline="") as fh:
            rows += list(csv.DictReader(fh))
    rows.sort(key=lambda r: (float(r["vdd"]), int(r["origin_j"]), r["edge"], int(r["background"]), int(r["bit_i"])))
    with open(DATA / "delay_table.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=DELAY_HDR)
        w.writeheader()
        w.writerows(rows)
    print(f"delay_table.csv: {len(rows)} rows from {len(files)} shards")


def merge_scalars():
    order = ["cells", "razor", "energy"]
    files = []
    for k in order:
        files += sorted(glob.glob(str(DATA / f"scalars_{k}.csv"))) + sorted(glob.glob(str(DATA / f"scalars_{k}_*.csv")))
    if (DATA / "scalars_manual.csv").exists():
        files.append(str(DATA / "scalars_manual.csv"))
    if not files:
        print("no scalar files found")
        return
    d = {}
    for f in files:
        with open(f, newline="") as fh:
            for r in csv.DictReader(fh):
                d[(float(r["vdd"]), r["name"])] = (r["value"], r["unit"])
    with open(DATA / "scalars.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["vdd", "name", "value", "unit"])
        for (v, n), (val, u) in sorted(d.items(), key=lambda kv: (kv[0][1], kv[0][0])):
            w.writerow([f"{v:g}", n, val, u])
    print(f"scalars.csv: {len(d)} rows from {len(files)} files")


if __name__ == "__main__":
    merge_delay()
    merge_scalars()
    sys.exit(0)
