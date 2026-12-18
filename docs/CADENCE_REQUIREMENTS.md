# What the scripts need from Cadence

The flow runs OCEAN and Spectre in batch on netlists already in this repository. It does **not** open Virtuoso or read a `cds.lib`, OpenAccess library, schematic, or ADE state. Job submission is covered in [RUNNING.md](RUNNING.md).

## Required

| Need | Exact requirement | Set with |
|---|---|---|
| Cadence environment | A Bash script that puts `ocean` and `spectre` on `PATH` and sets up licensing. It must work noninteractively, and no command in it may fail: it is sourced under `set -eo pipefail`. | `CADENCE_PROFILE` |
| Licenses | OCEAN and Spectre must be able to check out licenses from a compute node. Each running array task runs one OCEAN process and one Spectre simulation at a time. The license features and counts used have not been measured. | `CADENCE_PROFILE` |
| Device models | The gpdk045 Spectre model file (`gpdk045.scs`), plus every file it includes. | `GPDK045_MODEL` |
| Model section | A section name that exists in that file. The default is `tt`. The original ADE netlist used `mc`, so results from the two are not directly comparable. | `GPDK045_SECTION` |
| Runtime | `run7` on the compute node, or `none` if Cadence runs there natively. | `TOPK_CONTAINER` |

Use absolute paths that are readable on the login node, on compute nodes, and inside the container. The run directory (`TOPK_RUNS`) must be on shared storage with no whitespace in its path.

The models must define `g45n1svt` and `g45p1svt`, the only two transistor types used. They must accept the layout parameters in the extracted adder (`nf as ad ps pd nrd nrs sa sb sd sca scb scc m`).

The validated setup is Spectre 21.1 with gpdk045 `tt`, inside `run7` on Adroit. Other versions are untested here.

## Already in the repository

| Item | File |
|---|---|
| Extracted 16-bit adder, with parasitic capacitance | `netlists/cells/rca16.scs` |
| Gates, DFF, padding buffer, reference Razor flop | `netlists/cells/stdcells.scs` |
| Testbenches, stimuli, recovery controller | Generated for each run by `tools/gen_netlists.py` |

The scripts set the analyses, design variables, and temperature (27 °C). With the reference Razor flop, **nothing needs to be exported from Virtuoso**.

## Optional: your own Razor flop

Export a Spectre netlist of the cell and set `RAZOR_FILE`, `RAZOR_SUBCKT`, and `RAZOR_PINS`. The file must:

- Contain the cell's `subckt` and every subcircuit it uses, in Spectre syntax.
- Have these nine pins, in any order: D, CLK, delayed CLK, RESTORE, Q, shadow Q, ERR, VDD, VSS. `RAZOR_PINS` gives their roles in exported order, for example `vss,d,clk,clkd,restore,q,qs,err,vdd`. Optional extras: `rbar` for an active-low error-latch reset, which the benches pulse each cycle, and `nc` for outputs left unconnected. See [USER_CELLS.md](USER_CELLS.md).
- Use the VDD and VSS pins for all power. The benches do not drive a global `vdd!`, and current that bypasses the VDD pin is not metered.
- Capture on rising CLK and rising delayed CLK, with RESTORE and ERR active high. The bench supplies the delayed clock.
- Use only subcircuit names not already in `stdcells.scs`: `inv`, `nand2`, `tgate`, `xor2`, `mux2`, `tg_dff`, `padbuf`, `razor_ff`.
- Omit testbench content: model includes, supplies, stimuli, analyses, and top-level `parameters` named like bench variables (`VDD`, `T`, `tD`, and so on).

Run the `razor` sweep first. It must end in `RAZOR_FUNC PASS`.

## Optional: a different adder

For our own adder export, use `tools/import_user_cells.py` ([USER_CELLS.md](USER_CELLS.md)). For an adder with the reference interface, netlist the testbench in ADE with the adder's `av_extracted` view, replace `netlists/reference/16bit_adder.scs`, and run `python3 tools/extract_adder.py`. The script and benches expect:

- Subcircuit name `ece462_16bit_adder_var1_av_extracted`; otherwise change `OLD` in the script.
- Pin order `A<15:0> B<15:0> Ci Co<15> S<15:0>`, most significant bit first.
- Supply on global `vdd!`, which becomes the pin `VDDA`, and ground on global node `0`.

## Check the setup

Run this on a compute node, with `TOPK_CONFIG` pointing to your configuration file. For a native installation, omit `run7`.

```bash
source "$TOPK_CONFIG"
run7 bash -s <<EOF
set -eo pipefail
source "$CADENCE_PROFILE"
command -v ocean
command -v spectre
spectre -W
grep -nE "^[[:space:]]*section[[:space:]]+${GPDK045_SECTION:-tt}([[:space:]]|\$)" "$GPDK045_MODEL"
EOF
```

It should print both tool paths, the Spectre version, and the matching section line. Then test licensing, models, and netlists together from the login node:

```bash
bash tools/run_sweep.sh smoke 1 --time=00:05:00
```

The task log must contain `SMOKE PASS` and `TOPK SUCCESS`.

## Not covered

`tools/ref/` is the earlier UltraSim experiment. It additionally needs `ultrasim` and `simvisdbutil`, has hard-coded user paths, and is not used by this flow.
