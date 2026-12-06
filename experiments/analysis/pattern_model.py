"""The paper's traffic patterns in the flow-level model (02-pattern-model): the CDF over
random traffic matrices of ECMP oversubscription r, under clique, hubs, and matchings,
with no bypass and with the shortest-path bypass at several small-byte shares S.

    experiments/analysis/.venv/bin/python experiments/analysis/pattern_model.py [batch dir]

The batch defaults to the newest that has 02-pattern-model.  Writes, to
02-pattern-model/analysis/ in that batch, pattern-model-n<nodes>.pdf and .png for each
network, and pattern-model.csv with every matrix's r.
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import FixedLocator, NullLocator  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import common  # noqa: E402

SWEEP = "02-pattern-model"
PATTERNS = ["clique", "hubs", "matchings"]
PATTERN_TITLES = {"clique": "Clique", "hubs": "Hubs", "matchings": "Matchings"}
# The active fractions f that 04-patterns runs in ns-3.
ACTIVE = [0.2, 1.0]
# The small-byte shares that 03-permutation and 04-patterns run in ns-3: 1 KB, 10 KB and
# 47.6 KB small flows.
SHARES = [0.0089, 0.083, 0.3]
# Blue without the bypass, as in every figure; with it, S in common's orange shades.
NETWORKS = {128: "Our network: 128 routers of degree 20, 6 hosts each",
            1000: "The paper's scale: 1,000 routers of degree 64"}
# On our network a router's 6 hosts offer at most 6/20 of its fabric rate, so the
# busiest link fills at load (20/6) / r, and each ns-3 load saturates above r = (20/6) / load.
FABRIC_OVER_HOSTS = {128: 20 / 6}
NS3_LOADS = [0.3, 0.6, 0.9]


def find_batch():
    if len(sys.argv) > 1:
        return Path(sys.argv[1]).resolve()
    batches = sorted(p.parent for p in common.RESULTS_ROOT.glob(f"*/*/{SWEEP}"))
    if not batches:
        sys.exit(f"no {SWEEP} results under {common.RESULTS_ROOT}")
    return batches[-1]


def load(batch):
    frames = []
    for path in sorted((batch / SWEEP).glob("n-*/traffic.csv")):
        nodes, degree, seed = (int(part.split("-")[1]) for part in path.parent.name.split("_"))
        frames.append(pd.read_csv(path).assign(nodes=nodes, degree=degree, seed=seed))
    return pd.concat(frames, ignore_index=True)


def series_label(share):
    return "No bypass" if share == 0 else f"Bypass, {common.share_label(share)}"


def series_color(share):
    return common.MODE_COLORS["none"] if share == 0 else common.share_color(share)


def plot(runs, nodes, stem, restyle=True, suffixes=("pdf", "png")):
    """The CDFs for one network, saved as stem.pdf and stem.png.  restyle=False keeps the
    caller's plot style, as the report's figure script does."""
    if restyle:
        common.setup_plots()
    figure, axes = plt.subplots(len(ACTIVE), len(PATTERNS), figsize=(7.0, 1.0 + 1.75 * len(ACTIVE)), sharex="col", sharey=True)
    network = runs[runs["nodes"] == nodes]
    for row, active in enumerate(ACTIVE):
        for col, pattern in enumerate(PATTERNS):
            axis = axes[row, col]
            axis.grid(axis="x", color=common.GRID_COLOR, linewidth=0.8)
            for share in [0.0, *SHARES]:
                values = network[(network["pattern"] == pattern) & (network["active_fraction"] == active)
                                 & np.isclose(network["share"], share)]["ecmp_r"]
                axis.ecdf(values, color=series_color(share), linewidth=1.8, label=series_label(share))
            if row == 0:
                axis.set_title(PATTERN_TITLES[pattern], loc="left", fontweight="bold", pad=14)
            if col == 0:
                axis.set_ylabel(f"f = {active * 100:g}%\nShare of matrices")
            axis.set_xscale("log")
    # Each pattern its own x range: clique and hubs span a few units, matchings tens.
    shown = network[network["active_fraction"].isin(ACTIVE)]
    for col, pattern in enumerate(PATTERNS):
        lowest, highest = shown[shown["pattern"] == pattern]["ecmp_r"].agg(["min", "max"])
        lowest, highest = lowest / 1.08, highest * 1.08
        # Powers of two alone once the range is wide, so the labels keep apart.
        steps = [2, 4, 8, 16, 32, 64, 128] if highest / lowest > 8 else [2, 3, 4, 6, 8, 12, 16, 24, 32]
        ticks = [t for t in steps if lowest <= t <= highest]
        for row, axis in enumerate(axes[:, col]):
            axis.set_xlim(lowest, highest)
            axis.xaxis.set_major_locator(FixedLocator(ticks))
            axis.xaxis.set_minor_locator(NullLocator())
            axis.set_xticklabels([f"{t:g}" for t in ticks])
            axis.set_ylim(0, 1.0)
            axis.set_yticks([0, 0.5, 1])
            axis.set_yticklabels(["0", "50%", "100%"])
            if nodes in FABRIC_OVER_HOSTS:
                for load in NS3_LOADS:
                    saturated = FABRIC_OVER_HOSTS[nodes] / load
                    if lowest <= saturated <= highest:
                        axis.axvline(saturated, color=common.REFERENCE_COLOR, linewidth=0.8, linestyle=":",
                                     zorder=1)
                        if row == 0:
                            axis.text(saturated, 1.02, f"{load:g}", ha="center", va="bottom", fontsize=7,
                                      color=common.SECONDARY_INK, transform=axis.get_xaxis_transform())
    for axis in axes[-1]:
        axis.set_xlabel("Oversubscription r (ECMP)")
    handles, labels = axes[0, 0].get_legend_handles_labels()
    # The legend, then the note, then the panels, at fixed distances in inches from the top.
    height = figure.get_figheight()
    figure.legend(handles, labels, loc="upper center", ncol=4, bbox_to_anchor=(0.5, 1.0))
    note = NETWORKS[nodes]
    if nodes in FABRIC_OVER_HOSTS:
        note += ".  Dotted, with the ns-3 load above: right of it, the busiest link saturates at that load"
    figure.text(0.5, 1 - 0.36 / height, note, ha="center", va="top", fontsize=8, color=common.SECONDARY_INK)
    figure.tight_layout(rect=(0, 0, 1, 1 - 0.62 / height))
    for suffix in suffixes:
        figure.savefig(f"{stem}.{suffix}", bbox_inches="tight", dpi=200)
    plt.close(figure)


def main():
    batch = find_batch()
    runs = load(batch)
    out = batch / SWEEP / "analysis"
    out.mkdir(exist_ok=True)
    runs.to_csv(out / "pattern-model.csv", index=False)
    for nodes in sorted(runs["nodes"].unique()):
        plot(runs, nodes, out / f"pattern-model-n{nodes}")
    for stale in out.glob("pattern-model.p[dn][fg]"):
        stale.unlink()
    print(f"wrote {out.relative_to(common.ROOT)}/pattern-model-n*.{{pdf,png}} and pattern-model.csv")


if __name__ == "__main__":
    main()
