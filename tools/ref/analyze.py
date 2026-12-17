#!/usr/bin/env python3
"""Analyze one Ultrasim run: functional check, per-transition delay, energy.

usage: analyze.py NAME VDD PERIOD_NS [--quiet]
reads runs/NAME/NAME.csv (from export.sh), runs/NAME/NAME.vec, runs/NAME/out/NAME.mt0
writes runs/NAME/result.json

Delay of a transition = (last 50%-VDD crossing among S<15:0>, Co<15>)
                        - (first 50%-VDD crossing among the adder input pins that changed),
where the adder input pins are the outputs of the testbench input buffers (net1/net2/net5).
The same delay referenced to the ideal vector source edges is also reported.
"""
import json
import sys

import numpy as np

name, vdd, period = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
quiet = '--quiet' in sys.argv
D = '/home/ag0226/ece462/claude_sim/runs/' + name
TH = vdd / 2

# ---------- waveforms
with open(D + '/' + name + '.csv') as f:
    hdr = [h.strip().replace('\\', '') for h in f.readline().strip().split(',')]
data = np.loadtxt(D + '/' + name + '.csv', delimiter=',', skiprows=1)
t = data[:, 0] * 1e-4  # 0.1 ps units -> ns
col = {h: data[:, i] for i, h in enumerate(hdr)}
S = [col['S<%d>' % i] for i in range(16)]
CO = col['Co<15>']
outs = S + [CO]
out_names = ['S<%d>' % i for i in range(16)] + ['Co<15>']
# adder input pins (buffer outputs).  A(15..0) <- net2<0..15>, B(15..0) <- net1<0..15>, Ci <- net5
pinA = [col['net2<%d>' % (15 - i)] for i in range(16)]
pinB = [col['net1<%d>' % (15 - i)] for i in range(16)]
srcA = [col['A<%d>' % i] for i in range(16)]
srcB = [col['B<%d>' % i] for i in range(16)]
pins = pinA + pinB + [col['net5']]
srcs = srcA + srcB + [col['Ci']]
in_names = ['A<%d>' % i for i in range(16)] + ['B<%d>' % i for i in range(16)] + ['Ci']

# ---------- vectors
vec_t, vec_v = [], []
tunit = None
for L in open(D + '/' + name + '.vec'):
    w = L.split()
    if not w or w[0] in ('radix', 'io', 'vname', 'vih', 'vil', 'slope', 'trise', 'tfall', ';'):
        continue
    if w[0] == 'tunit':
        tunit = w[1]
        continue
    bits = w[1]
    assert len(bits) == 33, L
    A = int(bits[0:16], 2)
    B = int(bits[16:32], 2)
    C = int(bits[32])
    vec_t.append(float(w[0]))
    vec_v.append((A, B, C))
assert tunit == 'ns'


def bitsof(v):
    A, B, C = v
    return [(A >> i) & 1 for i in range(16)] + [(B >> i) & 1 for i in range(16)] + [C]


def sumbits(v):
    A, B, C = v
    s = A + B + C
    return [(s >> i) & 1 for i in range(16)] + [(s >> 16) & 1]


def crossings(y, t0, t1):
    i0 = np.searchsorted(t, t0)
    i1 = np.searchsorted(t, t1)
    ys = y[i0:i1 + 1] - TH
    ts = t[i0:i1 + 1]
    hi = ys >= 0  # a sample exactly at the threshold counts as high
    idx = np.where(hi[:-1] != hi[1:])[0]
    res = []
    for j in idx:
        res.append(ts[j] + (0 - ys[j]) * (ts[j + 1] - ts[j]) / (ys[j + 1] - ys[j]))
    return res


def val(y, tt):
    return float(np.interp(tt, t, y))


