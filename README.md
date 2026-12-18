# topk-razor

Voltage overscaling of a 16-bit ripple-carry adder (gpdk045, Spectre, schematic level) at a fixed 5 ns clock, with Razor flip-flops (restore-mux recovery) on the top k sum bits plus the carry-out. Spectre is used to produce a delay table and scalar measurements. The Python model counts replays over a million additions per operand stream and compares each k on energy-delay product.

```
netlists/cells/       extracted 16-bit adder (rca16) and generated standard cells / reference Razor I flop
netlists/reference/   original ADE netlist of the adder testbench
ocean/                OCEAN scripts: smoke, razor_func, delay_table, energy_adder, scalars (docs/RUNNING.md)
tools/                netlist generators, sweep runner, data merge / verification
data/                 Spectre results (delay_table.csv, scalars.csv); data/reference has the earlier adder results
docs/RUNNING.md       Slurm submission, environment configuration, and custom cell validation
docs/METHODOLOGY.md   measurement definitions, data contract, and model limitations
docs/RECOVERY.md      reference recovery controller, diagnostics, and remaining integration
docs/USER_CELLS.md    importing our adder and Razor cell; Razor CLKD schematic edit
model/streams.py      operand stream generators
model/replay.py       delay table loading, VDD interpolation, replay counting
model/edp.py          per-k sizing and EDP metrics
model/run.py          end-to-end run, writes figures/edp_vs_k.png
```

Simulations (Adroit Slurm compute jobs, Spectre only): see `docs/RUNNING.md`. Model: `pip install -r requirements.txt`, then `python model/run.py`.
The adder has 33 input flops (A, B, carry-in); carry-in is a random bit per addition in the operand streams.
