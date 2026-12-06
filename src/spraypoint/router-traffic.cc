#include "router-traffic.h"

#include "hash.h"
#include "matching.h"

#include <algorithm>
#include <cmath>
#include <numeric>
#include <stdexcept>

namespace rng
{

RouterTrafficKind
RouterTraffic::ParseKind(const std::string& name)
{
    if (name == "clique")
    {
        return RouterTrafficKind::CLIQUE;
    }
    if (name == "hubs")
    {
        return RouterTrafficKind::HUBS;
    }
    if (name == "matchings")
    {
        return RouterTrafficKind::MATCHINGS;
    }
    throw std::invalid_argument("unknown router traffic " + name +
                                "; use clique, hubs, or matchings");
}

const char*
RouterTraffic::KindName(RouterTrafficKind kind)
{
    switch (kind)
    {
    case RouterTrafficKind::CLIQUE:
        return "clique";
    case RouterTrafficKind::HUBS:
        return "hubs";
    default:
        return "matchings";
    }
}

RouterTraffic::RouterTraffic(RouterTrafficKind kind,
                             uint32_t nodes,
                             double activeFraction,
                             uint64_t seed)
    : m_kind(kind),
      m_nodes(nodes),
      m_isActive(nodes, false)
{
    if (nodes < 2)
    {
        throw std::invalid_argument("router traffic needs at least two routers");
    }
    if (!std::isfinite(activeFraction) || activeFraction <= 0 || activeFraction > 1)
    {
        throw std::invalid_argument("activeFraction must be above 0 and at most 1");
    }
    const uint32_t least = kind == RouterTrafficKind::HUBS ? 1 : 2;
    const auto count =
        std::clamp<uint32_t>(static_cast<uint32_t>(std::lround(activeFraction * nodes)),
                             least,
                             nodes);

    // The first count routers of a random order, sorted, so that a = 1 keeps every
    // router in its own place.
    std::vector<uint32_t> order(nodes);
    std::iota(order.begin(), order.end(), 0);
    std::mt19937_64 random(Key(seed, 0x7a11, 0x5e7));
    std::shuffle(order.begin(), order.end(), random);
    m_active.assign(order.begin(), order.begin() + count);
    std::sort(m_active.begin(), m_active.end());
    for (auto router : m_active)
    {
        m_isActive[router] = true;
    }
    for (uint32_t router = 0; router < nodes; ++router)
    {
        if (!m_isActive[router])
        {
            m_inactive.push_back(router);
        }
    }
    if (kind == RouterTrafficKind::MATCHINGS)
    {
        // A matching over the active routers' indices: at a = 1, RandomMatching itself.
        const auto matching = RandomMatching(count, seed);
        m_partner.assign(nodes, nodes);
        for (uint32_t i = 0; i < count; ++i)
        {
            m_partner[m_active[i]] = m_active[matching[i]];
        }
    }
}

RouterTrafficKind
RouterTraffic::Kind() const
{
    return m_kind;
}

const std::vector<uint32_t>&
RouterTraffic::Active() const
{
    return m_active;
}

std::vector<RouterDemand>
RouterTraffic::Demands() const
{
    std::vector<RouterDemand> demands;
    const auto k = static_cast<uint32_t>(m_active.size());
    switch (m_kind)
    {
    case RouterTrafficKind::CLIQUE:
        // Each member sends its full rate, split evenly over the other members.
        for (auto s : m_active)
        {
            for (auto t : m_active)
            {
                if (s != t)
                {
                    demands.push_back({s, t, 1.0 / (k - 1)});
                }
            }
        }
        break;
    case RouterTrafficKind::HUBS:
        // A hub sends to and receives from all n - 1 others at its full rate; the
        // others carry a hub's share of 1 / (n - 1) per hub.
        for (uint32_t s = 0; s < m_nodes; ++s)
        {
            for (uint32_t t = 0; t < m_nodes; ++t)
            {
                if (s != t && (m_isActive[s] || m_isActive[t]))
                {
                    demands.push_back({s, t, 1.0 / (m_nodes - 1)});
                }
            }
        }
        break;
    case RouterTrafficKind::MATCHINGS:
        for (auto s : m_active)
        {
            demands.push_back({s, m_partner[s], 1.0});
        }
        break;
    }
    return demands;
}

double
RouterTraffic::TotalShare() const
{
    const double n = m_nodes;
    const double k = static_cast<double>(m_active.size());
    if (m_kind == RouterTrafficKind::HUBS)
    {
        // Pairs from a hub, k (n - 1), plus pairs from a non-hub to a hub, (n - k) k,
        // each at 1 / (n - 1).
        return (k * (n - 1) + (n - k) * k) / (n - 1) / n;
    }
    return k / n;
}

std::pair<uint32_t, uint32_t>
RouterTraffic::Select(std::mt19937_64& random) const
{
    const auto k = static_cast<uint32_t>(m_active.size());
    std::uniform_int_distribution<uint32_t> pickActive(0, k - 1);
    switch (m_kind)
    {
    case RouterTrafficKind::CLIQUE: {
        const auto s = pickActive(random);
        std::uniform_int_distribution<uint32_t> pickOther(0, k - 2);
        auto t = pickOther(random);
        if (t >= s)
        {
            ++t;
        }
        return {m_active[s], m_active[t]};
    }
    case RouterTrafficKind::HUBS: {
        // Every pair has the same demand, so pick a pair uniformly: k (n - 1) pairs
        // start at a hub, and (n - k) k go from a non-hub to a hub.
        const double fromHub = static_cast<double>(k) * (m_nodes - 1);
        const double toHub = static_cast<double>(m_nodes - k) * k;
        std::uniform_real_distribution<double> side(0.0, fromHub + toHub);
        if (side(random) < fromHub)
        {
            const auto s = m_active[pickActive(random)];
            std::uniform_int_distribution<uint32_t> pickOther(0, m_nodes - 2);
            auto t = pickOther(random);
            if (t >= s)
            {
                ++t;
            }
            return {s, t};
        }
        std::uniform_int_distribution<uint32_t> pickInactive(0, m_nodes - k - 1);
        const auto s = m_inactive[pickInactive(random)];
        return {s, m_active[pickActive(random)]};
    }
    default: {
        const auto s = m_active[pickActive(random)];
        return {s, m_partner[s]};
    }
    }
}

} // namespace rng
