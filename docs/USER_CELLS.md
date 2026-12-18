# Using our adder and Razor cell

`tools/import_user_cells.py` turns the two ADE exports in `netlists/` into cell files the benches include:

```bash
python3 tools/import_user_cells.py      # reads netlists/16BitAdder and netlists/Razor_Cell2
```

| Output | Contents |
|---|---|
| `netlists/cells/rca16.scs` | `INV_P1_Q3`, `ece462_16BitAdd_av_extracted`, and a wrapper `rca16` in the bench pin order |
| `netlists/cells/razor_user.scs` | The Razor cell's subcircuits. The cell is the subcircuit nothing else instantiates. The CLKD edit below is applied only if the export has no `CLKD` pin |

The script drops the ADE testbench lines (`ade_e.scs`, model include, `parameters`, `vec_include`, sources, analyses). It prints `RAZOR_SUBCKT` and `RAZOR_PINS` for the export.

`netlists/Razor_Cell2` is the schematic with the edit below, exported Dec 17 2026. Its cell matches the scripted edit of `netlists/Razor_Cell` device for device. Use `--razor netlists/Razor_Cell` to apply the scripted edit to the original export instead. `tools/extract_adder.py` still rebuilds `rca16.scs` from the original reference adder instead; run only one of the two.

## Adder wrapper

The adder needs a complement carry-in, `Ci_b`. The wrapper makes it from `Ci` with one `INV_P1_Q3`, matching the ADE testbench, where `Ci_b` is one inverter after `Ci`. That inverter is on the adder supply, so it is included in `e_add_*` and adds one gate delay to carry-in paths. `Co_b` stays internal. `GND` connects to node 0.

## Razor cell: CLKD edit

The exported shadow latch is transparent while CLK is high, so its window is fixed at T/2. The benches and model instead assume the shadow captures at a delayed-clock edge tD after CLK. The edit makes the shadow latch transparent only while **CLK = 1 and CLKD = 0**, from the main rising edge to the CLKD rising edge, and holds it for the rest of the cycle. The main flop, restore mux, both error-detection paths, and the error latch are unchanged; the shadow-versus-Q comparison still evaluates while CLK is low.

### Schematic changes (Razor_Cell)

1. **Add pins:** input `CLKD`; output `Shadow`, on the existing `Shadow` net (output of `I9`).
2. **Add instances:**

   | Instance | Cell | Connections |
   |---|---|---|
   | `I22` | `finalprojectreginverter` | A=`CLKD`, Z=`ClkD_n` |
   | `I23` | `finalprojectreginverter` | A=`ClkD_n`, Z=`ClkD_p` |
   | `I24` | `NORgate` | A=`Clk_n`, B=`ClkD_p`, Z=`Sh_en` |
   | `I25` | `finalprojectreginverter` | A=`Sh_en`, Z=`Sh_en_b` |

   All four also connect GND and VDD.
3. **Rewire three existing instances:**

   | Instance | Terminal | Was | Now |
   |---|---|---|---|
   | `PM2` (shadow input pull-up, 720n) | gate | `Clk_n` | `Sh_en_b` |
   | `NM4` (shadow input pull-down, 360n) | gate | `Clk_p` | `Sh_en` |
   | `I8` (shadow keeper, `finalprojectenablereginverter`) | B | `Clk_n` | `Sh_en_b` |
   | `I8` | Bbar | `Clk_p` | `Sh_en` |

   Leave the `Clk_n`/`Clk_p` connections on `PM11` and `NM11` (the shadow-versus-Q comparator) and every other device as they are.
4. **Testbench (`Razor_Cell_tb`):** drive `CLKD` with a copy of CLK delayed by the shadow delay, for example `delay=5n-trf/2+1.2n`, same period and width. Check that Error stays low for early data and rises for data arriving between the CLK and CLKD edges.
5. **Re-export** the netlist to `netlists/Razor_Cell2` and rerun the import. With a `CLKD` pin present, the script copies the cell unchanged; check the printed `RAZOR_SUBCKT` and `RAZOR_PINS`. Done: `Razor_Cell2`.

Instance and net names above are from the export dated Dec 17 2026. If the schematic has been edited since, match by function.

## Running

Add to your configuration file. Paths are absolute on Adroit:

```bash
export RAZOR_FILE=/absolute/path/to/topk-razor/netlists/cells/razor_user.scs
export RAZOR_SUBCKT=Razor_Cell2
export RAZOR_PINS=clk,clkd,d,err,nc,vss,q,nc,rbar,restore,qs,vdd
```

`rca16.scs` needs no setting: every run snapshots `netlists/cells/`. Run `razor` first and require `RAZOR_FUNC PASS` before the other sweeps.

Pin roles `rbar` (the active-low `Rbar_latched` reset) and `nc` (unconnected outputs `Error_bar` and `Q_bar`) are optional extras. When `rbar` is present, the Razor benches pulse it low from 0.10T to 0.15T after each main edge: after the ERR samples (recovery controller at 0.7T, functional checks at 0.95T), before CLKD at tD = 1.2 ns. Its energy is included in the Razor energy scalars.

## Limits

- **tD range:** the shadow window closes at whichever comes first, CLKD rising or CLK falling. The cell therefore only supports tD ≤ T/2 = 2.5 ns. The model enforces this: a VDD whose top-k outputs need a longer shadow delay is invalid for that k, as is every VDD below it. The limit is approximate, because the CLKD path to the window has one more gate than the CLK path. Set `TOPK_TD_MAX=inf` when running the model with the reference `razor_ff`, whose shadow is edge-triggered.
- **Error timing:** Error is evaluated after CLK falls, so `t_detect` measures from CLKD to an error that appears about T/2 − tD later. Error must settle before the controller samples it at 0.7T, about 1 ns after CLK falls; check at low VDD.
- **Q settling:** the comparator assumes Q has settled before CLK falls.
- **Floating node during restore:** with Restore high and the shadow window open, the shadow's internal node `net28` floats for up to tD. The original design floats it for T/2.
- **Not yet simulated:** these edits pass the local generator tests. They have not run in Spectre.
