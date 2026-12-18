# Measurement and model methodology

The target is an extracted 16-bit ripple-carry adder at a fixed 5 ns period, with reference schematic registers and Razor I cells. Characterization uses Spectre transient simulation at 27 °C, gpdk045 `tt` by default. Record any model, section, or cell changes with the resulting dataset.

## Scalar definitions

Every scalar is tabulated versus supply voltage. CSV units are `ns` or `fJ`; energy rows additionally have the normalization stated here. No recovery values are generated automatically.

| Scalar | Meaning and normalization | Producer |
|---|---|---|
| `t_setup` | Regular DFF setup before main clock; worst of rising/falling D | `scalars.ocn` |
| `t_setup_razor` | Razor main setup before main clock; worst D polarity | `razor_func.ocn` |
| `t_setup_shadow` | Shadow setup before **clkd**, not main clk; worst D polarity | `razor_func.ocn` |
| `t_hold_shadow` | Shadow hold after **clkd**; worst D polarity, may be negative | `razor_func.ocn` |
| `t_detect` | Maximum observed delay from clkd to ERR's first 50% crossing in the detected-arrival tests | `razor_func.ocn` |
| `e_reg` | One DFF per cycle, arithmetic average of static-low D and D toggling once per cycle | `scalars.ocn` |
| `e_razor_hold` | One Razor flop per cycle, static-low D, clocks running, restore low | `scalars.ocn` |
| `e_razor_switch` | One Razor flop per cycle, D toggling once per cycle, clocks running, restore low | `scalars.ocn` |
| `buf_delay` | One padding buffer's delay; mean rising/falling 50% delay through eight stages | `scalars.ocn` |
| `buf_energy` | One padding buffer per cycle; periodic input has two transitions per 5 ns cycle | `scalars.ocn` |
| `e_add_uniform` | Adder supply energy per addition with uniform operands and random carry-in | `energy_adder.ocn` |
| `e_add_signed` | Adder supply energy per addition with rounded/clipped signed Gaussian operands (sigma 64) and random carry-in | `energy_adder.ocn` |
| `e_recovery_logic` | Model input: per protected flop per ordinary cycle; recovery-control overhead | Manual; unmeasured |
| `e_rec` | Model input: total incremental energy per replay event, independent of penalty-cycle count | Manual; unmeasured |

Cell energies integrate eight parallel copies over cycles 4–12 (20–60 ns), dividing by eight cycles and eight copies. The run stops at 13T; an older header incorrectly described 14 cycles. Cell energy includes current from the metered cell supply, with ideal clock sources outside that supply. Functional Razor Q/QS/ERR loads are 5/2/2 fF; energy benches use 5 fF on Q and 2 fF on ERR, with no explicit QS capacitor. Buffer energy integrates cycles 3–9 and divides by six cycles and eight buffers. Buffer driving and final load stages have a separate supply.

Razor timing is characterized with a fixed shadow-clock delay `tD=1.2 ns`. Setup and hold boundaries use bisection and both D polarities. Quick mode uses six iterations rather than ten; its values are diagnostics. The model subsequently chooses a voltage- and k-dependent shadow delay, assuming the measured timing scalars transfer to that delay.

## Timing, windows, and energy boundaries

Clocks rise at T, 2T, 3T, with T = 5 ns. Delay benches capture the initial vector at T; input sources start changing at 1.75T with 20 ps source edges, then input registers launch at 2T. Delay tables therefore include input-register clock-to-Q, measured to the adder output, rather than starting at an adder input pin.

All reported output crossings use VDD/2. Delay observation windows start at launch and extend 10 ns at VDD ≥ 0.90 V, 20 ns at 0.75 ≤ VDD < 0.90 V, and 40 ns below 0.75 V. `final_ok` requires the final output to lie within VDD/4 of its expected rail. A successful finite observation window does not prove indefinite stability.

Adder energy integrates only `Vdut` over `[2T,(N+2)T]`, covering N additions launched at 2T through (N+1)T, and divides by N. Input registers and output loads have separately metered supplies; their energies are printed but not included in `e_add_*`. At low VDD, the slow tail of the final addition can extend past the integration endpoint; earlier activity can overlap subsequent additions. This is a fixed-period workload measurement, not isolated fully settled addition energy.

