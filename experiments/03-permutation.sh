#!/usr/bin/env bash
# The worst case for the bypass, and the models against ns-3: every router's hosts send
# only to one partner router's hosts, in the same random matching as matching 0 of
# 01-bypass-model.sh, so the flow-level predictions line up pair by pair.  Each setting
# runs with no bypass and with the shortest-path bypass, on the same flows.
#
# Each router's 6 hosts offer load x 6/20 of its fabric rate, so the busiest ECMP link
# saturates near load (20/6) / r: about 0.4 with no bypass, and 0.26 with the bypass at
# S = 30%.  The loads straddle that knee.
#
# S is the small flows' share of bytes, 0.9 b / (0.9 b + 100 KB) for small flows of b
# bytes and 10% of flows at 1 MB: 10 KB gives 8.3% and 47,619 B gives 30%, either side
# of the model's knee at about 10-15% on this network.
PROGRAM_NAME=tcp-bypass
source "$(dirname "$0")/common.sh"

NETWORK=(--nodes=128 --degree=20 --waypoints=4 --nextHops=2 --hostsPerRouter=6)
WORKLOAD=(--flows=0 --spanMs=4 --releaseDelayUs=1000 --pattern=router-permutation)
SMALL_BYTES=(10000 47619)
LOADS=(0.2 0.3 0.4)
SEEDS=(561 562 563)

for seed in "${SEEDS[@]}"; do
    for small in "${SMALL_BYTES[@]}"; do
        for load in "${LOADS[@]}"; do
            for bypass in none shortest; do
                run_experiment "${bypass}_small-${small}_load-${load}_seed-$seed" "${NETWORK[@]}" \
                    "${WORKLOAD[@]}" "--smallBytes=$small" "--load=$load" "--seed=$seed" \
                    "--bypass=$bypass"
            done
        done
    done
done
finish_runs
