# topk-razor

Voltage overscaling of a 16-bit ripple-carry adder (gpdk045, Spectre, schematic level) at a fixed 5 ns clock, with Razor flip-flops (restore-mux recovery) on the top k sum bits plus the carry-out. Spectre is used to produce a delay table and scalar measurements. The Python model counts replays over a million additions per operand stream and compares each k on energy-delay product.

```
netlists/             exported Spectre testbench netlists
ocean/delay_table.ocn OCEAN sweep that writes data/delay_table.csv
data/                 Spectre results (delay_table.csv, scalars.csv)
model/streams.py      operand stream generators
model/replay.py       delay table loading, VDD interpolation, replay counting
model/edp.py          per-k sizing and EDP metrics
model/run.py          end-to-end run, writes figures/edp_vs_k.png
```

Run: `pip install -r requirements.txt`, then `python model/run.py`.
