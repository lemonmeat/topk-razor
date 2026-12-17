#!/usr/bin/env python3
"""Vector files.

  vecs.py input VDD OUT      copy of pset4/adder_input.vec with vih set to VDD (nothing else changed)
  vecs.py worst VDD OUT      worst-case candidate transitions, 10 ns per vector
  vecs.py list               print the worst-case sequence
"""
import sys

SRC = '/home/ag0226/ece462/pset4/adder_input.vec'
HDR = ('radix 111111111111111111111111111111111\n'
       'io    iiiiiiiiiiiiiiiiiiiiiiiiiiiiiiiii\n'
       'vname A<15> A<14> A<13> A<12> A<11> A<10> A<9> A<8> A<7> A<6> A<5> A<4> A<3> '
       'A<2> A<1> A<0> B<15> B<14> B<13> B<12> B<11> B<10> B<9> B<8> B<7> B<6> B<5> '
       'B<4> B<3> B<2> B<1> B<0> Ci\n')
PERIOD = 10  # ns, worst-case file


def worst_sequence():
    """Consecutive vectors; every change between neighbours is one measured transition."""
    seq = []

    def add(*vs):
        seq.extend(vs)

    F, Z = 0xFFFF, 0x0000
    import random
    rnd = random.Random(462)
    pats = [(F, Z), (Z, F), (0xAAAA, 0x5555), (0x5555, 0xAAAA),
            (0xFF00, 0x00FF), (0x00FF, 0xFF00), (0xF0F0, 0x0F0F), (0x0F0F, 0xF0F0),
            (0xCCCC, 0x3333), (0x3333, 0xCCCC)]
    for _ in range(6):  # random all-propagate patterns (every bit has exactly one of A_i, B_i set)
        A = rnd.getrandbits(16)
        pats.append((A, A ^ F))
    for A, B in pats:
        # all bits propagate: Ci rise / fall ripples through all 16 stages
        add((A, B, 0), (A, B, 1), (A, B, 0))
        # bit 0 becomes generate (the 0 input among A0/B0 rises), carry rises through bits 1..15, then back
        g = (A | 1, B, 0) if not (A & 1) else (A, B | 1, 0)
        add((A, B, 0), g, (A, B, 0))
        # with Ci=1, bit 0 becomes kill (the 1 input among A0/B0 falls), carry falls through bits 1..15, then back
        k = (A & ~1 & F, B, 1) if (A & 1) else (A, B & ~1 & F, 1)
        add((A, B, 1), k, (A, B, 1))
        # bit 0 kill <-> generate (A0 and B0 switch together), Ci=0: carry rises / falls from B0
        add((A & ~1 & F, B & ~1 & F, 0), (A | 1, B | 1, 0), (A & ~1 & F, B & ~1 & F, 0))
    # many inputs switching at once (propagate signals and carry change together)
    add((Z, Z, 1), (F, Z, 1), (Z, Z, 1))
    add((Z, Z, 1), (Z, F, 1), (Z, Z, 1))
    add((Z, Z, 0), (F, Z, 1), (Z, Z, 0))
    add((Z, Z, 0), (F, 1, 0), (Z, Z, 0))
    add((Z, Z, 0), (1, F, 0), (Z, Z, 0))
    add((F, F, 1), (F, Z, 0), (F, F, 1))
    add((F, F, 0), (F, Z, 0), (F, F, 0))
    add((F, F, 0), (Z, F, 0), (F, F, 0))
    add((F, F, 1), (Z, F, 0), (F, F, 1))
    add((0xAAAA, 0xAAAA, 0), (0xAAAA, 0x5555, 1), (0xAAAA, 0xAAAA, 0))
    add((0x5555, 0x5555, 1), (0x5555, 0xAAAA, 0), (0x5555, 0x5555, 1))
    add((F, Z, 0), (Z, F, 1), (F, Z, 0))
    add((0xAAAA, 0x5555, 0), (0x5555, 0xAAAA, 1), (0xAAAA, 0x5555, 0))
    # collapse repeated neighbours (no transition)
    out = []
    for v in seq:
        if not out or out[-1] != v:
            out.append(v)
    return out


def fmt(v):
    A, B, C = v
    return format(A, '016b') + format(B, '016b') + str(C)


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'list':
        for i, v in enumerate(worst_sequence()):
            print(i, i * PERIOD, '%04X %04X %d' % v)
        sys.exit()
    vdd, out = float(sys.argv[2]), sys.argv[3]
    if mode == 'input':
        txt = open(SRC).read()
        assert txt.count('vih 1.1\n') == 1
        txt = txt.replace('vih 1.1\n', 'vih %g\n' % vdd)
        open(out, 'w').write(txt)
    elif mode == 'wcone':
        # the slowest transition found by the full search: A<0> 1->0 with B<0>=1, Ci=0, bits 15..1 all propagate
        s = HDR + 'vih %g\nvil 0.0\ntunit ns\n' % vdd
        import os
        A, B = [int(x, 16) for x in os.environ.get('WCPAT', 'ABB6,5449').split(',')]
        assert A & 1 == 0 and B & 1 == 1 and (A ^ B) == 0xFFFF
        for i, v in enumerate([(A | 1, B, 0), (A, B, 0), (A | 1, B, 0)]):
            s += '%d %s\n' % (i * PERIOD, fmt(v))
        open(out, 'w').write(s)
    elif mode == 'worst':
        s = HDR + 'vih %g\nvil 0.0\ntunit ns\n' % vdd
        for i, v in enumerate(worst_sequence()):
            s += '%d %s\n' % (i * PERIOD, fmt(v))
        open(out, 'w').write(s)
    print('wrote', out)