The 0.60–1.10 V sweep brackets the earlier approximately 0.88 V nominal timing threshold and explores operation below it. The [saved reference](../data/reference/adder_results_README.txt) reports 4.984 ns at 0.881 V and 5.008 ns at 0.880 V using UltraSim and adder-input-pin timing. Those conditions differ from the current Spectre clock-launch reference and do not establish this model's minimum voltage.

## CSV and model contract

Delay header:

```text
vdd,origin_j,edge,background,bit_i,t_first_ns,t_last_ns,final_ok
```

`vdd` is volts. `origin_j=-1` denotes carry-in; 0–15 denote the bit generating or killing a carry. `edge` is `rise` or `fall` for that carry transition. `background` is an index 0–4 into propagate masks `0000, FFFF, 5555, AAAA, 3C96`; the mask chooses which operand supplies the 1 at propagate positions. `bit_i=0..15` denotes sum outputs; 16 denotes carry-out. Rows cover `bit_i >= max(origin_j,0)`. First/last crossing times are ns after launch, including glitches. A missing crossing is written `nan,nan`; `final_ok` remains a separate correctness check.

A full VDD has 170 transients and 1,690 output rows. Quick mode has three transients and 36 rows. These are distinct coverage levels.

Scalar header:

```text
vdd,name,value,unit
```

`merge_data.py` sorts delay shards. Scalar merge precedence is cells, Razor timing, energy, then manual values; within each group the unsharded file precedes sorted shards. The last row for a `(vdd,name)` pair wins. Collection into a new directory prevents accidentally blending old submissions. The merge tool itself is not a completeness validator.

`model/replay.py` collapses backgrounds using maximum last-crossing time and minimum first-crossing time independently. `final_ok=0` forces last arrival to infinity, regardless of observed crossings. NaNs are ignored during extrema reduction; entirely missing last arrivals become infinity. Delay interpolation uses cubic Hermite interpolation in log time on a 2 mV VDD grid; scalar interpolation is ordinary cubic Hermite. Invalid interpolation results become infinity. Infinite values can contaminate neighboring interpolation intervals. Direct sum-bit entries with origin equal to output bit use the slower edge. Lateness is assumed monotonic with VDD; interpolation itself is not monotonicity preserving.

Both streams return `(a,b,cin)` arrays with N+1 entries; the first is initial state. Carry-in is an independent random bit per addition. `events()` begins the carry chain with `cin`, records output changes and carry origins, and supplies output toggle rates. Default model workload size is one million additions with seed 1. Input-register count is 33, output count is 17. `k=0` protects no outputs; positive k protects the top k sum bits plus carry-out.

The model subtracts setup and a 0.25 ns margin from the main-clock deadline. It sizes a shadow delay and padding (the shadow delay is capped at `TOPK_TD_MAX` ns, default T/2; see [USER_CELLS.md](USER_CELLS.md)), estimates replay probability, and calculates `E_avg = e_add + register/Razor/padding overhead + P_err*e_rec` and `D_avg = T*(1+P_err*N_pen)`. Penalty cycles are derived from shadow delay plus detection delay, or set to five for comparison. The baseline also requires recovery scalar inputs to exist because the energy expression accesses them.

## Limits of the current experiment

- The extracted adder includes parasitic capacitance; the generated reference Razor cell does not.
- Delay/energy table output loads are regular `tg_dff` D pins. They do not track actual Razor input capacitance as k changes.
- A [reference error OR tree and stall/restore/replay sequencer](RECOVERY.md) is generated for diagnostics. The saved-operand replay datapath and full recovery integration are not implemented. Full-system recovery energies remain unknown; assumptions must be labeled and cannot establish measured system EDP.
- Recovery energy is constant per event at each VDD even when replay penalty cycles vary. Clock distribution and control energy are not fully represented.
- Register energy uses a fixed static/toggling average; output Razor energy uses workload toggle rates. Buffer energy normalization assumes its bench activity.
- Event reconstruction uses observed output transitions and characterized carry patterns; it is not a transistor-level replay of every arbitrary simultaneous operand transition.
- Runtime validation of reduced high-voltage jobs does not establish full-grid physical validity, low-voltage behavior, or arbitrary custom-cell compatibility.
