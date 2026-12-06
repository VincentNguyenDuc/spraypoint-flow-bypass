# CSE 561: Shortest-Path Bypass for Small Flows in Spraypoint

This project tests whether routing small flows on shortest paths, instead of spraying them, lowers their tail latency on the fabric from *RNG: Flat Datacenter Networks at Scale*, and what that costs other traffic.

The repository has four programs:

- **Verifier** (`spraypoint-verifier`): checks that the Spraypoint logic is correct, against the paper.
- **Model check** (`bypass-model`): checks the bypass's models on the same routing tables, without simulating packets: path lengths, shortest-path counts, and worst-case throughput as the small flows' share of bytes grows.
- **TCP experiment** (`tcp-experiment`): an ns-3 simulation measuring flow completion times under default Spraypoint.
- **TCP bypass** (`tcp-bypass`): the same simulation with the small-flow bypass on shortest paths between all routers (`--bypass=shortest`). It also supports `--bypass=adjacent`, the direct link between neighboring routers only, which the report sets aside (Section 5.1) and the experiments no longer run.

**Start with the report, [report/report.pdf](report/report.pdf)**: it explains the project from the beginning and the models. Rebuild it with `latexmk` in `report/`.

The first CMake configure downloads, builds, and installs the pinned official ns-3 under `third_party/`, which takes several minutes and happens once.

## Structure

The code is built in layers around one idea: the Spraypoint logic is independent of the simulator, and each experiment adds only what makes it different.

```mermaid
flowchart TD
    experiments["experiments/<br/>one script per experiment"] --> bypass["src/tcp-bypass/<br/>small-flow bypass"]
    experiments --> tcp
    tests["test/<br/>verifier and other tests"] --> core
    bypass -->|"extends"| tcp["src/tcp/<br/>TCP experiment"]
    tcp --> core["src/spraypoint/<br/>topology and routing tables"]
    tcp --> ns3["ns-3<br/>links, IP, TCP, events"]
```

- **Spraypoint core (`src/spraypoint/`):** builds the random router graph and the spray and pointing tables. It answers one question, "which neighbor is next?", and knows nothing about packets or ns-3.
- **TCP experiment (`src/tcp/`):** connects the core to ns-3. It builds the network, runs TCP flows over it, and records the results: `traffic-pattern` picks each flow's endpoints.
- **TCP bypass (`src/tcp-bypass/`):** the same experiment, except that small flows can skip the spray step. It adds only that routing decision, through the two extension points the TCP experiment offers: `TcpExperiment::CreateRouting` picks each router's routing, and `SpraypointRouting::SelectNextHop` picks a packet's next hop. A new routing variant can follow the same pattern as a separate program.
- **Tests (`test/`):** one folder per test. The verifier compares the core with the paper, without ns-3; `bypass-model` checks the bypass's models on the same tables, and its output is experiment data (`05-bypass-model`). `load-aware-bypass` is a standalone flow-level comparison, not run by `ctest` or by any experiment: it prints the worst-case ECMP oversubscription with the bypass, and with a load-aware variant in which large flows' spray step avoids the links that small flows use.
- **Experiments (`experiments/`):** one script per experiment; see below.
- **Analysis (`experiments/analysis/`):** `report_figures.py` reads the final data and writes the report's figures and tables, through the loaders and the shared figure style in `common.py`.
- **Report (`report/`):** the LaTeX report.
- `REPRODUCE.sh` runs every step, from building to the report; `REMOTE.sh` runs it on a server over SSH; `cmake/Ns3.cmake` fetches and builds ns-3.

### How experiments run

An experiment is a script that says which runs to do. Data moves one way, from scripts to results to analysis, so analysis can be rerun without rerunning simulations.

