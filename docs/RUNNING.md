# Running on Adroit with Slurm

Submit simulations from an Adroit login node with `sbatch`. OCEAN and Spectre run on allocated compute nodes inside `run7`; the login node handles submission and netlist generation. See Princeton's [first Slurm job guide](https://researchcomputing.princeton.edu/get-started/guide-princeton-clusters/3-first-slurm-job). No visualization-node hop is needed.

## Configure your environment

Clone or copy this repository to any compute-visible directory under your home or scratch space. Commands below run from that repository root. Python 3 and NumPy are needed for netlist generation; the model additionally needs Matplotlib (`requirements.txt`). Use your usual Python environment or a virtual environment.

Create a shell configuration file at a location of your choice, for example `$HOME/.config/topk.env`:

```bash
export CADENCE_PROFILE=/absolute/path/to/cadence-environment.sh
export GPDK045_MODEL=/absolute/path/to/gpdk045.scs
export GPDK045_SECTION=tt
# Optional: location for isolated run directories (default: repository/runs).
export TOPK_RUNS=/scratch/network/your-netid/topk-runs
# Optional: run7 by default; use none only with a working native Cadence installation.
export TOPK_CONTAINER=run7
```

Replace the paths with files you can read on compute nodes and inside the container. The Cadence profile must configure `ocean`, `spectre`, and license access in a noninteractive Bash shell. It must not start an interactive shell. Nothing assumes a particular course directory, username, clone location, or model owner. The supplied `run7` binds home and scratch. The worker feeds a quoted shell script through stdin so settings survive the site launcher's argument handling. Cadence's internal netlist setup cannot handle whitespace in run directories: submission rejects such `TOPK_RUNS` paths. If your repository path has spaces, set `TOPK_RUNS` to a separate shared path without spaces.

Select the file before submitting:

```bash
export TOPK_CONFIG="$HOME/.config/topk.env"
```

The submitter reads that file and records the supported settings in the run directory. It passes settings explicitly **inside** `run7`, so environment forwarding does not depend on container inheritance. `.topk_env` is no longer used. Keep any relative paths in a configuration file out of use; absolute paths survive scheduler working-directory changes.

## Submit a smoke test

```bash
bash tools/run_sweep.sh smoke 1 --time=00:05:00
```

The command prints an absolute run directory and array job ID. Each submission snapshots the scripts, model, and cell netlists, generates benches there, and submits one array task per VDD. Each task has its own simulation directory and log. Nothing writes to the repository's canonical CSV inputs.

```bash
squeue -j JOBID
sacct -j JOBID --format=JobID,State,ExitCode,Elapsed,NodeList
cat /absolute/run/directory/logs/JOBID_0.log
# Cancel only your intended job if needed:
scancel JOBID
```

Success requires `SMOKE PASS`, `TOPK SUCCESS`, a `logs/0.ok` marker, and Slurm state `COMPLETED` with exit code `0:0`. A completion marker is created only after the OCEAN wrapper succeeds. Inspect `simulation/<task>/<bench>/psf/spectre.out` and `simulation/<task>/ocean.log` when troubleshooting. Queue wait is separate from elapsed execution time.

## Sweep measurements

```bash
bash tools/run_sweep.sh razor   4
bash tools/run_sweep.sh scalars 4
bash tools/run_sweep.sh energy  4
bash tools/run_sweep.sh delay   4
```

The second argument caps concurrent array tasks **per submission**. Each task requests one node, one CPU, 4 GB RAM, and two hours by default. Further arguments are passed to `sbatch`, for example `--time=04:00:00`, `--partition=class`, or `--account=...`, according to your allocation. One process runs OCEAN and one Spectre simulation at a time per task. License feature checkout counts depend on the Cadence license configuration; a task count is not a measured license count. Four concurrent submissions with cap four can run sixteen tasks in total. Start small.

Default VDDs are 0.60–1.10 V in 0.05 V steps. Configuration or exported variables can override `VDDS`, `QUICK`, `NADD`, and `PART`:

```bash
export VDDS="0.85 1.00"
export NADD=4
export QUICK=1
bash tools/run_sweep.sh delay 2 --time=00:10:00
bash tools/run_sweep.sh energy 2 --time=00:10:00
unset QUICK
```

`NADD` sets both the generated operand sequence and the energy integration length (default 100). `QUICK=1` reduces delay coverage to three origins, one edge, one background, and makes timing bisection coarser; it does not produce a complete model-ready delay table. Leave it unset for production. `PART=dff|razor|buf|all` selects cell scalar measurements; leave it unset for all. Razor quick mode honors the selected VDD and writes coarse timing scalars.

A full delay sweep has 170 transients per VDD, 1,870 total. The validation account allowed two running jobs in total (`QOSMaxJobsPerUserLimit`); your account limits can differ. Full-sweep elapsed times and license consumption have not been benchmarked. Low VDDs have longer transient windows; measure a representative subset before choosing wall time. Timing scalar bisections also require many transients.

## Collect and validate

Each run's `data/` contains only its own shards. After successful completion, collect the four measurement runs into a **new** directory:

```bash
python3 tools/collect_run.py --output /absolute/path/to/characterization \
  /absolute/razor-run /absolute/scalars-run /absolute/energy-run /absolute/delay-run
python3 tools/verify_data.py --data-dir /absolute/path/to/characterization --characterization-only
```

Collection refuses unfinished tasks, duplicate shard filenames, and an existing destination. It runs `merge_data.py` for you. Quick delay runs intentionally fail the full-coverage verifier. The verifier checks coverage and plausibility; it does not establish physical accuracy.

`e_rec` and `e_recovery_logic` are not measured yet. A reference controller generator and separate diagnostics are described in [RECOVERY.md](RECOVERY.md); its controller-only energy does not fill these full-system model inputs. For model-ready data, add explicitly measured or clearly labeled assumed values at every VDD in `scalars_manual.csv` (`vdd,name,value,unit`), rerun merge, then run verification without `--characterization-only`. Manual values override measured values with the same `(vdd,name)` key. Never silently substitute zero for missing recovery energy.

```bash
python3 tools/merge_data.py --data-dir /absolute/path/to/characterization
python3 tools/verify_data.py --data-dir /absolute/path/to/characterization
```

After reviewing a complete dataset, copy its `delay_table.csv` and `scalars.csv` into repository `data/`, then run `python3 model/run.py`. The committed CSVs initially contain headers only. Definitions and limitations are in [METHODOLOGY.md](METHODOLOGY.md).

## Reference recovery diagnostics

After configuring Cadence, use `VDDS=1.00 NPROT=17 NPEN=2 bash tools/run_sweep.sh recovery 1`. This generates seven controller/restore cases and a separate diagnostic energy CSV. See [RECOVERY.md](RECOVERY.md) for the interface, protocol, and integration limits.

## Custom Razor cell

Export a Spectre subcircuit and all required dependent subcircuits using models available in the configured gpdk045 section (the reference uses `g45n1svt` and `g45p1svt`). Use a unique subcircuit name to avoid clashing with the reference library. The interface needs D, CLK, delayed CLK, RESTORE, Q, shadow Q, ERR, VDD, and VSS. The bench drives delayed CLK; do not generate that delay internally for this characterization.

Set these in your configuration or shell:

```bash
export RAZOR_FILE=/absolute/path/to/custom_razor.scs
export RAZOR_SUBCKT=my_razor
export RAZOR_PINS=d,clk,clkd,restore,q,qs,err,vdd,vss
bash tools/run_sweep.sh razor 1
bash tools/run_sweep.sh scalars 1
```

`RAZOR_PINS` lists **canonical roles in exported positional terminal order**, not the exported terminal names. For an exported order `VSS D CLK CLKD RESTORE Q QS ERR VDD`, use `vss,d,clk,clkd,restore,q,qs,err,vdd`. Each role must occur exactly once. The generator connects these roles to fixed bench signals and metered supplies; the names inside the subcircuit can differ. The custom file is copied into the snapshot; any additional includes must remain accessible on compute nodes.

The functional bench checks early capture, detected late arrival, restore on the following clock, too-late arrival, shadow hold, and arrival-sweep ordering, for both data polarities. Its log ends with `RAZOR_FUNC PASS` or exits with failure. A passing reference cell does not establish compatibility with every exported implementation.

## Remote submission and developer tools

`tools/remote.sh` combines source sync and Slurm submission; it replaces the former `try.sh` development loop. It preserves remote data and never uses `rsync --delete`:

```bash
TOPK_HOST=your-netid@adroit.princeton.edu \
TOPK_RDIR=/absolute/remote/repository \
TOPK_CONFIG=/absolute/remote/topk.env \
bash tools/remote.sh smoke 1 --time=00:05:00
```

The remote configuration file must already exist. `TOPK_HOST` defaults to the SSH alias `adroit`. Results remain in the remote run directory; copy selected logs or CSVs back with `rsync`. This helper requires working SSH authentication and rsync on both machines.

`tools/slurm_job.sh` is the array worker, and `tools/ocean_run.sh` is its container-side launcher. Normally invoke only `run_sweep.sh` or `remote.sh`. `gen_cells.py` and `extract_adder.py` rebuild committed cell files when their sources change. `gen_netlists.py` rebuilds disposable benches; do not edit generated netlists. `tools/ref/` preserves the earlier UltraSim experiment and is outside this Slurm workflow.

## OCEAN conventions

- A bench directory contains `netlist`, `netlistHeader`, `netlistFooter`, and `desvars`; `design()` points to `netlist`.
- OCEAN owns design variables; duplicate netlist `parameters` declarations cause Spectre errors.
- Source energy is `-VDD * integral(i_plus dt)`, with current read using `getData("Vdut:p" ?result "tran")`.
- Scripts end with `topkMain`, which exits nonzero on caught errors. The shell wrapper also requires the explicit success marker to catch load/parse failures.
- stdin is closed for noninteractive execution. Simulation directories are isolated per array task, including cell scalar and Razor runs.

## Validation record

See [SLURM_VALIDATION.md](SLURM_VALIDATION.md) for the actual tested jobs and their limits. Full production sweeps and custom exported cells remain unverified unless that record states otherwise.
