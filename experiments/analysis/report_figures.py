"""Writes the report's figures and tables from the result batches.

    experiments/analysis/.venv/bin/python experiments/analysis/report_figures.py

Figures go to report/figures/ as PDF, and tables to report/tables/ as LaTeX
tabular fragments that the report \\inputs.  Both are committed, since the results are
not.  Some tables are not \\input but hold the numbers the report's text quotes:
bypass-distances, model-throughput, model-vs-ns3, permutation-large, permutation-timeouts,
uniform-drops, uniform-share and uniform-workloads.
The batches are pinned below, so the report always shows the same runs; a figure
whose batch is not pinned or missing is skipped with a warning, so the rest still regenerate.
"""

import sys
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import common  # noqa: E402

warnings.filterwarnings("ignore", category=FutureWarning)

# The batch each sweep's figures come from, such as
#     "03-load-sweep": common.RESULTS_ROOT / "remote" / "2026-11-20_120000_abc1234",
# so the report always shows the same runs.  The report's data lives in results/final/,
# apart from working batches: 01-07 from remote/2026-11-20_150340_453fe48 and 08-11 from
# remote/2026-11-14_105332_5770a94-yusong; its SOURCES.md says why the two can be mixed.
FINAL = common.RESULTS_ROOT / "final"
BATCHES = {sweep: FINAL for sweep in [
    "03-load-sweep", "05-bypass-model", "06-permutation", "07-share-sweep",
    "08-small-fraction", "09-small-size", "10-websearch", "11-hadoop"]}
REPORT = common.ROOT / "report"
FIGURES = REPORT / "figures"
TABLES = REPORT / "tables"

# The report has two columns: figures are either a column wide or span the page.
WIDTH = 7.0
COLUMN = 3.375
SMALL = ["small_adjacent", "small_other"]
SHORT_CLASS = {"small_adjacent": "Neighboring routers", "small_other": "Other routers"}
TABLE_CLASS = {"small_adjacent": "Neighbors", "small_other": "Other pairs"}
MODES = common.MODES
TABLE_MODE = {"none": "None", "shortest": "Shortest-path"}
KINDS = ["1 hop", "2 hops, c = 1", "2 hops, c = 2", "2 hops, c ≥ 3", "3+ hops"]


def available(sweep):
    if sweep not in BATCHES:
        print(f"warning: no batch pinned for {sweep}; skipping its figures and tables", file=sys.stderr)
        return False
    path = BATCHES[sweep] / (sweep if sweep == "05-bypass-model" else f"{sweep}-baseline")
    if not path.is_dir():
        print(f"warning: no {sweep} results at {path}; skipping its figures and tables", file=sys.stderr)
        return False
    return True


def sweep_runs(sweep):
    common.select(sweep, BATCHES[sweep])
    return common.load_runs(common.BASELINE_EXPERIMENT) + common.load_runs(common.BYPASS_EXPERIMENT)


def save(figure, name):
    figure.savefig(FIGURES / f"{name}.pdf", bbox_inches="tight")
    plt.close(figure)
    print(f"wrote figures/{name}.pdf")


def write_table(name, header, rows, align, groups=None):
    """A booktabs tabular.  rows are lists of cell strings; groups is a list of row indices
    before which a \\midrule goes, to separate blocks."""
    lines = [f"\\begin{{tabular}}{{@{{}}{align}@{{}}}}", "\\toprule", " & ".join(header) + " \\\\", "\\midrule"]
    for i, row in enumerate(rows):
        if groups and i in groups and i > 0:
            lines.append("\\midrule")
        lines.append(" & ".join(row) + " \\\\")
    lines += ["\\bottomrule", "\\end{tabular}", ""]
    (TABLES / f"{name}.tex").write_text("\n".join(lines))
    print(f"wrote tables/{name}.tex")


def pct(value, digits=1):
    return f"{value:.{digits}f}\\%"


def signed(value, digits=1):
    """A signed percentage with a typeset minus sign."""
    return f"{value:+.{digits}f}\\%".replace("-", "$-$")


