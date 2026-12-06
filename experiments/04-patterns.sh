#!/usr/bin/env bash
# The paper's three traffic patterns (§9.3) between routers, each with an active fraction
# f of the routers: clique (a random f-fraction send all to all), hubs (an f-fraction
# send to and receive from every router), and matchings (an f-fraction each send to one
# partner).  f takes the two ends: at f = 1, clique and hubs are uniform traffic and
# matchings is 03-permutation's router permutation; at f = 0.2 the traffic is
# concentrated on a fifth of the routers (0.1 would leave matchings only 6 router pairs
# on 128 routers).  Each setting runs with no bypass and with the shortest-path bypass,
# on the same flows.
#
# The load is that of the busiest routers' hosts: the active ones, or the hubs.  0.3, 0.6
# and 0.9 are below, around and past where the concentrated patterns saturate the fabric
# (matchings at about 0.4; see 02-pattern-model for each pattern's oversubscription).
#
# S takes the same three values as in 03-permutation, set by the small-flow size with 10%
# of flows at 1 MB: 1 KB gives 0.9%, 10 KB (the default) 8.3%, and 47,619 B 30%.
#
# 324 runs.
PROGRAM_NAME=tcp-bypass
source "$(dirname "$0")/common.sh"

NETWORK=(--nodes=128 --degree=20 --waypoints=4 --nextHops=2 --hostsPerRouter=6)
WORKLOAD=(--flows=0 --spanMs=4 --releaseDelayUs=1000)
PATTERNS=(clique hubs matchings)
ACTIVE=(0.2 1)
SMALL_BYTES=(1000 10000 47619)
LOADS=(0.3 0.6 0.9)
SEEDS=(561 562 563)

for seed in "${SEEDS[@]}"; do
    for pattern in "${PATTERNS[@]}"; do
        for active in "${ACTIVE[@]}"; do
            for small in "${SMALL_BYTES[@]}"; do
                for load in "${LOADS[@]}"; do
                    for bypass in none shortest; do
                        run_experiment "${bypass}_${pattern}-${active}_small-${small}_load-${load}_seed-$seed" \
                            "${NETWORK[@]}" "${WORKLOAD[@]}" "--pattern=$pattern" \
                            "--activeFraction=$active" "--smallBytes=$small" "--load=$load" \
                            "--seed=$seed" "--bypass=$bypass"
                    done
                done
            done
        done
    done
done
finish_runs
