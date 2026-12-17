#!/usr/bin/env python3
"""Build an Ultrasim netlist from the user's ADE netlist (simulation/16bit_adder.scs).

Changes vs. the ADE netlist (the circuit itself is untouched):
  * the extracted adder subckt is powered from its own supply vdd_dut! (source V2),
    so the adder's energy can be separated from the input-buffer supply (V0, vdd!)
  * VDD parameter, vector file, stop time and output step are set from arguments
  * Ultrasim SPICE-mode accuracy (sim_mode=s) instead of the default fast-SPICE ms mode
  * supply-charge measurements, current probes, and logic probes for SimVision buses
"""
import argparse

p = argparse.ArgumentParser()
p.add_argument('--vdd', type=float, required=True)
p.add_argument('--vec', required=True)
p.add_argument('--stop', type=float, required=True, help='ns')
p.add_argument('--period', type=float, required=True, help='ns between vectors')
p.add_argument('--out', required=True)
p.add_argument('--mode', default='s')
p.add_argument('--speed', default='2')
p.add_argument('--step', default='1p')
p.add_argument('--nodut', action='store_true', help='remove the adder instance (and its load caps): input buffers only')
a = p.parse_args()

SRC = '/home/ag0226/ece462/simulation/16bit_adder.scs'
lines = open(SRC).read().split('\n')
out = []
insub = False
seen = dict(glob=0, par=0, vec=0, v0=0, tran=0, sub=0)
for L in lines:
    if L.startswith('subckt ece462_16bit_adder_var1_av_extracted'):
        insub = True
        seen['sub'] += 1
    if insub:
        L = L.replace('vdd!', 'vdd_dut!')
    if L.startswith('ends ece462_16bit_adder_var1_av_extracted'):
        insub = False
    if L.strip() == 'global 0 vdd!':
        L = 'global 0 vdd! vdd_dut!'
        seen['glob'] += 1
    elif L.startswith('parameters VDD='):
        L = 'parameters VDD=%g' % a.vdd
        seen['par'] += 1
    elif L.startswith('vec_include'):
        L = 'vec_include "%s"' % a.vec
        seen['vec'] += 1
    elif L.startswith('tran tran stop=500n'):
        L = L.replace('stop=500n', 'stop=%gn step=%s' % (a.stop, a.step))
        out.append('usim_opt sim_mode=%s speed=%s' % (a.mode, a.speed))
        seen['tran'] += 1
    out.append(L)
    if L.strip() == 'V0 (vdd! 0) vsource dc=VDD type=dc':
        out.append('V2 (vdd_dut! 0) vsource dc=VDD type=dc')
        seen['v0'] += 1
assert all(v == 1 for v in seen.values()), seen
if a.nodut:
    i0 = out.index([L for L in out if L.startswith('I0 (net2')][0])
    i1 = next(j for j in range(i0, len(out)) if out[j].rstrip().endswith('ece462_16bit_adder_var1_av_extracted'))
    del out[i0:i1 + 1]
    n0 = len(out)
    out = [L for L in out if not L.startswith('Cap\\<')]
    assert n0 - len(out) == 17, n0 - len(out)
    out = [L for L in out if not L.startswith('save ')]

bits = ['A<%d>' % i for i in range(16)] + ['B<%d>' % i for i in range(16)] + ['Ci']
outs = ['S<%d>' % i for i in range(16)] + ['Co<15>']
sp = ['simulator lang=spice']
# energy: total over the whole run after the first (DC) vector, and per vector period
n = int(round(a.stop / a.period))
sp.append('.measure tran qdut_all integ i(V2) from=%gn to=%gn' % (a.period, a.stop))
sp.append('.measure tran qbuf_all integ i(V0) from=%gn to=%gn' % (a.period, a.stop))
for k in range(1, n):
    t0, t1 = k * a.period, (k + 1) * a.period
    sp.append('.measure tran qd%d integ i(V2) from=%gn to=%gn' % (k, t0, t1))
    sp.append('.measure tran qb%d integ i(V0) from=%gn to=%gn' % (k, t0, t1))
sp.append('.probe tran i(V0) i(V2)')
# logic copies (threshold VDD/2) of inputs and outputs, so SimVision can show hex buses
th = a.vdd / 2
lp = ['L_%s=v(%s)' % (s.replace('<', '').replace('>', ''), s) for s in bits + ([] if a.nodut else outs)]
for i in range(0, len(lp), 6):
    sp.append('.lprobe tran low=%g high=%g %s' % (th, th, ' '.join(lp[i:i + 6])))
sp.append('simulator lang=spectre')
open(a.out, 'w').write('\n'.join(out) + '\n' + '\n'.join(sp) + '\n')
print('wrote', a.out)
