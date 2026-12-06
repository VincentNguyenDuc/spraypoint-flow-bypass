#!/usr/bin/env bash
# The paper's three traffic patterns (§9.3) between routers, each with an active fraction
# f of the routers: clique (a random f-fraction send all to all), hubs (an f-fraction
# send to and receive from every router), and matchings (an f-fraction each send to one
# partner).  At f = 1, clique and hubs are uniform traffic and matchings is
# 03-permutation's router permutation, so the runs span uniform to concentrated traffic.
# f starts at 0.2: on 128 routers, 0.1 would leave matchings only 6 router pairs.  Each
# setting runs with no bypass and with the shortest-path bypass, on the same flows.
#
# The load is that of the busiest routers' hosts: the active ones, or the hubs.  It runs
# to 0.9, past where matchings saturate the fabric (about 0.4 at f = 1; see
# 02-pattern-model for each pattern's oversubscription).  Small flows of 47,619 B give
# S = 30%, as in 03-permutation.
PROGRAM_NAME=tcp-bypass
source "$(dirname "$0")/common.sh"

NETWORK=(--nodes=128 --degree=20 --waypoints=4 --nextHops=2 --hostsPerRouter=6)
WORKLOAD=(--flows=0 --spanMs=4 --releaseDelayUs=1000 --smallBytes=47619)
PATTERNS=(clique hubs matchings)
ACTIVE=(0.2 0.5 1)
LOADS=(0.3 0.6 0.9)
SEEDS=(561 562 563)

for seed in "${SEEDS[@]}"; do
    for pattern in "${PATTERNS[@]}"; do
        for active in "${ACTIVE[@]}"; do
            for load in "${LOADS[@]}"; do
                for bypass in none shortest; do
                    run_experiment "${bypass}_${pattern}-${active}_load-${load}_seed-$seed" \
                        "${NETWORK[@]}" "${WORKLOAD[@]}" "--pattern=$pattern" \
                        "--activeFraction=$active" "--load=$load" "--seed=$seed" "--bypass=$bypass"
                done
            done
        done
    done
done
finish_runs
