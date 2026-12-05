# Settings shared by the extended small-size sweeps, so that their results can be compared.
#
# Continues 09-small-size to larger small flows: 90% of flows at 200 KB or 500 KB, the
# rest at 1 MB, which gives F = 64% and 82%.  A flow counts as small up to its small
# size.  Uniform traffic on the 03-load-sweep network.
NETWORK=(--nodes=256 --degree=16 --waypoints=4 --nextHops=2 --hostsPerRouter=4)
WORKLOAD=(--flows=0 --spanMs=4 --releaseDelayUs=1000 --smallFraction=0.9)
SMALL_BYTES=(200000 500000)
LOADS=(0.3 0.5 0.7)
SEEDS=(561 562 563)
