#!/usr/bin/env bash
# The load-aware bypass at packet level: small flows take shortest paths as in the
# shortest-path bypass, and each router measures the small-flow bytes it forwards on each
# port and sprays its hosts' large flows away from the busiest ports (the flow-level
# checker's load-aware bypass, measured instead of known).  Does moving large flows off
# the bypass's links cut the timeouts the bypass causes?
#
# A first look, on one seed: the permutation (matchings at f = 1), where the bypass costs,
# at S = 8.3 and 30% and loads 0.3 and 0.6.  Only the load-aware bypass runs here: the
# runs with no bypass and with the shortest-path bypass are 03's, on the same flows when
# this runs on the machine that ran 03, which the analysis checks.
#
# 4 runs.
PROGRAM_NAME=tcp-bypass
source "$(dirname "$0")/common.sh"

NETWORK=(--nodes=128 --degree=20 --waypoints=4 --nextHops=2 --hostsPerRouter=6)
WORKLOAD=(--flows=0 --spanMs=4 --releaseDelayUs=1000)
SMALL_BYTES=(10000 47619)
LOADS=(0.3 0.6)
SEEDS=(561)

for seed in "${SEEDS[@]}"; do
    for small in "${SMALL_BYTES[@]}"; do
        for load in "${LOADS[@]}"; do
            run_experiment "load-aware_matchings-1_small-${small}_load-${load}_seed-$seed" \
                "${NETWORK[@]}" "${WORKLOAD[@]}" --pattern=matchings --activeFraction=1 \
                "--smallBytes=$small" "--load=$load" "--seed=$seed" --bypass=load-aware
        done
    done
done
finish_runs
