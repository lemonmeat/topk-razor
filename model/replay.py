"""Load the Spectre CSVs, interpolate them over VDD, extract per-addition events, count replays."""
import csv
import os
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent.parent / "data"
T = 5.0                    # ns
MARGIN = 0.05 * T
NOUT = 17                  # sum bits 0..15 and carry-out (16)
NJ = 17                    # origin index j + 1, so 0 is carry-in
EDGE = {"rise": 0, "fall": 1}
DV = 0.002                 # V, interpolation grid step
# Longest shadow delay the Razor cell supports (ns). Razor_Cell2's shadow window closes when CLK falls, so T/2;
# set TOPK_TD_MAX=inf for an edge-triggered shadow flop such as the reference razor_ff.
TD_MAX = float(os.environ.get("TOPK_TD_MAX", T / 2))


def hermite(x, y, xq):
    """Cubic Hermite interpolation of y (len(x), ...) at points xq, slopes from np.gradient."""
    m = np.gradient(y, x, axis=0)
    k = np.clip(np.searchsorted(x, xq) - 1, 0, len(x) - 2)
    shape = (-1,) + (1,) * (y.ndim - 1)
    h = (x[k + 1] - x[k]).reshape(shape)
    s = ((xq - x[k]) / (x[k + 1] - x[k])).reshape(shape)
    return ((2 * s**3 - 3 * s**2 + 1) * y[k] + (s**3 - 2 * s**2 + s) * h * m[k]
            + (-2 * s**3 + 3 * s**2) * y[k + 1] + (s**3 - s**2) * h * m[k + 1])


class Grid:
    """Delay table (t_last, t_first: grid x NJ x 2 x NOUT, ns) and scalars on a fine VDD grid."""

    def __init__(self, data=DATA):
        with open(data / "delay_table.csv", newline="") as f:
            rows = list(csv.DictReader(f))
        if not rows:
            raise SystemExit("data/delay_table.csv has no rows: run the OCEAN sweep")
        vdds = np.array(sorted({float(r["vdd"]) for r in rows}))
        vi = {v: n for n, v in enumerate(vdds)}
        tl = np.full((len(vdds), NJ, 2, NOUT), -np.inf)
        tf = np.full_like(tl, np.inf)
        for r in rows:
            idx = (vi[float(r["vdd"])], int(r["origin_j"]) + 1, EDGE[r["edge"]], int(r["bit_i"]))
            last = float(r["t_last_ns"]) if int(r["final_ok"]) else np.inf
            tl[idx] = np.fmax(tl[idx], last)      # max over backgrounds, nan ignored
            tf[idx] = np.fmin(tf[idx], float(r["t_first_ns"]))
        tl[tl == -np.inf] = np.inf                # missing entry: treat as never arriving

        self.v = np.arange(vdds[0], vdds[-1] + 1e-9, DV)
        with np.errstate(invalid="ignore", divide="ignore"):
            # inf entries (failed or missing) spread to the neighbouring interval: conservative
            self.t_last = np.nan_to_num(np.exp(hermite(vdds, np.log(tl), self.v)), nan=np.inf, posinf=np.inf)
            self.t_first = np.nan_to_num(np.exp(hermite(vdds, np.log(tf), self.v)), nan=np.inf, posinf=np.inf)
        for i in range(16):                       # j = i entries: take the slower edge
            self.t_last[:, i + 1, :, i] = self.t_last[:, i + 1, :, i].max(1, keepdims=True)

        pts = {}
        with open(data / "scalars.csv", newline="") as f:
            for r in csv.DictReader(f):
                pts.setdefault(r["name"], []).append((float(r["vdd"]), float(r["value"])))
        self.s = {}
        for name, p in pts.items():
            x, y = np.array(sorted(p)).T
            self.s[name] = hermite(x, y, self.v)
        self.d_unprot = T - self.s["t_setup"] - MARGIN
        self.d_prot = T - self.s["t_setup_razor"] - MARGIN

    def v_late(self, deadline):
        """Per table entry (flat index): highest grid VDD where it misses the deadline, -inf if never.
        Assumes lateness falls with VDD, so the entry counts as late at every VDD up to that."""
        late = self.t_last.reshape(len(self.v), -1) > deadline[:, None]
        top = len(self.v) - 1 - np.argmax(late[::-1], axis=0)
        return np.where(late.any(0), self.v[top], -np.inf)


def events(a, b, cin):
    """Flat delay-table index for each output bit of each addition (-1 if the bit didn't change),
    and the toggle rate of each output bit."""
    n = len(a)
    p, g = a ^ b, a & b
    c = np.zeros((n, NOUT), bool)             # carry into bit i (column 16 = carry-out)
    org = np.full((n, NOUT), -1, np.int32)    # nearest generate/kill below bit i
    out = np.zeros((n, NOUT), bool)
    carry, last = cin.astype(bool), np.full(n, -1, np.int32)
    for i in range(16):
        pi, gi = ((p >> i) & 1).astype(bool), ((g >> i) & 1).astype(bool)
        c[:, i], org[:, i], out[:, i] = carry, last, pi ^ carry
        carry = gi | (pi & carry)
        last = np.where(pi, last, i)
    c[:, 16], org[:, 16], out[:, 16] = carry, last, carry

    bits = np.arange(NOUT, dtype=np.int32)
    changed = out[1:] != out[:-1]
    j = np.where(c[1:] != c[:-1], org[1:], np.minimum(bits, 15))   # carry-out case is masked anyway
    edge = (~c[1:]).astype(np.int32)                               # rise if the new carry is 1
    code = ((j + 1) * 2 + edge) * NOUT + bits
    return np.where(changed, code, -1), changed.mean(0)


def worst_v(code, vlate):
    """vlate looked up per event, -inf where the bit didn't change."""
    return np.where(code >= 0, vlate[code], -np.inf)


def p_err(code, vlate, k, v):
    """Fraction of additions where any protected output (bits 16-k..16) is late, at each VDD in v."""
    worst = np.sort(worst_v(code[:, 16 - k:], vlate).max(1))
    return 1 - np.searchsorted(worst, v, side="left") / len(worst)
