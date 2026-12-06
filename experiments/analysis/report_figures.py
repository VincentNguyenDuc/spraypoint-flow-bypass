"""Writes the report's figures and tables from one result batch.

    experiments/analysis/.venv/bin/python experiments/analysis/report_figures.py

The report has three figures and one results table:

- patterns: the bypass under clique, hubs and matchings (04-patterns), small flows' median
  FCT and the slowest large flows' goodput, against load, by S and f.
- models: throughput kept against S, from the flow-level checker and the models at the
  paper's scale and ours (01-bypass-model), with ns-3's worst pair (03-permutation).
- permutation-pairs: who pays in the worst case, by kind of router pair (03-permutation).
- tables/uniform-h1: small flows under uniform traffic (04-patterns, clique at f = 1).

Figures go to report/figures/ as PDF and tables to report/tables/ as LaTeX tabular
fragments; both are committed, since the results are not.  The other tables are not
\\input: they hold the numbers the report's text quotes (bypass-distances,
model-vs-ns3, patterns-summary, permutation-saturation, workload-shares).

The batch is pinned below, so the report always shows the same runs; REPORT_BATCH=<path>
reads another, such as a local test batch.
"""

import os
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import common  # noqa: E402

warnings.filterwarnings("ignore", category=FutureWarning)

# The batch every figure and table comes from: 01-04 on the 128-router network.
BATCH = Path(os.environ.get("REPORT_BATCH", common.RESULTS_ROOT / "remote" / "2026-12-06_123248_aefb873"))
REPORT = common.ROOT / "report"
FIGURES = REPORT / "figures"
TABLES = REPORT / "tables"
WORKLOADS = common.ROOT / "experiments" / "workloads"

# The report has two columns: figures are either a column wide or span the page.
WIDTH = 7.0
COLUMN = 3.375
SMALL = ["small_adjacent", "small_other"]
TABLE_CLASS = {"small_adjacent": "Neighbors", "small_other": "Other pairs"}
MODES = common.MODES
TABLE_MODE = {"none": "None", "shortest": "Bypass"}
KINDS = ["1 hop", "2 hops, c = 1", "2 hops, c = 2", "2 hops, c ≥ 3", "3+ hops"]
PATTERNS = {"clique": "Clique", "hubs": "Hubs", "matchings": "Matchings"}
# f = 1 is uniform traffic (clique, hubs) or a permutation (matchings); f = 0.2 puts the
# traffic on a fifth of the routers.
ACTIVE_STYLES = {1.0: "-", 0.2: "--"}
# The default workload: 10 KB small flows.
DEFAULT_SHARE = 0.0826


def runs_of(experiment):
    common.select(experiment, BATCH)
    return common.load_runs(experiment)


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
                         "lines.linewidth": 1.5, "lines.markersize": 5})


def reference(axis, y):
    """The line that means no change, such as 0% or 100% of the baseline."""
    axis.axhline(y, color=common.AXIS_COLOR, linewidth=0.8, zorder=1)


def top_legend(figure, handles, ncol=None):
    """Every figure's legend: centered above its panels, so no legend covers data.  Call it
    after tight_layout; save's tight bounding box takes it in."""
    ncol = ncol or len(handles)
    # Matplotlib fills a legend column by column; reorder so it reads row by row.
    handles = [handles[i] for column in range(ncol) for i in range(column, len(handles), ncol)]
    figure.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=ncol,
                  frameon=False, handlelength=2.2, columnspacing=1.4, borderaxespad=0)


def change(table, stat):
    """The bypass's relative change in stat, in percent, per seed against the same seed's
    run without it, then averaged over seeds.  table is indexed by settings, seed and
    bypass."""
    wide = table[stat].unstack("bypass")
    per_seed = 100 * (wide["shortest"] / wide["none"] - 1)
    return per_seed.groupby([n for n in per_seed.index.names if n != "seed"]).mean()


# ---------------------------------------------------------------------------------------
# Figure 1: the traffic patterns, 04-patterns


def small_medians(flows, by):
    small = flows[flows["class"].isin(SMALL)]
    return small.groupby(by)["fct_us"].median().to_frame("median")


