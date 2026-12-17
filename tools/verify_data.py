"""Sanity-check data/delay_table.csv and data/scalars.csv before running the model. Exit 1 on errors.

Checks: schema, every (vdd, j, edge, background, bit) present, t_first <= t_last, share of failed outputs per VDD,
t_last of the slowest output non-increasing in VDD, required scalar names present at every VDD with plausible values.
"""
import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--data-dir", type=Path, default=Path(__file__).resolve().parent.parent / "data")
parser.add_argument("--characterization-only", action="store_true", help="allow missing recovery energy scalars")
args = parser.parse_args()
DATA = args.data_dir
REQUIRED = {  # name: (unit, min, max)
    "t_setup": ("ns", 0, 2), "t_setup_razor": ("ns", 0, 2), "t_setup_shadow": ("ns", -1, 2),
    "t_hold_shadow": ("ns", -1, 2), "t_detect": ("ns", 0, 5), "e_reg": ("fJ", 0, 100),
    "e_razor_switch": ("fJ", 0, 200), "e_razor_hold": ("fJ", 0, 200), "e_recovery_logic": ("fJ", 0, 200),
    "buf_delay": ("ns", 0, 1), "buf_energy": ("fJ", 0, 50), "e_rec": ("fJ", 0, 1e5),
    "e_add_uniform": ("fJ", 0, 2000), "e_add_signed": ("fJ", 0, 2000),
}
errs, warns = [], []


def check_delay():
    with open(DATA / "delay_table.csv", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        errs.append("delay_table.csv has no rows")
        return set()
    vdds = sorted({float(r["vdd"]) for r in rows})
    seen = defaultdict(set)
    worst = defaultdict(float)
    nfail = defaultdict(int)
    ntot = defaultdict(int)
    for r in rows:
        v, j, i = float(r["vdd"]), int(r["origin_j"]), int(r["bit_i"])
        seen[v].add((j, r["edge"], int(r["background"]), i))
        ntot[v] += 1
        if r["t_last_ns"] != "nan":
            tf, tl = float(r["t_first_ns"]), float(r["t_last_ns"])
            if tf > tl + 1e-6:
                errs.append(f"t_first > t_last at {r}")
            if int(r["final_ok"]) and tl > worst[v]:
                worst[v] = tl
        if not int(r["final_ok"]):
            nfail[v] += 1
    exp = {(j, e, b, i) for j in range(-1, 16) for e in ("rise", "fall") for b in range(5) for i in range(max(j, 0), 17)}
    for v in vdds:
        miss = exp - seen[v]
        if miss:
            errs.append(f"vdd={v:g}: {len(miss)} of {len(exp)} table entries missing")
        print(f"vdd={v:5.3f}  rows={ntot[v]:5d}  failed outputs={nfail[v]:5d}  slowest settled output={worst[v]:7.3f} ns")
    ws = [worst[v] for v in vdds]
    if any(b > a * 1.05 for a, b in zip(ws, ws[1:])):
        warns.append("slowest output delay is not decreasing with VDD (check shards / simulator settings)")
    return set(vdds)


def check_scalars(vdds):
    p = DATA / "scalars.csv"
    with open(p, newline="") as f:
        rows = list(csv.DictReader(f))
    have = defaultdict(dict)
    for r in rows:
        have[r["name"]][float(r["vdd"])] = (float(r["value"]), r["unit"])
    for n, (unit, lo, hi) in REQUIRED.items():
        if n not in have:
            (warns if args.characterization_only and n in ("e_rec", "e_recovery_logic") else errs).append(f"scalar {n} missing" + (" (needs the recovery generator)" if n in ("e_rec", "e_recovery_logic") else ""))
            continue
        for v in vdds:
            if v not in have[n]:
                errs.append(f"scalar {n} missing at vdd={v:g}")
                continue
            val, u = have[n][v]
            if u != unit:
                errs.append(f"scalar {n} unit {u} != {unit}")
            if not lo <= val <= hi:
                warns.append(f"scalar {n} at vdd={v:g} = {val:g} {u} outside plausible [{lo}, {hi}]")


def main():
    if not (DATA / "delay_table.csv").exists():
        errs.append("delay_table.csv missing")
    vdds = check_delay() if (DATA / "delay_table.csv").exists() else set()
    if (DATA / "scalars.csv").exists():
        check_scalars(vdds)
    else:
        errs.append("scalars.csv missing")
    for w in warns:
        print("WARN ", w)
    for e in errs[:40]:
        print("ERROR", e)
    print(f"{len(errs)} errors, {len(warns)} warnings")
    sys.exit(1 if errs else 0)


if __name__ == "__main__":
    main()