def style():
    """common.setup_plots' look, at print sizes."""
    common.setup_plots()
    plt.rcParams.update({"font.size": 8, "axes.titlesize": 9, "axes.labelsize": 8, "legend.fontsize": 8,
                         "xtick.labelsize": 8, "ytick.labelsize": 8, "axes.titlepad": 5,
                         "lines.linewidth": 1.5, "lines.markersize": 6})


def mode_line(axis, x, y, mode, **extra):
    axis.plot(x, y, color=common.MODE_COLORS[mode], marker=common.MODE_MARKERS[mode],
              label=common.MODE_NAMES[mode], **extra)


def reference(axis, y):
    """The line that means no change, such as 0% or 100% of the baseline."""
    axis.axhline(y, color=common.AXIS_COLOR, linewidth=0.8, zorder=1)


def top_legend(figure, handles=None, ncol=None):
    """Every figure's legend: centered above its panels, so no legend covers data.  Call it
    after tight_layout; save's tight bounding box takes it in."""
    if handles is None:
        handles = figure.axes[0].get_legend_handles_labels()[0]
    ncol = ncol or len(handles)
    # Matplotlib fills a legend column by column; reorder so it reads row by row.
    handles = [handles[i] for column in range(ncol) for i in range(column, len(handles), ncol)]
    figure.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=ncol,
                  frameon=False, handlelength=2, columnspacing=1.6, borderaxespad=0)


# ---------------------------------------------------------------------------------------
# Uniform traffic: 03-load-sweep


def load_sweep():
    runs = sweep_runs("03-load-sweep")
    flows = common.load_flows(runs)

    # Median and timeouts against load.
    medians = common.fct_table(flows, ["class", "load", "bypass"])["p50"]
    timeouts = common.timeout_table(flows, ["class", "load", "bypass"])
    # Rows share a scale, so neighbors and other pairs compare at a glance.
    figure, axes = plt.subplots(2, 2, figsize=(COLUMN, 3.2), sharex=True, sharey="row")
    for column, flow_class in enumerate(SMALL):
        for mode in MODES:
            m = medians.xs((flow_class, mode), level=["class", "bypass"])
            t = timeouts["any_timeout_pct"].xs((flow_class, mode), level=["class", "bypass"])
            mode_line(axes[0, column], m.index, m, mode)
            mode_line(axes[1, column], t.index, t, mode)
        axes[0, column].set_title(SHORT_CLASS[flow_class])
        axes[1, column].set(xlabel="Offered load", xticks=sorted(flows["load"].unique()))
    axes[0, 0].set(ylabel="Median FCT (µs)", ylim=(0, None))
    axes[1, 0].set(ylabel="With a timeout (%)", ylim=(0, None))
    figure.tight_layout()
    top_legend(figure)
    save(figure, "uniform-latency")

    # Table: everything about small flows at load 0.5.
    hops = common.mean_hops_table([r for r in runs if r.load == 0.5])[0.5]
    t05 = timeouts.xs(0.5, level="load")
    p50 = medians.xs(0.5, level="load")
    p99 = common.fct_table(flows[flows["load"] == 0.5], ["class", "bypass"])["p99"]
    rows, groups = [], []
    for flow_class in SMALL:
        groups.append(len(rows))
        for mode in MODES:
            rows.append([TABLE_CLASS[flow_class] if mode == "none" else "", TABLE_MODE[mode],
                         f"{hops[(flow_class, mode)]:.2f}", f"{p50[(flow_class, mode)]:.1f}",
                         f"{t05.loc[(flow_class, mode), 'clean_p99']:.1f}",
                         pct(t05.loc[(flow_class, mode), "any_timeout_pct"], 2),
                         f"{p99[(flow_class, mode)]:,.0f}".replace(",", "{,}")])
    write_table("uniform-h1", ["Small flows", "Bypass", "Hops", "Median ($\\mu$s)", "Clean p99 ($\\mu$s)", "Timeouts", "Raw p99 ($\\mu$s)"],
                rows, "llrrrrr", groups)

    # Table: where packets drop, on fabric ports or on routers' ports down to their hosts,
    # which the bypass cannot shorten; mean per run, in thousands.
    drops = []
    for run in runs:
        ports = pd.read_csv(run.path / "links.csv", usecols=["port_kind", "queue_drops"])
        for kind, count in ports.groupby("port_kind")["queue_drops"].sum().items():
            drops.append({"load": run.load, "bypass": run.bypass, "kind": kind, "drops": count})
    drops = pd.DataFrame(drops).groupby(["load", "kind", "bypass"])["drops"].mean().unstack("bypass")
    rows = []
    for load in sorted(flows["load"].unique()):
        at = drops.xs(load, level="load")
        cells = [f"{load:g}"]
        for kind in ["fabric", "downlink"]:
            cells.append(" $\\to$ ".join(f"{at.loc[kind, mode] / 1000:.1f}" for mode in MODES))
        cells.append(" $\\to$ ".join(pct(100 * at.loc["downlink", mode] / at[mode].sum(), 0) for mode in MODES))
        rows.append(cells)
    write_table("uniform-drops", ["Load", "Fabric (k)", "To hosts (k)", "To hosts, share"], rows, "rccc")