def patterns():
    runs = runs_of("04-patterns")
    flows = common.load_flows(runs)
    by = ["pattern", "active", "share", "load", "seed", "bypass"]
    median = change(small_medians(flows, by), "median")
    goodput = common.goodput_table(flows, by)
    p1, mean = change(goodput, "p1"), change(goodput, "mean")
    timeouts = common.timeout_table(flows, by[:-2] + ["bypass"])["any_timeout_pct"].unstack("bypass")

    shares = sorted(flows["share"].unique())
    loads = sorted(flows["load"].unique())
    figure, axes = plt.subplots(2, len(PATTERNS), figsize=(WIDTH, 3.6), sharex=True, sharey="row")
    rows = [(median, "Small flows: median FCT,\nchange with the bypass (%)"),
            (p1, "Large flows: slowest 1%\ngoodput, change (%)")]
    for row, (data, label) in enumerate(rows):
        for column, pattern in enumerate(PATTERNS):
            axis = axes[row, column]
            reference(axis, 0)
            for active, linestyle in ACTIVE_STYLES.items():
                for share in shares:
                    line = data.xs((pattern, active, share), level=["pattern", "active", "share"])
                    axis.plot(line.index, line, color=common.share_color(share), linestyle=linestyle, marker="o")
            if row == 0:
                axis.set_title(PATTERNS[pattern])
            else:
                axis.set(xlabel="Offered load", xticks=loads)
        axes[row, 0].set_ylabel(label)
    figure.tight_layout()
    handles = [plt.Line2D([], [], color=common.share_color(s), marker="o", label=common.share_label(s)) for s in shares]
    handles += [plt.Line2D([], [], color=common.SECONDARY_INK, linestyle=ACTIVE_STYLES[a],
                           label="Uniform or permutation (f = 1)" if a == 1 else f"Concentrated (f = {a:g})")
                for a in ACTIVE_STYLES]
    top_legend(figure, handles)
    save(figure, "patterns")

    # Every number behind the figure, and the timeouts and mean goodput it leaves out.
    rows, groups = [], []
    for pattern in PATTERNS:
        for active in ACTIVE_STYLES:
            groups.append(len(rows))
            for share in shares:
                for load in loads:
                    key = (pattern, active, share, load)
                    rows.append([PATTERNS[pattern], f"{active:g}", pct(100 * share), f"{load:g}",
                                 signed(median[key], 0),
                                 f"{timeouts.loc[key, 'none']:.2f} $\\to$ {timeouts.loc[key, 'shortest']:.2f}",
                                 signed(mean[key], 0), signed(p1[key], 0)])
    write_table("patterns-summary", ["Pattern", "$f$", "$S$", "Load", "Small: median", "Timeouts (\\%)",
                                     "Large: mean", "Slowest 1\\%"], rows, "lrrrrcrr", groups)
    return runs, flows


