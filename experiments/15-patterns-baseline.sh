#!/usr/bin/env bash
# Flow completion times with no bypass under the paper's traffic patterns, across active
# fractions, loads and seeds.
source "$(dirname "$0")/common.sh"
source "$ROOT/experiments/15-patterns-settings.sh"

for seed in "${SEEDS[@]}"; do
    for pattern in "${PATTERNS[@]}"; do
        for active in "${ACTIVE[@]}"; do
            for load in "${LOADS[@]}"; do
                run_experiment "${pattern}-${active}_load-${load}_seed-$seed" "${NETWORK[@]}" \
                    "${WORKLOAD[@]}" "--pattern=$pattern" "--activeFraction=$active" \
                    "--load=$load" "--seed=$seed"
            done
        done
    done
done
finish_runs
