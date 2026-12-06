#!/usr/bin/env bash
# Flow completion times with the shortest-path bypass under the paper's traffic patterns.
# Compare with 15-patterns-baseline.sh, which runs the same flows with no bypass.
PROGRAM_NAME=tcp-bypass
source "$(dirname "$0")/common.sh"
source "$ROOT/experiments/15-patterns-settings.sh"

for bypass in shortest; do
    for seed in "${SEEDS[@]}"; do
        for pattern in "${PATTERNS[@]}"; do
            for active in "${ACTIVE[@]}"; do
                for load in "${LOADS[@]}"; do
                    run_experiment "${bypass}_${pattern}-${active}_load-${load}_seed-$seed" \
                        "${NETWORK[@]}" "${WORKLOAD[@]}" "--pattern=$pattern" \
                        "--activeFraction=$active" "--load=$load" "--seed=$seed" "--bypass=$bypass"
                done
            done
        done
    done
done
finish_runs
