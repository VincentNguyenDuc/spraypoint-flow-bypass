#!/usr/bin/env bash
# Checks the bypass models of the report (report/, Section 5) against the routing tables,
# with no ns-3: shortest distances, edge-disjoint shortest paths, and oversubscription
# under random matchings as the bypassed share S grows, with ECMP and with the LP.  Runs
# at the paper's scale and at ours (02-permutation, 03-patterns); matching 0 of each seed
# is the permutation that 02-permutation simulates.  Each run uses every core, so
# leave JOBS at 1; the paper-scale runs take about 50 minutes each on 16 cores.
PROGRAM_NAME=bypass-model
source "$(dirname "$0")/common.sh"

# S from 0 to 30% in steps of 1%, so the knees (about 5% at the paper's scale and 15% at
# ours) fall on the grid.  awk rather than seq: BSD seq -s leaves a trailing comma.
SHARES=$(awk 'BEGIN { for (i = 0; i <= 30; i++) printf "%s%g", (i ? "," : ""), i / 100 }')

# Our scale first: it takes seconds, while each paper-scale run takes about 50 minutes.
for seed in 561 562 563; do
    run_experiment "n-128_d-20_seed-$seed" --nodes=128 --degree=20 --matchings=10 \
        "--shares=$SHARES" "--seed=$seed"
done
for seed in 561 562 563; do
    run_experiment "n-1000_d-64_seed-$seed" --nodes=1000 --degree=64 --matchings=10 \
        "--shares=$SHARES" "--seed=$seed"
done
finish_runs
