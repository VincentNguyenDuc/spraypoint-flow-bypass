# Settings for 13-all-bypassed: the 03-load-sweep runs with every flow, small and large,
# counted as small and so sent on shortest paths (F = 100%).  The flows are the same as
# 03-load-sweep's, so 03-load-sweep-baseline.sh is the baseline.
NETWORK=(--nodes=256 --degree=16 --waypoints=4 --nextHops=2 --hostsPerRouter=4)
WORKLOAD=(--flows=0 --spanMs=4 --releaseDelayUs=1000)
LOADS=(0.3 0.5 0.7)
SEEDS=(561 562 563)
