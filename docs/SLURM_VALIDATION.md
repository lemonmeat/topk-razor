# Slurm validation record

Validation was performed on Adroit on December 17, 2026, by connecting through SSH to the login node and submitting `sbatch` arrays with `tools/run_sweep.sh`. Simulations ran on compute nodes through `run7`, using Spectre 21.1, gpdk045 `tt`, and the generated reference cells. No visualization node was used.

| Job | Configuration | Result | Slurm elapsed time |
|---|---|---|---|
| `3546773_0` | Final launcher smoke, 1.00 V | COMPLETED, exit 0:0, `SMOKE PASS` | 33 s |
| `3546757_0` | Smoke, 1.00 V | COMPLETED, exit 0:0, `SMOKE PASS` | 52 s |
| `3546762_0` | Energy, 1.00 V, NADD=4, both streams | COMPLETED, exit 0:0 | 1 min 22 s |
| `3546762_1` | Energy, 1.10 V, NADD=4, both streams | COMPLETED, exit 0:0 | 2 min 19 s |
| `3546764_0` | Cell scalars, 1.00 V, QUICK=1, all parts | COMPLETED, exit 0:0 | 1 min 2 s |
| `3546765_0` | Razor timing/function, 1.00 V, QUICK=1 | COMPLETED, exit 0:0, `RAZOR_FUNC PASS` | 3 min 22 s |
| `3546766_0` | Delay, 1.00 V, QUICK=1, three transients | COMPLETED, exit 0:0 | 2 min 21 s |
| `3546767_0` | Intentional OCEAN error through `topkMain` | FAILED, exit 1:0, as expected | 9 s |

Smoke measured carry-out's last crossing 2.274 ns after launch and adder supply energy 26.29 fJ over the smoke window. These are diagnostic results, not full-workload EDP measurements. Both energy tasks checked their four generated sums per stream without mismatches.

Each task requested one CPU and 4 GB RAM (the intentional error test requested 1 GB). The validation account's Slurm policy limited total concurrent jobs to two; other tasks waited with `QOSMaxJobsPerUserLimit`. License feature checkout counts were not measured. These elapsed times exclude queue waits and are not estimates for full sweeps.

The isolated remote workspace is `/scratch/network/ag0226/topk-slurm-validation/`. Individual run directories retain the source snapshot, generated benches, captured environment paths, scheduler logs, raw simulation results, and output shards. This path records provenance for this experiment; it is not a required setup location. No existing remote checkout or canonical local data CSVs were overwritten.

A path-portability stress test (`3546769_0`) failed in 11 seconds because Cadence internally executes an unquoted `cd` when the run path contains spaces. The submitter now rejects whitespace in `TOPK_RUNS` before submission; select a whitespace-free shared run path even if the repository is elsewhere.

Local regression checks cover custom Razor positional mapping, refusal to collect partial runs, scalar manual-override precedence, shell failure propagation, detection of an OCEAN parse failure that exits zero, and container handoff with spaces in paths. Run them with `python3 -m unittest discover -s tests -v`.

Production VDD sweeps, low-VDD characterization, measured recovery energies, actual license consumption, custom exported-cell functional compatibility, and the optional rsync remote helper remain outside this validation. Quick delay output is intentionally incomplete and cannot pass full model-ready validation.

The four completed measurement runs were collected with `collect_run.py` into a new directory and merged successfully: 36 delay rows and 14 scalar rows (12 characterization scalars at 1.00 V, plus the two additional energy scalars at 1.10 V). All 36 observed outputs had `final_ok=1`. The full-coverage verifier in characterization-only mode returned one expected error (1,654 of 1,690 delay entries absent in quick mode) and two warnings for missing recovery energies. This is evidence that the reduced pipeline executes and incomplete data is rejected, not a model-ready dataset. No recovery values were invented and the model was not run against these partial measurements.

The collected reduced dataset was also copied locally to `runs/slurm-validation/collected/` (git-ignored). Canonical `data/delay_table.csv` and `data/scalars.csv` remain unchanged.

## Reference recovery-controller validation

After explicit approval for the source/netlist transfer, recovery diagnostics were submitted to the separate `topk-recovery-validation` scratch workspace. The first attempt (`3547190_0`) failed before simulation because OCEAN's `desVar()` getter returns strings; the numeric metadata reads were corrected to use `atoi`/`atof`.

The corrected job `3547192_0` completed on `adroit-h11n4` with Slurm exit `0:0` in 68 seconds. Configuration: gpdk045 tt at 1.00 V, NPROT=17, NPEN=2, 5 ns main period, 1.2 ns shadow delay, 3.5 ns control-sample phase. All seven diagnostic cases and 420 sampled waveform checks passed, including closed-loop restore of a reference Razor flop for both data polarities. The task produced `RECOVERY PASS`, `TOPK SUCCESS`, and its completion marker.

Controller supply measurements were 5.882285 fJ/idle cycle and 57.679054 fJ incremental energy for one recovery event over the matched 13-cycle integration windows. These exclude the adder, operand replay registers, clock/error drivers, and full restore/stall fanout; they do not fill `e_rec` or `e_recovery_logic` in the model. See [RECOVERY.md](RECOVERY.md) for the diagnostic data contract and remaining integration.

The result CSV and log are retained locally in `runs/recovery-validation/` (git-ignored). Source snapshot and raw waveforms remain remotely in `/scratch/network/ag0226/topk-recovery-validation/src/runs/recovery-20261217-100832-21qVDE/`.
