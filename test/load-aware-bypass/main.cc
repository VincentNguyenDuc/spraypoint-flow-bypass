#include "oversubscription.h"
#include "spraypoint/matching.h"
#include "spraypoint/spraypoint.h"

#include <algorithm>
#include <array>
#include <cstdio>
#include <future>
#include <map>
#include <string>
#include <vector>

int
main(int argc, char* argv[])
{
    std::map<std::string, std::string> options = {
        {"nodes", "1000"},
        {"degree", "64"},
        {"waypoints", "4"},
        {"nextHops", "2"},
        {"seed", "561"},
        {"permutations", "10"},
        {"mode", "shortest"},
        {"lp", "0"},
    };
    for (int i = 1; i < argc; ++i)
    {
        const std::string arg = argv[i];
        const auto equals = arg.find('=');
        const auto name =
            arg.substr(2, equals == std::string::npos ? std::string::npos : equals - 2);
        if (arg.rfind("--", 0) != 0 || equals == std::string::npos || !options.contains(name))
        {
            std::fprintf(stderr, "usage: %s", argv[0]);
            for (const auto& [option, value] : options)
            {
                std::fprintf(stderr, " [--%s=%s]", option.c_str(), value.c_str());
            }
            std::fprintf(stderr, "\n");
            return 2;
        }
        options[name] = arg.substr(equals + 1);
    }
    auto number = [&](const char* name) { return static_cast<uint32_t>(std::stoul(options[name])); };
    const uint32_t nodes = number("nodes");
    const uint32_t degree = number("degree");
    const uint64_t seed = std::stoull(options["seed"]);
    const bool lp = number("lp") != 0;
    const auto mode =
        options["mode"] == "adjacent" ? rng::BypassMode::ADJACENT : rng::BypassMode::SHORTEST;

    const rng::Spraypoint routing(nodes, degree, number("waypoints"), number("nextHops"), seed);
    const rng::OversubscriptionSolver solver(routing);
    std::vector<std::vector<uint32_t>> matchings;
    for (uint32_t k = 0; k < number("permutations"); ++k)
    {
        matchings.push_back(rng::RandomMatching(nodes, seed + 1000 + k));
    }

    std::printf("n=%u d=%u mode=%s seed=%llu permutations=%zu, worst permutation shown\n",
                nodes,
                degree,
                options["mode"].c_str(),
                static_cast<unsigned long long>(seed),
                matchings.size());
    std::printf("%6s %10s %12s %8s", "f", "ecmp_r", "load_aware_r", "gain");
    if (lp)
    {
        std::printf(" %18s", "lp_optimal_r");
    }
    std::printf("\n");

    for (double f : {0.0, 0.01, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5})
    {
        std::vector<std::future<std::array<double, 4>>> jobs;
        for (const auto& matching : matchings)
        {
            jobs.push_back(std::async(std::launch::async, [&, f] {
                rng::Bypass bypass{mode, f};
                std::array<double, 4> r{};
                r[0] = solver.Ecmp(matching, bypass, nullptr);
                bypass.loadAware = true;
                r[1] = solver.Ecmp(matching, bypass, nullptr);
                if (lp)
                {
                    const auto result = solver.Solve(matching, bypass, 0.05, 0.01, 10000);
                    r[2] = result.lower;
                    r[3] = result.upper;
                }
                return r;
            }));
        }
        std::array<double, 4> worst{};
        for (auto& job : jobs)
        {
            const auto r = job.get();
            for (size_t i = 0; i < r.size(); ++i)
            {
                worst[i] = std::max(worst[i], r[i]);
            }
        }
        std::printf("%6.2f %10.3f %12.3f %7.2fx", f, worst[0], worst[1], worst[0] / worst[1]);
        if (lp)
        {
            std::printf("   [%6.3f, %6.3f]", worst[2], worst[3]);
        }
        std::printf("\n");
    }
    return 0;
}
