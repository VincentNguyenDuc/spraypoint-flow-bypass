#!/usr/bin/env bash
# The load-aware bypass at packet level: small flows take shortest paths as in the
# shortest-path bypass, and each router measures the small-flow bytes it forwards on each
# port and sprays its hosts' large flows away from the busiest ports (the flow-level
# checker's load-aware bypass, measured instead of known).  Does moving large flows off
# the bypass's links cut the timeouts the bypass causes?
#
# Only the load-aware bypass runs here: the runs with no bypass and with the shortest-path
# bypass are 03's, on the same flows when this runs on the machine that ran 03, which the
# analysis checks.  The settings are a subset of 03's, enough to compare:
# - matchings at f = 1 (the permutation) and f = 0.2, the two patterns where the bypass
#   loses;
# - clique at f = 0.2, where the bypass never loses, to check that load-aware spraying
#   does not cost there;
# - every S, load and seed of 03.
#
# The cheapest runs start first, so results come in early: low load first, and at each
# load the f = 0.2 settings before the permutation.  The permutation at load 0.9 comes
# last; each of those runs takes about 8 GB, so run few at a time
# (./REMOTE.sh start --jobs=3 on a 30 GB server).
#
# 81 runs.
PROGRAM_NAME=tcp-bypass
source "$(dirname "$0")/common.sh"

NETWORK=(--nodes=128 --degree=20 --waypoints=4 --nextHops=2 --hostsPerRouter=6)
WORKLOAD=(--flows=0 --spanMs=4 --releaseDelayUs=1000)
SETTINGS=(clique-0.2 matchings-0.2 matchings-1) # <pattern>-<active fraction>
SMALL_BYTES=(1000 10000 47619)
LOADS=(0.3 0.6 0.9)
SEEDS=(561 562 563)

for load in "${LOADS[@]}"; do
    for setting in "${SETTINGS[@]}"; do
        pattern=${setting%-*}
        active=${setting##*-}
        for seed in "${SEEDS[@]}"; do
            for small in "${SMALL_BYTES[@]}"; do
                run_experiment "load-aware_${setting}_small-${small}_load-${load}_seed-$seed" \
                    "${NETWORK[@]}" "${WORKLOAD[@]}" "--pattern=$pattern" \
                    "--activeFraction=$active" "--smallBytes=$small" "--load=$load" \
                    "--seed=$seed" --bypass=load-aware
            done
        done
    done
done
finish_runs