- **Scripts (`experiments/NN-*.sh`):** each one is a complete, repeatable experiment, numbered in the order to run them. Sweeps that are compared share a `NN-*-settings.sh`, and each has a `-baseline` and a `-bypass` script that run the same flows. To add an experiment, copy one and change its settings.
- **Shared logic (`experiments/common.sh`):** builds the program and runs the simulations, `JOBS` at a time. It skips finished runs, so an interrupted experiment continues where it stopped.
- **Results (`experiments/results/<machine>/<batch>/<script name>/<run name>/`):** each run's data, with the exact options, commit and machine that produced it. Git ignores them. `<machine>` is `local`, or `remote` for runs from `REMOTE.sh`. A batch is named `<date>_<time>_<code commit>`, where the code commit is the last one to change `src/`, `cmake/`, `CMakeLists.txt`, the numbered experiment scripts, or `test/spraypoint-verifier/` and `test/bypass-model/`. Scripts keep adding to the newest batch for the same code, so a code change starts a new batch and old results never mix with new ones; `NEW_BATCH=1` starts one anyway (`experiments/batch.sh`).
- **Comparing runs:** the same seed and settings give every program the same topology and flows, so differences come from the routing. Compare runs from one batch only: the same seed can give different flows on Mac and Linux, and different code can give different results.

## Experiments

Keep this table in step with the scripts in `experiments/`, which are the source of truth. Each simulated experiment has a `-baseline` script (no bypass) and a `-bypass` script (shortest-path bypass) that run the same flows; most also share a `-settings` file.

Unless a note says otherwise, a run has 256 routers of degree 16 with 4 hosts each, 4 waypoints and 2 pointing next hops; 100 Gbps links with 500 ns delay; router queues of 100 packets and host queues of 1,000; flows arriving for 4 ms with a 1 ms release delay, 90% of them 10 KB and 10% 1 MB, so small flows carry f = 8.3% of the bytes; and a 1 ms minimum TCP retransmission timeout.

| Experiment | What it tests | Traffic | What varies | Seeds | Notes |
| --- | --- | --- | --- | --- | --- |
| `03-load-sweep` | H1, H3, and H2 with the default workload | uniform | load 0.1–0.9 | 561–563 | |
| `05-bypass-model` | the models of Section 4.2, at flow level without packets | permutation | small byte share F 0–30%, at 256 and 1,000 routers | 561–563 | not a simulation: runs `bypass-model` on the routing tables, at degree 16 and 64 |
| `06-permutation` | H2 in the worst case, and the models against ns-3 | router permutation | f 8.3, 20, 30%; load 0.1–0.4 | 561–563 | f set by 10, 27.8 or 47.6 KB small flows; every router sends to one partner |
| `09-small-size` | H2 with larger small flows | uniform | 50 or 100 KB small flows (f 31%, 47%); load 0.3–0.7 | 561–563 | a flow counts as small up to its small size |
| `10-websearch` | H2 on a published workload | uniform | small-flow cutoff 10 KB, 100 KB, 1 MB; load 0.3–0.7 | 561–563 | WebSearch flow sizes |
| `11-hadoop` | H2 on a published workload | uniform | the same cutoffs; load 0.3–0.7 | 561–563 | Hadoop flow sizes |
| `12-small-size-extended` | H2 with larger small flows still | uniform | 200 or 500 KB small flows (F 64%, 82%); load 0.3–0.7 | 561–563 | as `09-small-size` |
| `13-all-bypassed` | H2 with every flow bypassed | uniform | load 0.3–0.7 | 561–563 | bypass only: every flow counts as small (F = 100%); `03-load-sweep-baseline` is its baseline |
| `14-pattern-model` | the bypass under the paper's traffic patterns (§9.3), at flow level | clique, hubs, matchings | active fraction a 5–100%; F 0–100%; at 256 and 1,000 routers | 561–563 | not a simulation: runs `bypass-model`, ECMP only, 100 matrices per pattern and a |
| `15-patterns` | H2 between uniform and permutation traffic | clique, hubs, matchings | active fraction a 10, 30, 50%; load 0.3–0.9 | 561–563 | F = 30% (47.6 KB small flows); load is the active routers' hosts' |

Results are not committed. The report's figures and tables come from `experiments/analysis/report_figures.py`, which reads the batches pinned in it. Every sweep is pinned to the final data, `experiments/results/final/`, kept apart from working batches. It combines 03–07 from batch `remote/2026-11-20_150340_453fe48`, Yusong's 08–11 from `remote/2026-11-14_105332_5770a94-yusong`, and 12–13 from `remote/2026-12-05_130000_34e7a9a-dirty`; its `SOURCES.md` explains why they can be mixed. It also holds runs of experiments the report no longer uses (01, 02, 04, 07 and 08), whose scripts have been removed. Since results are not committed, regenerating the figures needs that folder.