# ---------------------------------------------------------------------------------------
# Permutation traffic and the models: 05-bypass-model and 06-permutation


def model_checks():
    common.select("06-permutation", BATCHES["05-bypass-model"])
    oversub, pair_loads = common.load_model_checks()
    oversub = oversub.copy()
    oversub["lp_r"] = (oversub["lp_lower"] + oversub["lp_upper"]) / 2
    keys = ["nodes", "degree", "seed", "matching"]
    base = oversub[oversub["mode"] == "none"].set_index(keys)[["ecmp_r", "lp_r", "model_ideal"]].add_suffix("_none")
    checks = oversub[oversub["mode"] != "none"].join(base, on=keys)
    checks["ecmp_kept"] = checks["ecmp_r_none"] / checks["ecmp_r"]
    checks["lp_kept"] = checks["lp_r_none"] / checks["lp_r"]
    checks["model_ecmp_kept"] = checks["ecmp_r_none"] / (
        checks["ecmp_r_none"] * (1 - checks["share"]) + checks["share"] * checks["degree"] / checks["min_c"])
    checks["model_ideal_kept"] = checks["model_ideal_none"] / checks["model_ideal"]

    # The checker in the bypass's color, the formulas as gray references.
    scales = [(1000, 64), (256, 16)]
    titles = {1000: "Paper (n = 1000)", 256: "Ours (n = 256)"}
    color = common.MODE_COLORS["shortest"]
    figure, axes = plt.subplots(1, 2, figsize=(COLUMN, 2.3), sharey=True)
    for axis, (nodes, degree) in zip(axes, scales):
        mean = checks[(checks["nodes"] == nodes)].groupby(["mode", "share"])[
            ["ecmp_kept", "lp_kept", "model_ecmp_kept", "model_ideal_kept"]].mean()
        data = mean.xs("shortest", level="mode")
        axis.plot(data.index * 100, data["ecmp_kept"] * 100, color=color, label="Checker, ECMP")
        axis.plot(data.index * 100, data["lp_kept"] * 100, color=color, linestyle="--", label="Checker, best split")
        axis.plot(data.index * 100, data["model_ecmp_kept"] * 100, color=common.REFERENCE_COLOR, linewidth=1,
                  label="ECMP model")
        axis.plot(data.index * 100, data["model_ideal_kept"] * 100, color=common.REFERENCE_COLOR, linewidth=1,
                  linestyle=":", label="Ideal model")
        axis.set(title=titles[nodes], xlabel="f (%)", xticks=[0, 10, 20, 30])
    axes[0].set(ylabel="Throughput kept (%)", ylim=(0, 105))
    figure.tight_layout()
    top_legend(figure, ncol=2)
    save(figure, "model-throughput")

    rows, groups = [], []
    for nodes, degree in scales:
        groups.append(len(rows))
        table = checks[checks["nodes"] == nodes].groupby(["mode", "share"]).agg(
            ecmp=("ecmp_kept", "mean"), model_ecmp=("model_ecmp_kept", "mean"),
            lp=("lp_kept", "mean"), model_ideal=("model_ideal_kept", "mean"), lp_worst=("lp_upper", "max"))
        for share in [0.01, 0.05, 0.1, 0.2, 0.3]:
            s = table.loc[("shortest", share)]
            rows.append([f"$n = {nodes}$" if share == 0.01 else "", pct(100 * share, 0),
                         pct(100 * s.model_ecmp, 0), pct(100 * s.ecmp, 0),
                         pct(100 * s.model_ideal, 0), pct(100 * s.lp, 0)])
    write_table("model-throughput", ["Network", "$f$", "ECMP model", "ECMP, checker",
                                     "Ideal model", "Best split, checker"], rows, "lrrrrr", groups)

    # Shortest distances at the paper's scale.
    common.select("06-permutation", BATCHES["05-bypass-model"])
    distances = pd.concat([pd.read_csv(p / "distances.csv") for p in sorted((BATCHES["05-bypass-model"] / "05-bypass-model").glob("n-1000_*"))])
    distances = distances.groupby("distance")[["fraction", "model_fraction"]].mean()
    mean = (distances.index * distances["fraction"]).sum()
    model_mean = (distances.index * distances["model_fraction"]).sum()
    rows = [[str(k), pct(100 * v.model_fraction), pct(100 * v.fraction)] for k, v in distances.iterrows()]
    rows.append(["Mean", f"{model_mean:.2f}", f"{mean:.2f}"])
    write_table("bypass-distances", ["Hops", "Model", "Measured"], rows, "lrr", [len(rows) - 1])
    return pair_loads, checks


