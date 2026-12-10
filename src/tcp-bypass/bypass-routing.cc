#include "bypass-routing.h"

#include "spraypoint/hash.h"

#include "ns3/simulator.h"

#include <algorithm>

using namespace ns3;

namespace rng
{

TypeId
BypassRouting::GetTypeId()
{
    static TypeId tid =
        TypeId("rng::BypassRouting").SetParent<SpraypointRouting>().SetGroupName("Internet");
    return tid;
}

BypassRouting::BypassRouting(const Spraypoint& tables,
                             uint32_t router,
                             BypassMode mode,
                             const ShortestPaths& paths,
                             const LoadAwareOptions& loadAware)
    : SpraypointRouting(tables, router),
      m_mode(mode),
      m_paths(paths),
      m_loadAware(loadAware),
      m_neighbors(tables.GetGraph()[router]),
      m_smallBytes(m_neighbors.size(), 0)
{
    // Until the first window ends, spray evenly, as Spraypoint does.
    for (size_t k = 0; k < m_neighbors.size(); ++k)
    {
        m_cumulativeWeights.push_back(static_cast<double>(k + 1) / m_neighbors.size());
    }
    if (m_mode == BypassMode::LOAD_AWARE)
    {
        Simulator::Schedule(m_loadAware.window, &BypassRouting::UpdateWeights, this);
    }
}

uint32_t
BypassRouting::SelectNextHop(uint32_t destinationRouter,
                             uint32_t flow,
                             bool small,
                             bool fromHost) const
{
    if (small && (m_mode == BypassMode::SHORTEST || m_mode == BypassMode::LOAD_AWARE))
    {
        return m_paths.NextHop(GetRouter(), destinationRouter, flow);
    }
    if (small && m_mode == BypassMode::ADJACENT && fromHost &&
        GetTables().Adjacent(GetRouter(), destinationRouter))
    {
        return destinationRouter;
    }
    if (!small && fromHost && m_mode == BypassMode::LOAD_AWARE)
    {
        return WeightedSprayHop(destinationRouter, flow);
    }
    return SpraypointRouting::SelectNextHop(destinationRouter, flow, small, fromHost);
}

uint32_t
BypassRouting::WeightedSprayHop(uint32_t destinationRouter, uint32_t flow) const
{
    const auto pinned = m_firstHops.find(flow);
    if (pinned != m_firstHops.end())
    {
        return pinned->second;
    }
    // A uniform draw in [0, 1) from the flow's hash, so a run is deterministic.
    const double draw =
        static_cast<double>(Key(0x6a09e667f3bcc908ULL, GetRouter(), destinationRouter, flow) >> 11) *
        0x1.0p-53;
    const auto index = std::min<size_t>(
        std::upper_bound(m_cumulativeWeights.begin(), m_cumulativeWeights.end(), draw) -
            m_cumulativeWeights.begin(),
        m_neighbors.size() - 1);
    m_firstHops.emplace(flow, m_neighbors[index]);
    return m_neighbors[index];
}

void
BypassRouting::NotifyForward(uint32_t next, bool small, bool fromHost, uint64_t bytes)
{
    if (m_mode != BypassMode::LOAD_AWARE)
    {
        return;
    }
    if (small)
    {
        const auto port = std::lower_bound(m_neighbors.begin(), m_neighbors.end(), next);
        m_smallBytes[port - m_neighbors.begin()] += bytes;
    }
    else if (fromHost)
    {
        m_largeBytes += bytes;
    }
}

void
BypassRouting::UpdateWeights()
{
    // Loads in links' worth over the window that just ended.
    const double capacity = m_loadAware.linkBitsPerSecond / 8 * m_loadAware.window.GetSeconds();
    const auto ports = m_neighbors.size();
    std::vector<double> small(ports);
    for (size_t k = 0; k < ports; ++k)
    {
        small[k] = m_smallBytes[k] / capacity;
    }
    // With no large bytes measured, the next large flows go to the least loaded ports.
    const double large = std::max(m_largeBytes / capacity, 1e-9);

    // Water-filling, as SprayAmounts in the flow-level checker: raise a level over the
    // ports' small loads until the large bytes fill the space beneath it.
    auto sorted = small;
    std::sort(sorted.begin(), sorted.end());
    double level = 0;
    double sum = 0;
    for (size_t i = 0; i < ports; ++i)
    {
        sum += sorted[i];
        level = (large + sum) / (i + 1);
        if (i + 1 == ports || level <= sorted[i + 1])
        {
            break;
        }
    }
    double total = 0;
    for (size_t k = 0; k < ports; ++k)
    {
        total += std::max(0.0, level - small[k]);
        m_cumulativeWeights[k] = total;
    }
    for (auto& weight : m_cumulativeWeights)
    {
        weight /= total;
    }

    std::fill(m_smallBytes.begin(), m_smallBytes.end(), 0);
    m_largeBytes = 0;
    Simulator::Schedule(m_loadAware.window, &BypassRouting::UpdateWeights, this);
}

} // namespace rng
