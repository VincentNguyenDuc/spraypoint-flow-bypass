#include "bypass-experiment.h"
#include "tcp/tcp-options.h"

#include "ns3/core-module.h"

#include <exception>
#include <iostream>
#include <stdexcept>
#include <string>

using namespace ns3;

namespace
{

rng::BypassMode
ParseMode(const std::string& name)
{
    if (name == "none")
    {
        return rng::BypassMode::NONE;
    }
    if (name == "adjacent")
    {
        return rng::BypassMode::ADJACENT;
    }
    if (name == "shortest")
    {
        return rng::BypassMode::SHORTEST;
    }
    if (name == "load-aware")
    {
        return rng::BypassMode::LOAD_AWARE;
    }
    throw std::runtime_error("unknown bypass " + name +
                             "; use none, adjacent, shortest, or load-aware");
}

} // namespace

int
main(int argc, char* argv[])
{
    rng::TcpExperimentConfig config;
    std::string bypass = "none";
    uint32_t loadAwareWindowUs = 50;
    CommandLine cmd(__FILE__);
    rng::AddTcpOptions(cmd, config);
    cmd.AddValue("bypass", "Small-flow bypass: none, adjacent, shortest, or load-aware", bypass);
    cmd.AddValue("loadAwareWindowUs",
                 "load-aware: how often each router recomputes its spray weights",
                 loadAwareWindowUs);
    cmd.Parse(argc, argv);

    try
    {
        rng::LoadAwareOptions loadAware;
        loadAware.window = MicroSeconds(loadAwareWindowUs);
        rng::BypassExperiment(config, ParseMode(bypass), loadAware).Run();
    }
    catch (const std::exception& error)
    {
        std::cerr << "error: " << error.what() << "\n";
        return 1;
    }
    return 0;
}