def pair_kind(distance, c):
    if distance == 1:
        return KINDS[0]
    if distance == 2:
        return KINDS[1] if c == 1 else (KINDS[2] if c == 2 else KINDS[3])
    return KINDS[4]


def permutation(pair_loads, checks):
    runs = sweep_runs("06-permutation")
    flows = common.load_flows(runs)
    timeouts = common.timeout_table(flows, ["class", "share", "load", "bypass"])["any_timeout_pct"]

    shares = sorted(flows["share"].unique())
    figure, axes = plt.subplots(1, len(shares), figsize=(WIDTH, 2.0), sharey=True)
    for axis, share in zip(axes, shares):
        for mode in MODES:
            data = timeouts.xs(("small_adjacent", share, mode), level=["class", "share", "bypass"])
            mode_line(axis, data.index, data, mode)
        axis.set(title=f"f = {round(100 * share, 1):g}%", xlabel="Offered load", xticks=sorted(flows["load"].unique()))
    axes[0].set(ylabel="Neighbors' small flows\nwith a timeout (%)", ylim=(0, None))
    figure.tight_layout()
    top_legend(figure)
    save(figure, "permutation-timeouts")

    rows, groups = [], []
    for share in shares:
        groups.append(len(rows))
        for load in sorted(flows["load"].unique()):
            rows.append([pct(100 * share) if load == min(flows["load"]) else "", f"{load:g}"] + [
                pct(timeouts[("small_adjacent", share, load, mode)], 2) for mode in MODES] + [
                pct(timeouts[("small_other", share, load, m)], 2) for m in ["none", "shortest"]])
    write_table("permutation-timeouts", ["$f$", "Load", "Neighbors: none", "Neighbors: shortest", "Others: none",
                                         "Others: shortest"], rows, "lrrrrr", groups)

    # Slowest 1% of large flows, relative to no bypass, per seed then averaged.
    p1 = common.goodput_table(flows, ["share", "load", "seed", "bypass"])["p1"].unstack("bypass")
    p1_change = (100 * (p1["shortest"] / p1["none"] - 1)).groupby(["share", "load"]).mean()
    mean = common.goodput_table(flows, ["share", "load", "seed", "bypass"])["mean"].unstack("bypass")
    mean_change = (100 * (mean["shortest"] / mean["none"] - 1)).groupby(["share", "load"]).mean()
    rows = [[pct(100 * s) if l == 0.3 else "", f"{l:g}", signed(mean_change[(s, l)]), signed(p1_change[(s, l)], 0)]
            for s in shares for l in [0.3, 0.4]]
    write_table("permutation-large", ["$f$", "Load", "Mean", "Slowest 1\\%"],
                rows, "lrrr", [2 * i for i in range(len(shares))])

    # When the fabric saturates: the checker's ECMP oversubscription r for the same
    # permutation as ns-3 (matching 0), averaged over seeds.  r is in units of a router's
    # full rate, its d fabric links, and its hosts offer hosts/d of that at load 1, so the
    # busiest link fills at load (d / hosts) / r.
    nodes, degree = int(runs[0].options["nodes"]), int(runs[0].options["degree"])
    hosts = runs[0].hosts
    same = checks[(checks["nodes"] == nodes) & (checks["matching"] == 0) & (checks["mode"] == "shortest")]
    r_none = same.groupby("seed")["ecmp_r_none"].first().mean()
    rows = []
    for share in shares:
        r = np.mean([np.interp(share, g["share"], g["ecmp_r"]) for _, g in same.sort_values("share").groupby("seed")])
        rows.append([pct(100 * share), f"{r_none:.1f}", f"{r:.1f}", f"{degree / hosts / r_none:.2f}",
                     f"{degree / hosts / r:.2f}", signed(p1_change[(share, 0.3)], 0), signed(p1_change[(share, 0.4)], 0)])
    write_table("permutation-saturation", ["$f$", "$r$, none", "$r$, bypass", "$L^*$, none", "$L^*$, bypass",
                                           "Slowest 1\\%, 0.3", "Slowest 1\\%, 0.4"], rows, "lrrrrrr")

    # Throughput kept per pair, by the kind of pair.
    nodes, degree = int(runs[0].options["nodes"]), int(runs[0].options["degree"])
    large = flows[flows["class"] == "large"]
    per_pair = large.groupby(["share", "load", "seed", "source_router", "destination_router", "bypass"])["goodput_gbps"].mean().unstack("bypass")
    per_pair["shortest"] = per_pair["shortest"] / per_pair["none"]
    per_pair = per_pair.reset_index()
    shape = pair_loads[(pair_loads["nodes"] == nodes) & (pair_loads["matching"] == 0) & (pair_loads["mode"] == "none")]
    shape = shape.rename(columns={"source": "source_router", "destination": "destination_router"})[
        ["seed", "source_router", "destination_router", "distance", "c"]]
    per_pair = per_pair.merge(shape, on=["seed", "source_router", "destination_router"])
    per_pair["kind"] = [pair_kind(d, c) for d, c in zip(per_pair["distance"], per_pair["c"])]

    # Each kind of pair as a range, from its worst pair to its mean: dots, not bars, since
    # the axis does not start at zero.
    top = per_pair[(per_pair["share"] == max(shares)) & (per_pair["load"] == per_pair["load"].max())]
    grouped = top.groupby("kind")["shortest"]
    means = np.array([grouped.mean()[k] * 100 for k in KINDS])
    worst_pairs = np.array([grouped.min()[k] * 100 for k in KINDS])
    color = common.MODE_COLORS["shortest"]
    x = np.arange(len(KINDS))
    figure, axis = plt.subplots(figsize=(COLUMN, 2.3))
    reference(axis, 100)
    axis.text(-0.45, 100.5, "No bypass", ha="left", va="bottom", color=common.SECONDARY_INK, fontsize=7)
    axis.vlines(x, worst_pairs, means, color=color, linewidth=1.5, zorder=2)
    axis.plot(x, means, linestyle="", marker="o", markersize=7, color=color, label="Mean over pairs and seeds", zorder=3)
    axis.plot(x, worst_pairs, linestyle="", marker="o", markersize=6, color=color, markerfacecolor="white",
              markeredgecolor=color, markeredgewidth=1.5, label="Worst pair", zorder=3)
    axis.set(xticks=x, xticklabels=[k.replace(", ", "\n") for k in KINDS], xlim=(-0.5, len(KINDS) - 0.5), ylim=(50, 110),
             ylabel="Large-flow throughput kept (%)")
    axis.tick_params(axis="x", length=0)
    figure.tight_layout()
    top_legend(figure)
    save(figure, "permutation-pairs")

    # The worst pair against the ECMP model for the same permutation (matching 0).
    model = checks[(checks["nodes"] == nodes) & (checks["matching"] == 0)]
    rows, records = [], []
    for (share, load, seed), group in per_pair.groupby(["share", "load", "seed"]):
        m = model[(model["seed"] == seed) & (model["mode"] == "shortest")].sort_values("share")
        records.append({"share": share, "load": load, "seed": seed,
                        "model": np.interp(share, m["share"], m["ecmp_kept"]), "ns3": group["shortest"].min()})
    worst = pd.DataFrame(records).groupby(["share", "load"])[["model", "ns3"]].mean()

    # One column wide.  ns-3 colored by load, and the checker
    # as the gray reference.
    figure, axis = plt.subplots(figsize=(COLUMN, 2.4))
    loads = sorted(per_pair["load"].unique())
    shades = common.load_colors(loads)
    model_line = worst.xs(loads[-1], level="load")["model"]
    axis.plot(model_line.index * 100, model_line * 100, color=common.REFERENCE_COLOR, linestyle="--", marker="s",
              label="Checker (ECMP)")
    for load in loads:
        line = worst.xs(load, level="load")["ns3"]
        axis.plot(line.index * 100, line * 100, color=shades[load], marker=common.MODE_MARKERS["shortest"],
                  label=f"ns-3, load {load:g}")
    axis.set(xlabel="Small flows' share of bytes, f (%)", ylabel="Worst pair's throughput kept (%)", ylim=(50, 105),
             xticks=[100 * s for s in shares], xticklabels=[f"{round(100 * s, 1):g}" for s in shares])
    figure.tight_layout()
    top_legend(figure, ncol=2)
    save(figure, "model-vs-ns3")

    rows = []
    for share in shares:
        s = worst.loc[(share, loads[-1])]
        rows.append([pct(100 * share), pct(100 * s.model, 0), pct(100 * s.ns3, 0)])
    write_table("model-vs-ns3", ["$f$", "Checker (ECMP)", "ns-3"], rows, "lrr")


