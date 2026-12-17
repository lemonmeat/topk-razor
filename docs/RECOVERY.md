# Reference recovery generator

`tools/gen_recovery.py` generates a reference controller from the same transistor-level gpdk045 gates and `tg_dff` cells used elsewhere in the project. It aggregates 1–17 protected-output errors and schedules a configurable 1–16 cycle recovery interval. This is a control prototype for testing the recovery interface; it is not a complete replaying adder pipeline.

## Interface and sequencing

The generated `recovery_ref` positional interface is:

```text
e0 ... e<NPROT-1> sample reset any_err restore stall replay ready vdd vss
```

A balanced OR tree produces `any_err`. State is captured on rising `sample`, which must occur after shadow capture, XOR detection, and error aggregation settle, and early enough for control signals to meet the next main edge. The testbench uses main period T=5 ns, shadow delay 1.2 ns, and sample phase 3.5 ns after the main edge. These are supplied ideal clocks, not a characterized delay generator.

- `reset` must be asserted across at least one sample edge. It clears state synchronously and suppresses control outputs immediately; `ready` is low during reset. No power-on state is assumed.
- When idle, an error sampled high inserts a token into a one-hot shift register of length `NPEN`.
- `restore` is high during the first recovery interval, requesting that Razor main flops load their shadows at the next main edge.
- `stall` is high for exactly `NPEN` intervals, suppressing new work.
- `replay` is high during the last interval, requesting reissue of saved speculative operands at the next main edge. A datapath must allow this saved-operand load while new issue remains stalled.
- `ready` becomes high after the token drains. It means the controller can accept another qualified error; it does not independently certify a valid architectural output.
- Errors sampled during recovery are ignored, including the sample edge that drains the final token. A producer must obey the stall/replay protocol; the controller is not an error queue.

For `NPEN=2`, an error sampled after main edge C produces:

| Interval after sample | restore | stall | replay | ready | Next main-edge action |
|---|---:|---:|---:|---:|---|
| C | 1 | 1 | 0 | 0 | Restore shadow value |
| C+1 | 0 | 1 | 1 | 0 | Reissue saved operands |
| C+2 | 0 | 0 | 0 | 1 | New work may resume |

For `NPEN=1`, restore and replay are requested together for the next main edge. The controller does not automatically choose NPEN from physical delays; the configured phase and cycle count must be validated at each voltage.

## Generate and run

For an independent subcircuit (include `stdcells.scs` before it):

```bash
python3 tools/gen_recovery.py --nprot 17 --npen 2 --output netlists/tb/recovery_ref.scs
```

For all diagnostic benches:

```bash
python3 tools/gen_netlists.py recovery --nprot 17 --npen 2
```

Using the environment configuration in [RUNNING.md](RUNNING.md), submit diagnostics on Adroit:

```bash
export VDDS="1.00"
export NPROT=17
export NPEN=2
bash tools/run_sweep.sh recovery 1 --time=00:10:00
```

Counts are structural generator settings, captured in the generated netlists; they are not runtime OCEAN overrides. The generator accepts canonical custom Razor pin mapping and cell settings as described in RUNNING.md. Recovery runs default to 1.00 V to provide a small initial test. Select other voltages explicitly. `QUICK` does not shorten these already-small diagnostics.

Seven cases run at each voltage:

1. Idle operation after reset.
2. An error on the first input.
3. An error on the last input.
4. Simultaneous errors coalescing into one recovery.
5. Further errors during recovery without extending it.
6. Reset aborting recovery, followed by a fresh event.
7. A reference Razor flop producing real rising- and falling-data capture errors and being restored by the controller.

OCEAN checks every scheduled control interval against generated expectations, and checks Q/QS in the Razor case. The last case connects `restore` back to the Razor flop; synthetic cases exercise the rest of the error tree. Each control output has a 5 fF test load. The Razor case uses Q/QS/ERR loads of 5/2/2 fF. Full fanout to 33 input registers and all output restore pins is not modeled. The log must end in `RECOVERY PASS` and `TOPK SUCCESS`; any waveform mismatch fails the Slurm task.

## Diagnostic energy contract

The run writes a separate `recovery_<vdd>.csv`:

```text
vdd,nprot,npen,t_sample_ns,window_cycles,e_ctrl_idle_fj_per_cycle,e_ctrl_event_fj
```

`e_ctrl_idle_fj_per_cycle` is controller supply energy in the idle case divided by the integration-window cycle count. `e_ctrl_event_fj` is the difference between the first-input single-event case and idle case over equal windows. The window begins at 2T and ends at `(NCYC+1)T`, including the complete event and drain. The event difference is signed and is not clamped. Investigate a negative or unexpectedly small difference before interpreting it.

Only `Vctrl` is metered. Ideal error, clock, and reset drivers are outside that supply; the Razor flop uses a separate supply. These measurements depend on NPROT, NPEN, phase, and output loads. They are deliberately not exported as the model's `e_rec` or `e_recovery_logic`. `collect_run.py` can retain these raw CSVs, while `merge_data.py` leaves them outside the scalar table.

To obtain model-ready recovery energies, the next implementation must connect saved-operand registers, input hold/reissue selection, all protected restore loads, commit qualification, and the actual adder. Measure ordinary controller overhead and incremental whole-pipeline recovery energy without double counting the existing adder/register/Razor terms. The current model would also need a policy for the controller's dependence on k and NPEN.

## Validation status

Local gate-connectivity tests exercise 1, 3, and 17 error inputs with 1, 2, and 5 penalty cycles; they check reset, both endpoints of the error tree, coalescing, busy behavior, and abstract Razor restoration. These establish Boolean sequencing, not analog timing or energy. Run with `python3 -m unittest discover -s tests -v`.

Spectre/Slurm validation passed on December 17, 2026: job `3547192_0` completed with exit `0:0` in 68 seconds on `adroit-h11n4`. At 1.00 V, with NPROT=17, NPEN=2, and a 3.5 ns sample phase, all seven cases passed: 56 control checks per synthetic case and 84 control/Q/QS checks in the actual Razor case, totaling 420 checks.

The controller-only energy result was 5.882285 fJ per idle cycle and 57.679054 fJ incremental energy per single-event case over the 13-cycle window. The raw CSV and scheduler log are saved locally under `runs/recovery-validation/` (git-ignored). The remote source snapshot and raw waveforms remain under `/scratch/network/ag0226/topk-recovery-validation/src/runs/recovery-20261217-100832-21qVDE/`; this is validation provenance, not a required installation path.

This establishes analog sequencing for that configuration at 1.00 V. Other voltages, protected-output counts, penalty lengths, full output fanout, and an integrated replaying adder remain unverified. These controller-only numbers must not be substituted for full-system recovery energies.
