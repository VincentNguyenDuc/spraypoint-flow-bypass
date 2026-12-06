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
- **Tests (`test/`):** one folder per test. The verifier compares the core with the paper, without ns-3; `bypass-model` checks the bypass's models on the same tables, and its output is experiment data (`01-bypass-model`, `02-pattern-model`). `load-aware-bypass` is a standalone flow-level comparison, not run by `ctest` or by any experiment: it prints the worst-case ECMP oversubscription with the bypass, and with a load-aware variant in which large flows' spray step avoids the links that small flows use.
- **Experiments (`experiments/`):** one script per experiment; see below.
- **Analysis (`experiments/analysis/`):** `report_figures.py` reads the final data and writes the report's figures and tables, through the loaders and the shared figure style in `common.py`.
- **Report (`report/`):** the LaTeX report.
- `REPRODUCE.sh` runs every step, from building to the report; `REMOTE.sh` runs it on a server over SSH; `cmake/Ns3.cmake` fetches and builds ns-3.

### How experiments run

An experiment is a script that says which runs to do. Data moves one way, from scripts to results to analysis, so analysis can be rerun without rerunning simulations.

- **Scripts (`experiments/NN-*.sh`):** each one is a complete, repeatable experiment, with its settings at the top, numbered in the order to run them. An ns-3 experiment runs every setting twice on the same flows, with no bypass (`--bypass=none`) and with the shortest-path bypass, back to back, so partial results come in pairs. To add an experiment, copy one and change its settings.
- **Shared logic (`experiments/common.sh`):** builds the program and runs the simulations, `JOBS` at a time. It skips finished runs, so an interrupted experiment continues where it stopped.
- **Results (`experiments/results/<machine>/<batch>/<script name>/<run name>/`):** each run's data, with the exact options, commit and machine that produced it. Git ignores them. `<machine>` is `local`, or `remote` for runs from `REMOTE.sh`. A batch is named `<date>_<time>_<code commit>`, where the code commit is the last one to change `src/`, `cmake/`, `CMakeLists.txt`, the numbered experiment scripts, or `test/spraypoint-verifier/` and `test/bypass-model/`. Scripts keep adding to the newest batch for the same code, so a code change starts a new batch and old results never mix with new ones; `NEW_BATCH=1` starts one anyway (`experiments/batch.sh`).
- **Comparing runs:** the same seed and settings give every program the same topology and flows, so differences come from the routing. Compare runs from one batch only: the same seed can give different flows on Mac and Linux, and different code can give different results.

## Experiments

Keep this table in step with the scripts in `experiments/`, which are the source of truth. The flow-level experiments (01, 02) come first: they are quick to read and say what to expect from the ns-3 ones (03, 04).

Unless a note says otherwise, a run has 128 routers of degree 20 with 6 hosts each (inside the paper's modeled regime, d ≥ 2(ln n + 5), §7), 4 waypoints and 2 pointing next hops; 100 Gbps links with 500 ns delay; router queues of 100 packets and host queues of 1,000; flows arriving for 4 ms with a 1 ms release delay, 90% of them small and 10% 1 MB; and a 1 ms minimum TCP retransmission timeout.

| Experiment | What it tests | Traffic | What varies | Seeds | Notes |
| --- | --- | --- | --- | --- | --- |
| `01-bypass-model` | the models of Section 4.2, at flow level without packets | permutation | small-byte share S 0–30%, at 128 and 1,000 routers | 561–563 | not a simulation: runs `bypass-model` on the routing tables, at degree 20 and 64; about an hour, mostly the paper-scale runs |
| `02-pattern-model` | the bypass under the paper's traffic patterns (§9.3), at flow level | clique, hubs, matchings | active fraction f 5–100%; S 0–100%; at 128 and 1,000 routers | 561–563 | not a simulation: runs `bypass-model`, ECMP only, 100 matrices per pattern and f |
| `03-permutation` | H2 in the worst case, and the models against ns-3 | router permutation | S 0.9, 8.3 or 30% (1, 10 or 47.6 KB small flows); load 0.2–0.4 | 561–563 | every router sends to one partner, matching 0 of `01-bypass-model`; 54 runs |
| `04-patterns` | H1 and H2 from uniform to concentrated traffic | clique, hubs, matchings | active fraction f 20 or 100%; S 0.9, 8.3 or 30%; load 0.3, 0.6, 0.9 | 561–563 | S as in `03-permutation`; load is the busiest routers' hosts'; at f = 100% clique and hubs are uniform traffic and matchings a permutation; 324 runs |

Results are not committed. The report's figures and tables come from `experiments/analysis/report_figures.py`, which reads the batches pinned in it. Every sweep is pinned to the final data, `experiments/results/final/`, kept apart from working batches. It combines 03–07 from batch `remote/2026-11-20_150340_453fe48`, Yusong's 08–11 from `remote/2026-11-14_105332_5770a94-yusong`, and 12–13 from `remote/2026-12-05_130000_34e7a9a-dirty`; its `SOURCES.md` explains why they can be mixed. Its experiments ran on the earlier network (256 routers of degree 16, 4 hosts each, below the paper's regime) with the earlier numbering (03–13); their scripts were removed when the experiments were renumbered, and are in the history at commit `55e8c88` (`git show 55e8c88:experiments/`). Since results are not committed, regenerating the figures needs that folder.

## Workflow

`./REPRODUCE.sh` runs everything below in order, from building to the report. The individual steps are:

```bash
cmake -B build                                 # configure
cmake --build build --parallel                 # compile, into build/bin/
ctest --test-dir build -L quick                # fast tests, in seconds
ctest --test-dir build                         # all tests, including the full verifier
JOBS=1 experiments/01-bypass-model.sh           # flow-level model check; each run uses every core
JOBS=1 experiments/02-pattern-model.sh          # the paper's traffic patterns, flow level
JOBS=5 experiments/03-permutation.sh            # permutation around saturation; JOBS runs at once
JOBS=5 experiments/04-patterns.sh               # the same patterns in ns-3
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

The simulator supports `uniform`, `permutation` (cyclic host-ID shift), `router-permutation` (seeded router partners), the paper's router-level `clique`, `hubs`, and `matchings` with `--activeFraction` (`src/spraypoint/router-traffic.h`, shared with `bypass-model`), `hotspot`, and `incast` traffic. Each run's `flows.csv` records every flow's endpoints, size, start and finish times, data retransmissions, and its timeouts counted exactly (`syn_retransmissions` for a lost SYN or SYN-ACK, `data_timeouts` for retransmission-timer firings), and `links.csv` records each port's load and drops.