# ---------------------------------------------------------------------------------------
# 07-share-sweep: f under uniform traffic


def share_sweep():
    runs = sweep_runs("07-share-sweep")
    complete = {(r.share, r.load, r.seed) for r in runs if r.bypass == "none"} & {
        (r.share, r.load, r.seed) for r in runs if r.bypass == "shortest"}
    runs = [r for r in runs if (r.share, r.load, r.seed) in complete]
    if not runs:
        print("warning: 07-share-sweep has no complete runs yet; skipping", file=sys.stderr)
        return
    flows = common.load_flows(runs)
    links = common.load_links(runs)
    timeouts = common.timeout_table(flows, ["class", "load", "share", "bypass"])["any_timeout_pct"]
    goodput = common.goodput_table(flows, ["load", "share", "seed", "bypass"])
    # Change in each large-flow statistic, per seed (same flows in both modes), then averaged.
    change = {stat: (100 * (goodput[stat].unstack("bypass")["shortest"] / goodput[stat].unstack("bypass")["none"] - 1))
              .groupby(["load", "share"]).mean() for stat in ["mean", "p1"]}
    utilization = common.link_table(links, ["load", "share", "bypass"])["mean_utilization"].unstack("bypass")
    large = flows[flows["class"] == "large"]
    large_timeouts = (100 * (large["fct_us"] > 9000)).groupby([large["load"], large["share"], large["bypass"]]).mean()
    loads = sorted(flows["load"].unique())
    shares = sorted(flows["share"].unique())

    rows, groups = [], []
    for load in loads:
        groups.append(len(rows))
        for share in shares:
            rows.append([f"{load:g}", pct(100 * share),
                         *[f"{timeouts[(c, load, share, 'none')]:.2f} $\\to$ {timeouts[(c, load, share, 'shortest')]:.2f}"
                           for c in SMALL],
                         f"{large_timeouts[(load, share, 'none')]:.2f} $\\to$ {large_timeouts[(load, share, 'shortest')]:.2f}",
                         f"{utilization.loc[(load, share), 'none']:.2f} $\\to$ {utilization.loc[(load, share), 'shortest']:.2f}",
                         signed(change["mean"][(load, share)]), signed(change["p1"][(load, share)])])
    write_table("uniform-share", ["Load", "$f$", "Neighbors", "Other pairs", "Large", "Util.",
                                  "Mean", "Slowest 1\\%"], rows, "rrccccrr", groups)


