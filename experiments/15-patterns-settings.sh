# Settings shared by the traffic-pattern sweeps, so that their results can be compared.
#
# The paper's three traffic patterns (§9.3) between routers, each with an active fraction
# a of the routers: clique (a random a-fraction send all to all), hubs (an a-fraction
# send to and receive from every router), and matchings (an a-fraction each send to one
# partner).  At a = 1, clique and hubs are uniform traffic (03-load-sweep) and matchings
# are 06-permutation's router permutation, so these runs fill in between the two.  The
# load is that of the busiest routers' hosts: the active ones, or the hubs.  Loads run up
# to 0.9, past where matchings saturate the fabric, as 03-load-sweep does for uniform.
#
# Small flows of 47,619 B give F = 30%, the largest share in 06-permutation.  On the
# 03-load-sweep network.
NETWORK=(--nodes=256 --degree=16 --waypoints=4 --nextHops=2 --hostsPerRouter=4)
WORKLOAD=(--flows=0 --spanMs=4 --releaseDelayUs=1000 --smallBytes=47619)
PATTERNS=(clique hubs matchings)
ACTIVE=(0.1 0.3 0.5)
LOADS=(0.3 0.5 0.7 0.9)
SEEDS=(561 562 563)
