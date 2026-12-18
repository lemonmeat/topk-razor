"""Per-k Razor sizing (T_d, padding, N_pen, energy) and EDP over the VDD grid."""
import numpy as np

from replay import NOUT, T, TD_MAX, p_err, worst_v

N_IN = 33                                                       # input register flops: a[15:0], b[15:0], carry-in
REAL = np.arange(NOUT) >= np.arange(-1, 16)[:, None, None]      # (NJ, 1, NOUT): bit_i >= origin_j


def sweep(g, code, toggle, e_add, k, vfail_u, vlate_r, npen=None):
    """EDP (fJ*ns) and details at every grid VDD for one k. Invalid points get EDP = inf."""
    v, s = g.v, g.s
    unprot = np.arange(NOUT) if k == 0 else np.arange(16 - k)
    ok = v > vfail_u[unprot].max(initial=-np.inf)
    nprot = k + 1 if k else 0
    e_reg = (N_IN + NOUT - nprot) * s["e_reg"]
    zero = np.zeros_like(v)
    if k == 0:
        pe, n_pen, nbuf, e_razor = zero, zero, zero, zero
    else:
        prot = np.arange(16 - k, NOUT)
        tl, tf = g.t_last[..., prot], g.t_first[..., prot]
        real = REAL[..., prot]
        with np.errstate(invalid="ignore"):
            latest = np.where(real, tl, -np.inf).max(axis=(1, 2, 3))
            t_d = np.maximum(0, latest + s["t_setup_shadow"] - T)
            fastest = np.where(real[1:], tf[:, 1:], np.inf).min(axis=(2, 3))     # per operand bit j
            need = t_d[:, None] + s["t_hold_shadow"][:, None] - fastest
            bufs = np.ceil(np.maximum(need, 0) / s["buf_delay"][:, None])
            cout = g.t_last[:, 1:, :, 16].max(2) + bufs * s["buf_delay"][:, None]
            pad_ok = ~((bufs > 0) & (cout > T + t_d[:, None])).any(1) & np.isfinite(t_d) & (t_d <= TD_MAX)
        ok &= np.logical_and.accumulate(pad_ok[::-1])[::-1]     # can't go below a failing VDD
        nbuf = np.where(np.isfinite(bufs), bufs, 0).sum(1)
        n_pen = np.maximum(1, np.ceil((t_d + s["t_detect"]) / T)) if npen is None else zero + npen
        pe = p_err(code, vlate_r, k, v)
        sw = toggle[prot].sum()
        e_razor = (sw * s["e_razor_switch"] + (nprot - sw) * s["e_razor_hold"]
                   + nprot * s["e_recovery_logic"] + nbuf * s["buf_energy"])
    e_avg = e_add + e_reg + e_razor + pe * s["e_rec"]
    d_avg = T * (1 + pe * n_pen)
    return dict(edp=np.where(ok, e_avg * d_avg, np.inf), p_err=pe, n_pen=n_pen, nbuf=nbuf, e_avg=e_avg, ok=ok)


def evaluate(g, code, toggle, stream, ks, npen=None):
    """For each k, the VDD minimizing EDP. Returns one dict per k (vdd and edp are nan if no valid VDD)."""
    vfail_u = worst_v(code, g.v_late(g.d_unprot)).max(0)     # per bit: highest VDD with a late addition
    vlate_r = g.v_late(g.d_prot)
    out = []
    for k in ks:
        r = sweep(g, code, toggle, g.s["e_add_" + stream], k, vfail_u, vlate_r, npen)
        n = int(np.argmin(r["edp"]))
        good = np.isfinite(r["edp"][n])
        out.append(dict(k=k, vdd=g.v[n] if good else np.nan, edp=r["edp"][n] if good else np.nan,
                        v_min=g.v[r["ok"]].min() if r["ok"].any() else np.nan,
                        **{q: r[q][n] for q in ("p_err", "n_pen", "nbuf", "e_avg")}))
    return out