# ---------------------------------------------------------------------------------------
# Every uniform workload: 03-load-sweep, 07-share-sweep and 08 to 11


def cutoff_label(cutoff):
    return f"{cutoff // 1000_000}\\,MB" if cutoff >= 1000_000 else f"{cutoff // 1000}\\,KB"


# Each sweep, the family it is plotted as, and how its scenarios are named in the table.
WORKLOADS = [
    ("03-load-sweep", "Two sizes", lambda r: "Default: 90\\% 10\\,KB"),
    ("07-share-sweep", "Two sizes", lambda r: f"90\\% {float(r.options['smallBytes']) / 1000:.3g}\\,KB"),
    ("08-small-fraction", "Two sizes", lambda r: f"{100 * float(r.options['smallFraction']):g}\\% 10\\,KB"),
    ("09-small-size", "Two sizes", lambda r: f"90\\% {int(r.options['smallBytes']) // 1000}\\,KB"),
    ("10-websearch", "WebSearch", lambda r: f"WebSearch, cutoff {cutoff_label(r.cutoff)}"),
    ("11-hadoop", "Hadoop", lambda r: f"Hadoop, cutoff {cutoff_label(r.cutoff)}"),
]
# What each family is, written out above its rows.
FAMILY_HEADERS = {"Two sizes": "Two sizes: small flows + 1 MB flows",
                  "WebSearch": "WebSearch sizes: small up to the cutoff",
                  "Hadoop": "Hadoop sizes: small up to the cutoff"}


