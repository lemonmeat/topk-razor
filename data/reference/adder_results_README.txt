16-bit adder (ece462/16bit_adder_var1, av_extracted with parasitic C) -- UltraSim results, 2026-11-22
Testbench: simulation/16bit_adder.scs (your ADE netlist), unchanged except:
  - adder powered from its own source V2 (vdd_dut!); input buffers stay on V0 (vdd!)  -> energy split
  - vih of the vector file = VDD (adder_input.vec otherwise unchanged: 100 vectors, 5 ns apart)
  - UltraSim sim_mode=s (SPICE) speed=1 (tol 1e-4). The default ms/speed=5 mode overstates the delay by ~3.6%.
Delay = 50% of the switching adder input pin (output of the testbench input buffer) -> last 50% crossing of any of S<15:0>, Co<15>.

WORST-CASE PROPAGATION DELAY
  critical event: bit 0 goes generate -> propagate by A<0> falling (B<0>=1, Ci=0) while bits 15..1 all propagate;
  the falling carry ripples 16 stages and S<15> is last.  Plotted vector: ABB7+5449+0 -> ABB6+5449+0
  (other propagate patterns, e.g. 0001+FFFF+0 -> 0000+FFFF+0, are within 0.1%).
  Searched: 210 transitions (Ci, A0, B0 generate/kill/propagate events on 16 propagate patterns + multi-bit switching).
   VDD 1.100 V : 2.327 ns
   VDD 0.881 V : 4.984 ns   <- lowest VDD meeting 5 ns (1 mV steps).  0.880 V: 5.008 ns (fails)
   (from the ideal vector edge, i.e. including the ~62 ps input buffer, 5 ns is met from 0.884 V)
  10 mV sweep (full 210-transition set, speed=2): 0.80 7.62 | 0.81 7.18 | 0.82 6.79 | 0.83 6.42 | 0.84 6.09
     | 0.85 5.78 | 0.86 5.50 | 0.87 5.24 | 0.88 5.00 | 0.89 4.77 | 0.90 4.57 ns

FUNCTIONAL CHECK (adder_input.vec, sampled at end of each 5 ns cycle): 100/100 correct at 1.1 V and at 0.881 V

AVERAGE ENERGY PER ADDITION (adder_input.vec, 99 additions, 5 ns -> 500 ns)
                                         1.1 V        0.881 V
  adder's own supply (V2)              29.88 fJ      19.14 fJ
  drawn through adder input pins *     74.70 fJ      47.48 fJ
  = adder total                       104.58 fJ      66.62 fJ
  input buffers' own energy             5.35 fJ       3.40 fJ
  = whole testbench                   109.94 fJ      70.02 fJ
  * = (buffer supply with adder attached) - (buffer supply with adder removed, same vectors)

plots/      SimVision screenshots: full_<VDD>_<t0>_<t1>.png (adder_input.vec), worst_<VDD>.png
simvision/  open interactively on adroit-vis:  run7 bash; source ~/ece462/profile; simvision -input worst_0p881.tcl
netlists/   exact netlists/vector files of the final runs, and the scripts that made/analysed them
raw UltraSim outputs: /scratch/network/ag0226/ece462_adder_sim/runs/