## Workflow

`./REPRODUCE.sh` runs everything below in order, from building to the report. The individual steps are:

```bash
cmake -B build                                 # configure
cmake --build build --parallel                 # compile, into build/bin/
ctest --test-dir build -L quick                # fast tests, in seconds
ctest --test-dir build                         # all tests, including the full verifier
JOBS=6 experiments/03-load-sweep-baseline.sh   # JOBS sets how many runs go at once
JOBS=6 experiments/03-load-sweep-bypass.sh     # same flows as the baseline, with the bypass
JOBS=1 experiments/05-bypass-model.sh           # flow-level model check; each run uses every core
JOBS=6 experiments/06-permutation-baseline.sh  # permutation traffic around saturation
JOBS=6 experiments/06-permutation-bypass.sh
JOBS=4 experiments/09-small-size-baseline.sh   # larger small flows
JOBS=4 experiments/09-small-size-bypass.sh
JOBS=6 experiments/10-websearch-baseline.sh    # published flow-size distributions
JOBS=6 experiments/10-websearch-bypass.sh
JOBS=4 experiments/11-hadoop-baseline.sh
JOBS=4 experiments/11-hadoop-bypass.sh
JOBS=4 experiments/12-small-size-extended-baseline.sh  # larger small flows still
JOBS=4 experiments/12-small-size-extended-bypass.sh
JOBS=4 experiments/13-all-bypassed-bypass.sh   # every flow bypassed
JOBS=1 experiments/14-pattern-model.sh          # the paper's traffic patterns, flow level
JOBS=4 experiments/15-patterns-baseline.sh     # the same patterns in ns-3
JOBS=4 experiments/15-patterns-bypass.sh
experiments/analysis/.venv/bin/python experiments/analysis/report_figures.py  # the report's figures and tables
(cd report && latexmk)                         # the report PDF
cmake --build build --target format            # format the C++ code before committing
```

- **Reproduce an experiment:** run its script. It builds what it needs, and rerunning skips finished runs, so an interrupted experiment picks up where it stopped.
- **Regenerate the report's figures and tables:** run `python3 -m venv experiments/analysis/.venv && experiments/analysis/.venv/bin/pip install -r experiments/analysis/requirements.txt` once, then `experiments/analysis/.venv/bin/python experiments/analysis/report_figures.py`. It reads `experiments/results/final/` and writes to `report/figures/` and `report/tables/`.
- **Run on a server:** copy `.env.example` to `.env` and fill in the login, then run `./REMOTE.sh start`. It sends the current commit and runs `./REPRODUCE.sh` there, which keeps going after you disconnect. `./REMOTE.sh status` or `logs` shows its progress, and `./REMOTE.sh fetch` copies the results into `experiments/results/remote/`. The server needs `git`, `cmake`, `make`, a C++ compiler, and `python3` with `venv`, and password logins need `sshpass` locally (`brew install sshpass`).
- **Add an experiment:** copy a script in `experiments/` and change its settings.
- **Add a test:** create `test/<name>/` with a `CMakeLists.txt`, and add it to `test/CMakeLists.txt`.
- **Run with other settings:** pass options to a program in `build/bin/`. `--PrintHelp` lists the options of `tcp-experiment` and `tcp-bypass`, and `--help` lists those of `spraypoint-verifier` and `bypass-model`.

The simulator supports `uniform`, `permutation` (cyclic host-ID shift), `router-permutation` (seeded router partners), the paper's router-level `clique`, `hubs`, and `matchings` with `--activeFraction` (`src/spraypoint/router-traffic.h`, shared with `bypass-model`), `hotspot`, and `incast` traffic. Each run's `flows.csv` records every flow's endpoints, size, start and finish times and data retransmissions, and `links.csv` records each port's load and drops.

## To do

- **Count timeouts exactly.** Timeouts are now inferred from completion time and `data_retransmissions` (`experiments/analysis/common.py`). Per-flow TCP counters of data retransmission timer firings and SYN/SYN-ACK retries would make them exact and tell a timeout from a fast retransmit. Yusong implemented these in commit `4c6baaa` (`src/tcp/tcp-diagnostics.{h,cc}`, removed in `453fe48` so new runs match the existing batches); restoring them means rerunning the sweeps.