def workload_label(family, name):
    """A workload's row label in plain text: the share and size of its small flows, or its cutoff."""
    text = name.replace("\\,", " ").replace("\\%", "%").removeprefix(f"{family}, ")
    if text.startswith("Default: "):
        return text.removeprefix("Default: ").replace("% ", "% of flows ") + " (default)"
    return text.replace("% ", "% of flows ", 1) if family == "Two sizes" else text


def workload_rows():
    """One record per workload scenario and load, for every uniform sweep: the measured f
    and how the bypass changes small and large flows, each seed against its own baseline."""
    records = []
    for sweep, family, name in WORKLOADS:
        if not available(sweep):
            continue
        runs = [r for r in sweep_runs(sweep) if r.load in (0.3, 0.5, 0.7)]
        # 07 repeats 03's default share; keep only the shares it adds.
        if sweep == "07-share-sweep":
            runs = [r for r in runs if r.share > 0.1]
        for scenario in sorted({r.scenario for r in runs}):
            group = [r for r in runs if r.scenario == scenario]
            flows = common.load_flows(group)
            for load, at_load in flows.groupby("load"):
                base = at_load[at_load["bypass"] == "none"]
                share = base.loc[base["small"] == 1, "bytes"].sum() / base["bytes"].sum()
                per_seed = common.timeout_table(at_load, ["seed", "bypass"])
                pooled = common.timeout_table(at_load, ["bypass"])
                goodput = common.goodput_table(at_load, ["seed", "bypass"])
                change = {stat: (100 * (goodput[stat].unstack("bypass")["shortest"]
                                        / goodput[stat].unstack("bypass")["none"] - 1)).mean() for stat in ["mean", "p1"]}
                clean = per_seed["clean_p99"].unstack("bypass")
                records.append({
                    "sweep": sweep, "family": family, "name": name(group[0]), "load": load, "share": share,
                    "timeouts_none": pooled.loc["none", "any_timeout_pct"],
                    "timeouts_shortest": pooled.loc["shortest", "any_timeout_pct"],
                    "clean_p99_change": (100 * (clean["shortest"] / clean["none"] - 1)).mean(),
                    "mean_change": change["mean"], "p1_change": change["p1"],
                    "largest_small": flows.loc[flows["small"] == 1, "bytes"].max()})
    return pd.DataFrame(records)


