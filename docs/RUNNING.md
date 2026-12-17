# Running the simulations (Adroit, Spectre via OCEAN)

Everything runs on **adroit-vis inside the `run7` container**. Spectre and OCEAN are only available there, and
`run7` is what provides the supported OS. Simulations are Spectre transient runs driven by OCEAN scripts; no UltraSim.

## One-time setup

```
ssh adroit
git clone git@github.com:lemonmeat/topk-razor.git ~/topk-razor      # or your fork
ssh adroit-vis                                                       # all later commands run here
cd ~/topk-razor
python3 tools/gen_cells.py && python3 tools/extract_adder.py         # only needed if you changed them (outputs are committed)
```

`~/ece462/profile` (your Cadence environment script) must exist; `tools/ocean_run.sh` sources it. If your model files live
elsewhere set `GPDK045_MODEL=/path/to/gpdk045.scs` (default is the course copy) and `GPDK045_SECTION` (default `tt`).

## Layout

| Path | What |
|---|---|
| `netlists/cells/rca16.scs` | post-layout extracted 16-bit adder (`rca16`), pins `A<15:0> B<15:0> Ci Co S<15:0> VDDA` |
| `netlists/cells/stdcells.scs` | generated gates, `tg_dff`, `padbuf`, and the **reference** `razor_ff` |
| `netlists/tb/<bench>/netlist` | generated testbenches (git-ignored, rebuilt by `tools/gen_netlists.py`) |
| `ocean/*.ocn` | OCEAN scripts (below) |
| `data/*.csv` | outputs; `delay_table.csv` and `scalars.csv` feed `model/run.py` |

## Quick start: does the toolchain work?

```
cd ~/topk-razor
python3 tools/gen_netlists.py                       # writes netlists/tb/*
run7 bash tools/ocean_run.sh ocean/smoke.ocn        # ~10 s; prints SMOKE PASS
```

Expect (VDD = 1.0 V): last output crossing about 2.3 ns after launch, `SMOKE PASS`. If OCEAN prints `*Error*` it stops
cleanly (no hang). Spectre messages are in `simulation/<name>/psf/spectre.out`.

## Testing a Razor I schematic (for the Razor team)

1. In Virtuoso, make sure your cell has these pins (names can differ, see step 3):

   | Pin | Dir | Meaning |
   |---|---|---|
   | `d` | in | data from the adder |
   | `clk` | in | main clock |
   | `clkd` | in | delayed shadow clock (driven by the testbench; do not build the delay inside the cell yet) |
   | `restore` | in | 1: the main flop loads the shadow value at the next `clk` edge |
   | `q` | out | main output (after the restore mux) |
   | `qs` | out | shadow flop output |
   | `err` | out | main xor shadow (read just before the next clk edge) |
   | `vdd`, `vss` | | supplies |

2. Export a Spectre netlist of your cell (CIW or ADE: *Simulation > Netlist > Create*; or `si`), and keep only its
   `subckt ... ends` block in a file, e.g. `netlists/cells/razor_team.scs`. Use the same device models (`g45n1svt`, `g45p1svt`).
3. Regenerate the benches with your cell and pin order (order = `d,clk,clkd,restore,q,qs,err,vdd,vss`, give *your* names):

   ```
   python3 tools/gen_netlists.py razor razor_energy \
       --razor-file $PWD/netlists/cells/razor_team.scs --razor-subckt MY_RAZOR \
       --razor-pins D,CLK,CLKD,RESTORE,Q,QS,ERR,VDD,VSS
   ```
4. Run the functional test:

   ```
   run7 bash tools/ocean_run.sh ocean/razor_func.ocn            # 3 supplies (0.60, 0.85, 1.10 V), several minutes
   run7 env QUICK=1 bash tools/ocean_run.sh ocean/razor_func.ocn   # one supply, fast
   ```

   The log has one `RZ ...` line per check and ends with `RAZOR_FUNC PASS` or `FAIL`:
   - C1 early data captured by both flops, `err`=0
   - C2 data inside the shadow window: main flop misses it, shadow catches it, `err`=1; with `restore` the main flop
     has the right value one cycle later
   - C3 data later than the shadow window is not captured (marks the window edge)
   - C4 shadow hold: data changing at tD+1 ns after the edge must not corrupt the shadow
   - C5 sweeping the arrival time goes early -> detected -> late and never back

   It also reports `t_setup_razor`, `t_setup_shadow`, `t_hold_shadow`, `t_detect` (ns) and writes
   `data/scalars_razor.csv` for the model.
5. Energy of the cell, static vs toggling data: `PART=razor` with `ocean/scalars.ocn` (see below).

The reference cell in `stdcells.scs` passes at 1.0 V; use it as an example of intended behaviour.

## Full project run (once the smoke and Razor tests make sense)

All scripts take `VDD_ONLY=<v>` (one supply, used for sharding) and write per-VDD CSVs when set.

```
tools/run_sweep.sh razor   4      # Razor timing scalars   -> data/scalars_razor_<v>.csv
tools/run_sweep.sh scalars 4      # DFF, Razor energy, buffers -> data/scalars_cells_<v>.csv
tools/run_sweep.sh energy  4      # adder energy per addition, both streams -> data/scalars_energy_<v>.csv
tools/run_sweep.sh delay   4      # delay table: 11 VDDs x 17 origins x 2 edges x 5 backgrounds (~170 runs per VDD)
python3 tools/merge_data.py
python3 tools/verify_data.py
python3 model/run.py              # writes figures/edp_vs_k.png
```

`run_sweep.sh` takes the number of parallel shards as its second argument (each holds a Virtuoso licence; start with 4).
Set `QUICK=1` for a short sanity version of the delay table and scalars, `NADD=<n>` for fewer additions in the energy runs.
VDD points: 0.60 to 1.10 V in 0.05 V steps (override with `VDDS="0.8 0.9"`).

Not produced yet: `e_rec` and `e_recovery_logic` need the recovery generator (error OR tree, stall/replay sequencing).
Put measured values in `data/scalars_manual.csv` (`vdd,name,value,unit`); `merge_data.py` merges them last.

## What each bench measures

| Bench | Content | Used for |
|---|---|---|
| `tb_delay` | 33 input flops (A, B, Ci) -> `rca16` -> 17 flop D-pin loads; 3 supplies (`Vdut`, `Vreg`, `Vld`) | delay table, smoke |
| `tb_energy_{uniform,signed}` | same, PWL operand streams from `model/streams.py` | `e_add_*` |
| `tb_razor`, `tb_razor_energy` | one Razor flop, late-arrival data; 8 copies for energy | Razor scalars |
| `tb_dff`, `tb_dff_energy` | regular DFF | `t_setup`, `e_reg` |
| `tb_buf` | chain of 8 padding buffers | `buf_delay`, `buf_energy` |

Delay reference is the clock edge at the input flops (launch edge = 2T, T = 5 ns); sources switch at 1.75T while the clock is low.

## OCEAN notes learned the hard way

- Netlist directories must contain a file named exactly `netlist` (+ `netlistHeader`, `netlistFooter`); `design()` points at it.
- Design variables set with `desVar` must **not** also be declared with `parameters` in the netlist (Spectre: duplicate parameter).
  The generator writes defaults to `netlists/tb/<bench>/desvars` and `topkOpen` loads them.
- Read a source current with `getData("Vdut:p" ?result "tran")`; energy is `-VDD * integ(i t0 t1)`.
- `getShellEnvVar` (not `getShellEnvVal`), and `t` cannot be a variable name.
- OCEAN scripts end with `topkMain('proc)` which catches errors and exits; always run with stdin closed (done in `ocean_run.sh`).
