"""End to end: streams -> replays -> min EDP per k -> figures/edp_vs_k.png.
Usage: python model/run.py [k ...]   (default k = 0 2 4 8 16)"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import edp
import replay
from streams import STREAMS

ROOT = Path(__file__).resolve().parent.parent
COLORS = {"uniform": "#257de0", "signed": "#f47230"}


def main():
    ks = sorted({0, *(int(a) for a in sys.argv[1:])} if len(sys.argv) > 1 else {0, 2, 4, 8, 16})
    g = replay.Grid()
    res = {}
    for name, gen in STREAMS.items():
        code, toggle = replay.events(*gen())
        for npen in (None, 5):
            res[name, npen] = edp.evaluate(g, code, toggle, name, ks, npen)

    print(f"{'stream':8} {'N_pen':>6} {'k':>3} {'V_min':>6} {'V_opt':>6} {'P_err':>9} {'N_pen':>5} "
          f"{'bufs':>5} {'E_avg fJ':>9} {'EDP fJ*ns':>10} {'norm':>6}")
    for (name, npen), rows in res.items():
        base = rows[0]["edp"]
        for r in rows:
            print(f"{name:8} {npen or 'T_d':>6} {r['k']:3d} {r['v_min']:6.3f} {r['vdd']:6.3f} {r['p_err']:9.2e} "
                  f"{r['n_pen']:5.0f} {r['nbuf']:5.0f} {r['e_avg']:9.1f} {r['edp']:10.1f} {r['edp'] / base:6.3f}")

    fig, (top, bot) = plt.subplots(2, 1, sharex=True, figsize=(6, 6), height_ratios=[2, 1])
    for (name, npen), rows in res.items():
        style = dict(color=COLORS[name], ls="-" if npen is None else "--", marker="o", ms=5, lw=1.5)
        label = name + ("" if npen is None else ", N_pen = 5")
        top.plot(ks, [r["edp"] / rows[0]["edp"] for r in rows], label=label, **style)
        bot.plot(ks, [r["vdd"] for r in rows], **style)
    top.set_ylabel("min EDP / EDP at k = 0")
    top.legend(frameon=False)
    bot.set_ylabel("optimal VDD (V)")
    bot.set_xlabel("k (protected sum bits, plus carry-out)")
    bot.set_xticks(ks)
    for ax in (top, bot):
        ax.grid(color="0.9")
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    (ROOT / "figures").mkdir(exist_ok=True)
    fig.savefig(ROOT / "figures" / "edp_vs_k.png", dpi=150)
    print("wrote figures/edp_vs_k.png")


if __name__ == "__main__":
    main()
