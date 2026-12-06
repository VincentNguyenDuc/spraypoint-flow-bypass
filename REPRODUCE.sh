#!/usr/bin/env bash
# Reproduces everything from a fresh clone: builds the programs, runs all tests, runs
# every experiment, and writes the report's figures and tables.
#
# It stops at the first failure.  Rerunning is safe and continues where it stopped,
# since finished experiment runs are skipped, unless the code changed or NEW_BATCH=1
# is set: then it starts a new batch of results (see experiments/batch.sh).  The first build also fetches and builds
# ns-3, and the ns-3 experiments take hours one run at a time.  Set JOBS to run several at
# once, after checking that the machine has the memory: see each run's resources.log.
set -euo pipefail

cd "$(dirname "$0")"
ROOT=$PWD
# Every experiment below writes to this batch: see experiments/batch.sh.
source experiments/batch.sh
echo "Results: ${BATCH_DIR#"$ROOT/"}"

step() {
    echo
    echo "=== [$(date '+%H:%M:%S')] $1"
}

step "Build"
cmake -B build
cmake --build build --parallel

step "Tests"
ctest --test-dir build --output-on-failure

# Add new experiments here.  The flow-level checks come first: each run already uses every
# core, and together they take about an hour, mostly 01's paper-scale runs.  The ns-3 runs need about 4 GB each; set JOBS to match the
# machine's memory.
step "Experiments"
JOBS=1 experiments/01-bypass-model.sh
JOBS=1 experiments/02-pattern-model.sh
experiments/03-permutation.sh
experiments/04-patterns.sh

if [ ! -x experiments/analysis/.venv/bin/python ]; then
    python3 -m venv experiments/analysis/.venv
    experiments/analysis/.venv/bin/pip install --quiet -r experiments/analysis/requirements.txt
fi

step "Report"
# The report's figures and tables come from the batches pinned in report_figures.py.
experiments/analysis/.venv/bin/python experiments/analysis/report_figures.py
if command -v latexmk > /dev/null; then
    (cd report && latexmk -interaction=nonstopmode)
else
    echo "latexmk not found; skipping the report PDF"
fi

step "Done"
echo "Results are in ${BATCH_DIR#"$ROOT/"}/."