def uniform_h1(runs, flows):
    """Table: small flows under uniform traffic (clique at f = 1) at the default S and the
    middle load, by kind of pair."""
    load = sorted(flows["load"].unique())[len(flows["load"].unique()) // 2]

    def chosen(frame):
        return ((frame["pattern"] == "clique") & (frame["active"] == 1) & np.isclose(frame["share"], DEFAULT_SHARE)
                & (frame["load"] == load))

    at = flows[chosen(flows)]
    paths = common.path_table([r for r in runs if r.pattern == "clique" and r.active == 1
                               and np.isclose(r.share, DEFAULT_SHARE) and r.load == load])
    paths["weighted"] = paths["hops"] * paths["fraction"]
    hops = paths.groupby(["class", "bypass", "seed"])["weighted"].sum().groupby(["class", "bypass"]).mean()
    timeouts = common.timeout_table(at, ["class", "bypass"])
    medians = at[at["class"].isin(SMALL)].groupby(["class", "bypass"])["fct_us"].median()
    rows, groups = [], []
    for flow_class in SMALL:
        groups.append(len(rows))
        for mode in MODES:
            rows.append([TABLE_CLASS[flow_class] if mode == "none" else "", TABLE_MODE[mode],
                         f"{hops[(flow_class, mode)]:.2f}", f"{medians[(flow_class, mode)]:.1f}",
                         f"{timeouts.loc[(flow_class, mode), 'clean_p99']:.1f}",
                         pct(timeouts.loc[(flow_class, mode), "any_timeout_pct"], 2)])
    write_table("uniform-h1", ["Small flows", "Routing", "Hops", "Median ($\\mu$s)", "Clean p99 ($\\mu$s)",
                               "Timeouts"], rows, "llrrrr", groups)


# ---------------------------------------------------------------------------------------
# Figure 2: the models, 01-bypass-model and 03-permutation


def model_checks():
    common.select("03-permutation", BATCH)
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

    # Shortest distances at the paper's scale, which the method section quotes.
    distances = pd.concat([pd.read_csv(p / "distances.csv")
                           for p in sorted((BATCH / common.MODEL_EXPERIMENT).glob("n-1000_*"))])
    distances = distances.groupby("distance")[["fraction", "model_fraction"]].mean()
    rows = [[str(k), pct(100 * v.model_fraction), pct(100 * v.fraction)] for k, v in distances.iterrows()]
    rows.append(["Mean", f"{(distances.index * distances['model_fraction']).sum():.2f}",
                 f"{(distances.index * distances['fraction']).sum():.2f}"])
    write_table("bypass-distances", ["Hops", "Model", "Measured"], rows, "lrr", [len(rows) - 1])
    return pair_loads, checks


def pair_kind(distance, c):
    if distance == 1:
        return KINDS[0]
    if distance == 2:
        return KINDS[1] if c == 1 else (KINDS[2] if c == 2 else KINDS[3])
    return KINDS[4]


def worst_pairs(pair_loads, checks):
    """ns-3's large-flow throughput kept per router pair in 03-permutation, with each
    pair's distance and c, and the worst pair per setting against the checker's ECMP
    prediction for the same permutation (matching 0)."""
    runs = runs_of("03-permutation")
    flows = common.load_flows(runs)
    nodes = int(runs[0].options["nodes"])
    large = flows[flows["class"] == "large"]
    per_pair = large.groupby(["share", "load", "seed", "source_router", "destination_router", "bypass"])[
        "goodput_gbps"].mean().unstack("bypass")
    per_pair["kept"] = per_pair["shortest"] / per_pair["none"]
    per_pair = per_pair.reset_index()
    shape = pair_loads[(pair_loads["nodes"] == nodes) & (pair_loads["matching"] == 0) & (pair_loads["mode"] == "none")]
    shape = shape.rename(columns={"source": "source_router", "destination": "destination_router"})[
        ["seed", "source_router", "destination_router", "distance", "c"]]
    per_pair = per_pair.merge(shape, on=["seed", "source_router", "destination_router"])
    per_pair["kind"] = [pair_kind(d, c) for d, c in zip(per_pair["distance"], per_pair["c"])]

    model = checks[(checks["nodes"] == nodes) & (checks["matching"] == 0) & (checks["mode"] == "shortest")]
    records = []
    for (share, load, seed), group in per_pair.groupby(["share", "load", "seed"]):
        m = model[model["seed"] == seed].sort_values("share")
        records.append({"share": share, "load": load, "seed": seed,
                        "model": np.interp(share, m["share"], m["ecmp_kept"]), "ns3": group["kept"].min()})
    worst = pd.DataFrame(records).groupby(["share", "load"])[["model", "ns3"]].mean()
    rows = [[pct(100 * s), f"{l:g}", pct(100 * v.model, 0), pct(100 * v.ns3, 0)] for (s, l), v in worst.iterrows()]
    write_table("model-vs-ns3", ["$S$", "Load", "Checker (ECMP)", "ns-3 worst pair"], rows, "lrrr")

    # When the fabric saturates: r is in units of a router's full rate, its d fabric links,
    # and its hosts offer hosts/d of that at load 1, so the busiest link fills at load
    # (d / hosts) / r.
    degree, hosts = int(runs[0].options["degree"]), runs[0].hosts
    r_none = model.groupby("seed")["ecmp_r_none"].first().mean()
    rows = []
    for share in sorted(per_pair["share"].unique()):
        r = np.mean([np.interp(share, g["share"], g["ecmp_r"]) for _, g in model.sort_values("share").groupby("seed")])
        rows.append([pct(100 * share), f"{r_none:.1f}", f"{r:.1f}", f"{degree / hosts / r_none:.2f}",
                     f"{degree / hosts / r:.2f}"])
    write_table("permutation-saturation", ["$S$", "$r$, none", "$r$, bypass", "$L^*$, none", "$L^*$, bypass"],
                rows, "lrrrr")
    return per_pair, worst, nodes


def models(checks, worst, nodes):
    """Throughput kept against S: the checker in the bypass's color, the formulas as gray
    references, and on our network ns-3's worst pair at its highest load."""
    color = common.MODE_COLORS["shortest"]
    figure, axes = plt.subplots(1, 2, figsize=(WIDTH, 2.3), sharey=True)
    for axis, scale in zip(axes, [1000, nodes]):
        data = checks[(checks["nodes"] == scale) & (checks["mode"] == "shortest")].groupby("share")[
            ["ecmp_kept", "lp_kept", "model_ecmp_kept", "model_ideal_kept"]].mean()
        degree = int(checks.loc[checks["nodes"] == scale, "degree"].iloc[0])
        axis.plot(data.index * 100, data["ecmp_kept"] * 100, color=color, label="Checker, ECMP")
        axis.plot(data.index * 100, data["lp_kept"] * 100, color=color, linestyle="--", label="Checker, best split")
        axis.plot(data.index * 100, data["model_ecmp_kept"] * 100, color=common.REFERENCE_COLOR, linewidth=1,
                  label="ECMP model")
        axis.plot(data.index * 100, data["model_ideal_kept"] * 100, color=common.REFERENCE_COLOR, linewidth=1,
                  linestyle=":", label="Ideal model")
        owner = "Paper's scale" if scale == 1000 else "Our network"
        axis.set(title=f"{owner}: n = {scale:,}, d = {degree}", xlabel="Small flows' share of bytes, S (%)",
                 xticks=[0, 10, 20, 30])
    load = worst.index.get_level_values("load").max()
    ns3 = worst.xs(load, level="load")["ns3"]
    axes[1].plot(ns3.index * 100, ns3 * 100, linestyle="", marker="o", markersize=6, color=common.INK,
                 label=f"ns-3 worst pair, load {load:g}")
    axes[0].set(ylabel="Throughput kept (%)", ylim=(0, 105))
    figure.tight_layout()
    top_legend(figure, axes[1].get_legend_handles_labels()[0])
    save(figure, "models")


# ---------------------------------------------------------------------------------------
# Figure 3: who pays in the worst case, 03-permutation


def permutation_pairs(per_pair):
    """Each kind of pair as a range, from its worst pair to its mean, at the largest S and
    load: dots, not bars, since the axis does not start at zero."""
    top = per_pair[(per_pair["share"] == per_pair["share"].max()) & (per_pair["load"] == per_pair["load"].max())]
    grouped = top.groupby("kind")["kept"]
    kinds = [k for k in KINDS if k in grouped.groups]
    means = np.array([grouped.mean()[k] * 100 for k in kinds])
    worst = np.array([grouped.min()[k] * 100 for k in kinds])
    color = common.MODE_COLORS["shortest"]
    x = np.arange(len(kinds))
    figure, axis = plt.subplots(figsize=(COLUMN, 2.2))
    reference(axis, 100)
    axis.text(-0.45, 100.5, "No bypass", ha="left", va="bottom", color=common.SECONDARY_INK, fontsize=7)
    axis.vlines(x, worst, means, color=color, linewidth=1.5, zorder=2)
    axis.plot(x, means, linestyle="", marker="o", markersize=7, color=color, label="Mean over pairs and seeds",
              zorder=3)
    axis.plot(x, worst, linestyle="", marker="o", markersize=6, color=color, markerfacecolor="white",
              markeredgecolor=color, markeredgewidth=1.5, label="Worst pair", zorder=3)
    low = min(50, 10 * np.floor(worst.min() / 10))
    axis.set(xticks=x, xticklabels=[k.replace(", ", "\n") for k in kinds], xlim=(-0.5, len(kinds) - 0.5),
             ylim=(low, 110), ylabel="Large-flow throughput kept (%)")
    axis.tick_params(axis="x", length=0)
    figure.tight_layout()
    top_legend(figure, axis.get_legend_handles_labels()[0])
    save(figure, "permutation-pairs")


# ---------------------------------------------------------------------------------------
# The published workloads' S, from their flow-size distributions alone


def cdf_share(path, cutoff):
    """The share of bytes in flows of at most cutoff bytes, for sizes drawn as the
    simulator draws them: uniformly between consecutive points of the CDF."""
    points = np.loadtxt(path, comments="#")
    sizes, probabilities = points[:, 0], points[:, 1]
    total = small = 0.0
    for a, b, p, q in zip(sizes[:-1], sizes[1:], probabilities[:-1], probabilities[1:]):
        mass = q - p
        total += mass * (a + b) / 2
        if b <= cutoff:
            small += mass * (a + b) / 2
        elif a < cutoff:
            small += mass * (cutoff - a) / (b - a) * (a + cutoff) / 2
    return small / total


def workload_shares():
    cutoffs = [10_000, 100_000, 1_000_000]
    rows = [[name] + [pct(100 * cdf_share(WORKLOADS / f"{file}.cdf", c), 2) for c in cutoffs]
            for name, file in [("WebSearch", "websearch"), ("Hadoop", "hadoop")]]
    write_table("workload-shares", ["Workload", "10\\,KB", "100\\,KB", "1\\,MB"], rows, "lrrr")


def main():
    FIGURES.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)
    style()
    print(f"batch: {BATCH}")
    runs, flows = patterns()
    uniform_h1(runs, flows)
    pair_loads, checks = model_checks()
    per_pair, worst, nodes = worst_pairs(pair_loads, checks)
    models(checks, worst, nodes)
    permutation_pairs(per_pair)
    workload_shares()


if __name__ == "__main__":
    main()
