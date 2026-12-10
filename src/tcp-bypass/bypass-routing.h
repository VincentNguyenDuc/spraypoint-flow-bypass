#ifndef RNG_BYPASS_ROUTING_H
#define RNG_BYPASS_ROUTING_H

#include "shortest-paths.h"
#include "tcp/spraypoint-routing.h"

#include "ns3/nstime.h"

#include <cstdint>
#include <unordered_map>
#include <vector>

namespace rng
{

enum class BypassMode
{
    NONE,       // every packet follows Spraypoint
    ADJACENT,   // small flows take the direct link between neighboring routers
    SHORTEST,   // small flows take shortest paths between all routers
    LOAD_AWARE, // SHORTEST, and large flows spray away from the ports small flows load
};

// How a LOAD_AWARE router measures its ports.
struct LoadAwareOptions
{
    ns3::Time window{ns3::MicroSeconds(50)}; // how often the spray weights are recomputed
    double linkBitsPerSecond{100e9};
};

// Spraypoint routing that lets small flows skip the spray step.  Unmarked packets
// follow Spraypoint, except in LOAD_AWARE mode.
//
// LOAD_AWARE is the flow-level checker's load-aware bypass, measured instead of
// known: each router counts the small-flow bytes it forwards on each fabric port
// and the large bytes its hosts send, and at the end of every window water-fills
// the large bytes over its ports, so that a port busy with small flows gets less
// large traffic.  A large flow picks its first hop with those weights when its
// first packet arrives and keeps it, so TCP sees no reordering from the weights
// changing.  Hops after the first follow Spraypoint's pointing table as usual.
class BypassRouting : public SpraypointRouting
{
  public:
    static ns3::TypeId GetTypeId();

    // tables and paths must outlive this object; all routers share one copy.
    BypassRouting(const Spraypoint& tables,
                  uint32_t router,
                  BypassMode mode,
                  const ShortestPaths& paths,
                  const LoadAwareOptions& loadAware = {});

  protected:
    uint32_t SelectNextHop(uint32_t destinationRouter,
                           uint32_t flow,
                           bool small,
                           bool fromHost) const override;
    void NotifyForward(uint32_t next, bool small, bool fromHost, uint64_t bytes) override;

  private:
    uint32_t WeightedSprayHop(uint32_t destinationRouter, uint32_t flow) const;
    void UpdateWeights();

    BypassMode m_mode;
    const ShortestPaths& m_paths;
    LoadAwareOptions m_loadAware;
    const std::vector<uint32_t>& m_neighbors; // sorted
    // This window's counts: small-flow bytes per port, and large bytes from hosts.
    std::vector<uint64_t> m_smallBytes;
    uint64_t m_largeBytes{0};
    std::vector<double> m_cumulativeWeights; // over m_neighbors, ending at 1
    mutable std::unordered_map<uint32_t, uint32_t> m_firstHops; // large flow hash to neighbor
};

} // namespace rng

#endif // RNG_BYPASS_ROUTING_H
