#!/usr/bin/env bash
# Reproduces everything from a fresh clone: builds the programs, runs all tests, runs
# every experiment, and writes the report's figures and tables.
#
# It stops at the first failure.  Rerunning is safe and continues where it stopped,
# since finished experiment runs are skipped, unless the code changed or NEW_BATCH=1
# is set: then it starts a new batch of results (see experiments/batch.sh).  The first build also fetches and builds
# ns-3, and the load sweeps take hours one run at a time.  Set JOBS to run several at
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

# Add new experiments here.
step "Experiments"
experiments/03-load-sweep-baseline.sh
experiments/03-load-sweep-bypass.sh
# Some of these runs need 6-8 GB each, so at most 4 run at once.
BIG_JOBS=$((${JOBS:-1} < 4 ? ${JOBS:-1} : 4))
# Each run of the model check already uses every core.
JOBS=1 experiments/05-bypass-model.sh
experiments/06-permutation-baseline.sh
experiments/06-permutation-bypass.sh
JOBS=$BIG_JOBS experiments/07-share-sweep-baseline.sh
JOBS=$BIG_JOBS experiments/07-share-sweep-bypass.sh
# Runs with many small flows need up to 10 GB each, so at most 2 run at once.
HUGE_JOBS=$((${JOBS:-1} < 2 ? ${JOBS:-1} : 2))
JOBS=$HUGE_JOBS experiments/08-small-fraction-baseline.sh
JOBS=$HUGE_JOBS experiments/08-small-fraction-bypass.sh
JOBS=$BIG_JOBS experiments/09-small-size-baseline.sh
JOBS=$BIG_JOBS experiments/09-small-size-bypass.sh
experiments/10-websearch-baseline.sh
experiments/10-websearch-bypass.sh
JOBS=$BIG_JOBS experiments/11-hadoop-baseline.sh
JOBS=$BIG_JOBS experiments/11-hadoop-bypass.sh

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