def workloads():
    table = workload_rows()
    if table.empty:
        return
    print(table.drop(columns=["family"]).round(3).to_string())
    loads = sorted(table["load"].unique())
    shades = common.load_colors(loads)
    # Every panel is an improvement with the bypass, so better is to the right in all three:
    # fewer timeouts, a lower clean p99, a higher mean goodput.
    table["fewer_timeouts"] = 100 * (1 - table["timeouts_shortest"] / table["timeouts_none"])
    table["lower_clean_p99"] = -table["clean_p99_change"]

    # One row per workload, under a header for its family, each family in order of f.
    # 99% small flows ran at load 0.3 only (08-small-fraction-settings.sh), so the report
    # leaves it out; the table below keeps it.
    shown = table[table["name"] != "99\\% 10\\,KB"]
    scenarios = shown.groupby(["family", "sweep", "name"], sort=False)["share"].mean().reset_index()
    rows, labels, headers = [], [], []
    for family, header in FAMILY_HEADERS.items():
        headers.append(len(labels))
        labels.append(header)
        for _, s in scenarios[scenarios["family"] == family].sort_values("share").iterrows():
            rows.append((len(labels), s.sweep, s["name"]))
            labels.append(f"{workload_label(family, s['name'])}, f = {100 * s.share:.2g}%")

    # Each panel its own measure and scale.
    panels = [("fewer_timeouts", "Small flows:\nfewer timeouts"),
              ("lower_clean_p99", "Small flows:\nlower clean p99"),
              ("mean_change", "Large flows:\nhigher mean goodput")]
    figure, axes = plt.subplots(1, 3, figsize=(WIDTH, 0.14 * len(labels) + 1.0), sharey=True)
    for axis, (column, title) in zip(axes, panels):
        axis.axvline(0, color=common.AXIS_COLOR, linewidth=0.8, zorder=1)
        for y, sweep, name in rows:
            at = shown[(shown["sweep"] == sweep) & (shown["name"] == name)].sort_values("load")
            axis.plot(at[column], [y] * len(at), color=common.GRID_COLOR, linewidth=2.5, zorder=2)
            for _, r in at.iterrows():
                axis.plot(r[column], y, marker="o", markersize=5.5, color=shades[r.load], linestyle="", zorder=3)
        axis.set_title(title)
        axis.grid(axis="x", visible=True)
        axis.grid(axis="y", visible=False)
        axis.tick_params(axis="y", length=0)
    axes[1].set_xlabel("Improvement with the bypass (%), better →")
    axes[0].set_yticks(range(len(labels)), labels)
    for i in headers:
        axes[0].get_yticklabels()[i].set(fontweight="bold", color=common.INK)
    axes[0].set_ylim(len(labels) - 0.5, -0.6)
    handles = [plt.Line2D([], [], color=shades[l], marker="o", linestyle="", label=f"Load {l:g}") for l in loads]
    figure.tight_layout()
    top_legend(figure, handles)
    save(figure, "uniform-workloads")

    # Table at load 0.5, or the one load a scenario ran at.
    rows = []
    order = table.groupby(["sweep", "name"], sort=False)["share"].mean().reset_index().sort_values(["sweep", "share"])
    for sweep, name in zip(order["sweep"], order["name"]):
        group = table[(table["sweep"] == sweep) & (table["name"] == name)]
        row = group[group["load"] == 0.5] if (group["load"] == 0.5).any() else group
        for _, s in row.iterrows():
            rows.append([name + ("" if s.load == 0.5 else f" (load {s.load:g})"), pct(100 * s.share, 2 if s.share < 0.01 else 1),
                         f"{s.timeouts_none:.2f} $\\to$ {s.timeouts_shortest:.2f}", signed(s.clean_p99_change, 0),
                         signed(s.mean_change), signed(s.p1_change)])
    write_table("uniform-workloads", ["Workload", "$f$", "Timeouts (\\%)", "Clean p99", "Large: mean", "Slowest 1\\%"],
                rows, "lrcrrr")


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)
    style()
    if available("03-load-sweep"):
        load_sweep()
    if available("05-bypass-model"):
        pair_loads, checks = model_checks()
        if available("06-permutation"):
            permutation(pair_loads, checks)
    if available("07-share-sweep"):
        share_sweep()
    workloads()


if __name__ == "__main__":
    main()
