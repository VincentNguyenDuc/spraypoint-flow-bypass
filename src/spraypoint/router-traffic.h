#ifndef RNG_ROUTER_TRAFFIC_H
#define RNG_ROUTER_TRAFFIC_H

#include <cstdint>
#include <random>
#include <string>
#include <utility>
#include <vector>

namespace rng
{

// The paper's three basic traffic patterns (§9.3), between ToRs, each with an active
// fraction f of the routers, as the paper calls it:
//
// - clique:    a random f-fraction of the routers send to each other, all to all.
// - hubs:      a random f-fraction of the routers are hubs, which send to and receive
//              from every other router; routers that are not hubs do not talk.
// - matchings: a random f-fraction of the routers each send to one partner among them,
//              a random permutation with no fixed points, as in RandomMatching.
//
// As in the paper, every router pair with traffic carries the same demand, scaled so
// that the busiest routers send and receive at their full rate.  At f = 1, clique is
// uniform traffic, and matchings is RandomMatching(nodes, seed) itself, the pairs of
// the router-permutation pattern.  Shared by the flow-level model and the simulator, so
// both see the same pairs for the same seed.
enum class RouterTrafficKind
{
    CLIQUE,
    HUBS,
    MATCHINGS,
};

// One router pair's demand, as a fraction of a router's full rate.
struct RouterDemand
{
    uint32_t source;
    uint32_t destination;
    double amount;
};

class RouterTraffic
{
  public:
    // Throws on an unknown name.
    static RouterTrafficKind ParseKind(const std::string& name);
    static const char* KindName(RouterTrafficKind kind);

    // Picks round(activeFraction * nodes) active routers, at least two (one hub).
    RouterTraffic(RouterTrafficKind kind, uint32_t nodes, double activeFraction, uint64_t seed);

    RouterTrafficKind Kind() const;
    // The active routers, in increasing order.
    const std::vector<uint32_t>& Active() const;

    // Every router pair with traffic.
    std::vector<RouterDemand> Demands() const;
    // The total demand as a share of every router sending at its full rate:
    // the sum of Demands() over the number of routers.
    double TotalShare() const;
    // One router pair, with probability proportional to its demand.
    std::pair<uint32_t, uint32_t> Select(std::mt19937_64& random) const;

  private:
    RouterTrafficKind m_kind;
    uint32_t m_nodes;
    std::vector<uint32_t> m_active;
    std::vector<bool> m_isActive;
    std::vector<uint32_t> m_inactive; // hubs: the routers that are not hubs
    std::vector<uint32_t> m_partner;  // matchings: each active router's destination
};

} // namespace rng

#endif // RNG_ROUTER_TRAFFIC_H