rows = []
func_errors = []
for k in range(len(vec_t)):
    tk = vec_t[k]
    tend = vec_t[k + 1] if k + 1 < len(vec_t) else t[-1]
    v = vec_v[k]
    exp = sumbits(v)
    # functional check just before the next vector is applied (end of this cycle)
    tchk = tend - 0.001
    got = [val(y, tchk) for y in outs]
    gotb = [1 if g > TH else 0 for g in got]
    worst_margin = min(abs(g - TH) for g in got) / vdd
    if gotb != exp:
        func_errors.append(dict(k=k, t=tk, vec='%04X %04X %d' % v,
                                exp=hex(sum(b << i for i, b in enumerate(exp))),
                                got=hex(sum(b << i for i, b in enumerate(gotb)))))
    row = dict(k=k, t=tk, vec='%04X+%04X+%d' % v, sum='%05X' % (v[0] + v[1] + v[2]),
               ok=gotb == exp, margin=worst_margin)
    if k > 0:
        prev = vec_v[k - 1]
        chg = [i for i, (a, b) in enumerate(zip(bitsof(prev), bitsof(v))) if a != b]
        tin = []
        tsrc = []
        for i in chg:
            c = crossings(pins[i], tk, tend)
            cs = crossings(srcs[i], tk - 0.001, tend)
            if c:
                tin.append((c[0], in_names[i]))
            if cs:
                tsrc.append(cs[0])
        tout = []
        for j, y in enumerate(outs):
            c = crossings(y, tk, tend)
            if c:
                tout.append((c[-1], out_names[j], len(c)))
        if tin and tout:
            t_in, in_first = min(tin)
            t_out, out_last, ncross = max(tout)
            row.update(nchg=len(chg), t_in=t_in, in_first=in_first, t_src=min(tsrc),
                       t_out=t_out, out_last=out_last,
                       delay=t_out - t_in, delay_src=t_out - min(tsrc),
                       nout=len(tout))
        else:
            row.update(nchg=len(chg), delay=None)
    rows.append(row)

# ---------- energy from .measure results (integrals of supply current)
mt = open(D + '/out/' + name + '.mt0').read().split('\n')
i = max(j for j, L in enumerate(mt) if L.startswith('.title'))
names_, vals_ = [], []
for L in mt[i + 1:]:
    for w in L.split():
        try:
            vals_.append(float(w))
        except ValueError:
            names_.append(w)
meas = dict(zip(names_, vals_))
n_trans = len(vec_t) - 1
E_dut = -vdd * meas['qdut_all']
E_buf = -vdd * meas['qbuf_all']
per_dut = [-vdd * meas['qd%d' % k] for k in range(1, n_trans + 1)]
per_buf = [-vdd * meas['qb%d' % k] for k in range(1, n_trans + 1)]
assert abs(sum(per_dut) - E_dut) < 1e-3 * abs(E_dut) + 1e-18, (sum(per_dut), E_dut)

# cross-check the integral from the exported supply-current waveform (trapezoid)
iV2 = col['V2:p']
mask = t >= period
E_dut_wave = -vdd * np.trapz(iV2[mask], t[mask] * 1e-9)

d = [r for r in rows if r.get('delay') is not None]
worst = max(d, key=lambda r: r['delay'])
worst_src = max(d, key=lambda r: r['delay_src'])
res = dict(name=name, vdd=vdd, period=period, n_vectors=len(vec_t), n_trans=n_trans,
           func_errors=func_errors, min_margin=min(r['margin'] for r in rows),
           worst=worst, worst_src=worst_src,
           E_dut_total=E_dut, E_buf_total=E_buf,
           E_dut_per_add=E_dut / n_trans, E_buf_per_add=E_buf / n_trans,
           E_dut_wave_per_add=E_dut_wave / n_trans,
           E_dut_per_add_min=min(per_dut), E_dut_per_add_max=max(per_dut),
           rows=rows)
json.dump(res, open(D + '/result.json', 'w'), indent=1)

print('%s  VDD=%.3f  vectors=%d  functional errors=%d  min end-of-cycle margin=%.3f*VDD'
      % (name, vdd, len(vec_t), len(func_errors), res['min_margin']))
for e in func_errors:
    print('  ERROR', e)
print('  worst delay (from adder pins) = %.4f ns  at k=%d t=%g ns %s, first input %s, last output %s'
      % (worst['delay'], worst['k'], worst['t'], worst['vec'], worst['in_first'], worst['out_last']))
print('  worst delay (from vec source) = %.4f ns  at k=%d %s'
      % (worst_src['delay_src'], worst_src['k'], worst_src['vec']))
print('  energy/addition: adder supply = %.3f fJ (waveform check %.3f fJ), input buffers = %.3f fJ, '
      'adder per-add range %.2f..%.2f fJ'
      % (res['E_dut_per_add'] * 1e15, res['E_dut_wave_per_add'] * 1e15, res['E_buf_per_add'] * 1e15,
         res['E_dut_per_add_min'] * 1e15, res['E_dut_per_add_max'] * 1e15))
if not quiet:
    top = sorted(d, key=lambda r: -r['delay'])[:12]
    for r in top:
        print('   k=%3d t=%6g %-18s prev->this  delay=%.4f  (src %.4f) in=%s out=%s nchg=%d'
              % (r['k'], r['t'], r['vec'], r['delay'], r['delay_src'], r['in_first'], r['out_last'],
                 r['nchg']))
