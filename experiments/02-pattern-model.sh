#!/usr/bin/env bash
# The paper's traffic patterns (§9.3) in the flow-level model, with no ns-3: ECMP
# oversubscription under clique, hubs, and matchings as their active fraction f grows,
# with no bypass and with the shortest-path bypass at several small-byte shares S; the
# flow-level view of 04-patterns.  As in
# the paper's Figure 13, 100 random matrices per pattern and f.  Runs at our scale and at
# the paper's; each run takes seconds but uses every core, so leave JOBS at 1.
PROGRAM_NAME=bypass-model
source "$(dirname "$0")/common.sh"

PATTERNS=clique,hubs,matchings
ACTIVE=0.05,0.1,0.15,0.2,0.3,0.4,0.5,0.6,0.7,0.8,0.9,1
# The shares of the ns-3 workloads (1 KB, 10 KB and 47.6 KB small flows in 03 and 04), of
# 100, 200 and 500 KB small flows, and of every flow bypassed.
SHARES=0,0.0089,0.083,0.3,0.47,0.64,0.82,1

for seed in 561 562 563; do
    for network in "128 20" "1000 64"; do
        read -r nodes degree <<< "$network"
        run_experiment "n-${nodes}_d-${degree}_seed-$seed" "--nodes=$nodes" "--degree=$degree" \
            --matchings=0 "--patterns=$PATTERNS" "--activeFractions=$ACTIVE" --matrices=100 \
            "--shares=$SHARES" "--seed=$seed"
    done
done
finish_runs
