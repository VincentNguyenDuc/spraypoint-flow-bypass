#!/usr/bin/env bash
# Flow completion times with every flow on the shortest-path bypass, across loads and
# seeds.  Compare with 03-load-sweep-baseline.sh, which runs the same flows with no bypass.
PROGRAM_NAME=tcp-bypass
source "$(dirname "$0")/common.sh"
source "$ROOT/experiments/13-all-bypassed-settings.sh"

for seed in "${SEEDS[@]}"; do
    for load in "${LOADS[@]}"; do
        run_experiment "shortest_load-${load}_seed-$seed" "${NETWORK[@]}" "${WORKLOAD[@]}" \
            "--load=$load" "--seed=$seed" "--bypass=shortest" "--smallThreshold=1000000"
    done
done
finish_runs
