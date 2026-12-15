"""Loads one batch's results, experiments/results/<machine>/<batch>/<experiment>/<run>/,
for the notebooks next to it, one per experiment.  Every table is a polars DataFrame."""

from dataclasses import dataclass
from pathlib import Path

import polars as pl
import polars.selectors as cs

ROOT = Path(__file__).resolve().parents[2]
RESULTS_ROOT = ROOT / "experiments" / "results"
# Where the notebooks write the report's figures and tables.
REPORT_FIGURES = ROOT / "report" / "figures"
REPORT_TABLES = ROOT / "report" / "tables"
# Where the notebooks write the slides' data (drawn by presentation/public/charts.js) and figures.
PRESENTATION_DATA = ROOT / "presentation" / "public" / "data"
PRESENTATION_FIGURES = ROOT / "presentation" / "public" / "figures"

# Matplotlib settings for the report's figures: Times at the two-column page's sizes.
PAPER_STYLE = {"font.family": "serif", "font.serif": ["Times", "STIXGeneral"], "mathtext.fontset": "stix",
               "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "legend.fontsize": 7,
               "xtick.labelsize": 7, "ytick.labelsize": 7, "lines.linewidth": 1, "lines.markersize": 3.5,
               "axes.grid": True, "grid.color": "#e7e7e7", "axes.spines.top": False, "axes.spines.right": False}

# Flows starting this close to either end of a run are left out: the network starts
# empty and drains at the end, so they see less load.
TRIM_FRACTION = 0.1

# The bypass modes analyzed: none, the shortest-path bypass, and the load-aware one (04).
# The simulator also has --bypass=adjacent, which the report sets aside; load_runs skips
# such runs.
MODES = ["none", "shortest", "load-aware"]
SMALL_CLASSES = ["small_adjacent", "small_other"]
# The timeouts a flow can wait for, as load_flows labels them; "none" if it waited for none.
TIMEOUTS = ["data", "handshake", "unfinished"]
# A run's settings, the columns that load_flows and load_drops tag each row with.
SETTINGS = ["pattern", "active", "share", "load", "seed", "bypass"]


def _finished(directory):
    """The finished runs in an experiment's directory: common.sh gives a run its final name
    only once it finishes."""
    for path in sorted(directory.glob("*")):
        if path.suffix not in (".partial", ".failed") and (path / "summary.txt").is_file():
            yield path


def _options(path):
    """A run's command-line options, from its args.txt."""
    return dict(line.lstrip("-").split("=", 1) for line in (path / "args.txt").read_text().split())


@dataclass
class Run:
    """One finished packet-level (ns-3) run."""

    name: str
    path: Path
    options: dict

    @property
    def load(self):
        return float(self.options["load"])

    @property
    def share(self):
        """S, the small flows' share of the bytes offered, from the small and large flow
        sizes and the small flows' share of flows (the simulator's defaults if not set)."""
        small = float(self.options.get("smallBytes", 10_000))
        large = float(self.options.get("largeBytes", 1_000_000))
        fraction = float(self.options.get("smallFraction", 0.9))
        return round(fraction * small / (fraction * small + (1 - fraction) * large), 4)

    @property
    def pattern(self):
        return self.options.get("pattern", "uniform")

    @property
    def active(self):
        """f, the active fraction of routers, for the clique, hubs and matchings patterns."""
        return float(self.options.get("activeFraction", 1))

    @property
    def seed(self):
        return int(self.options["seed"])

    @property
    def bypass(self):
        return self.options.get("bypass", "none")

    def tags(self):
        """The run's settings, as columns to add to each of its rows."""
        return {name: getattr(self, name) for name in SETTINGS}


def load_runs(batch, experiment):
    """The finished runs of one ns-3 experiment in a batch directory, sorted by setting,
    seed and bypass mode."""
    runs = [Run(path.name, path, _options(path)) for path in _finished(batch / experiment)]
    runs = [run for run in runs if run.bypass in MODES]
    return sorted(runs, key=lambda r: (r.pattern, r.active, r.share, r.load, r.seed, MODES.index(r.bypass)))


def load_flows(runs, trim=TRIM_FRACTION):
    """One row per flow, tagged with its run's settings, with:
    - fct_us, infinite for a flow that never finished, so it counts as the slowest;
    - class: small_adjacent (a small flow between neighboring routers), small_other or large;
    - goodput_gbps, its bytes over its FCT;
    - timeout, the timeout it waited for (TIMEOUTS), from the simulator's TCP counts."""
    frames = []
    for run in runs:
        flows = pl.read_csv(run.path / "flows.csv")
        span = flows["start_ns"].max()
        small = pl.col("small") == 1
        frames.append(
            flows.filter(pl.col("start_ns").is_between(trim * span, (1 - trim) * span))
            .with_columns(fct_us=((pl.col("finish_ns") - pl.col("start_ns")) / 1e3).fill_null(float("inf")))
            .with_columns(
                pl.when(small & (pl.col("adjacent") == 1)).then(pl.lit("small_adjacent"))
                .when(small).then(pl.lit("small_other"))
                .otherwise(pl.lit("large")).alias("class"),
                (pl.col("bytes") * 8 / (pl.col("fct_us") * 1e3)).alias("goodput_gbps"),
                pl.when(pl.col("fct_us").is_infinite()).then(pl.lit("unfinished"))
                .when(pl.col("syn_retransmissions") > 0).then(pl.lit("handshake"))
                .when(pl.col("data_timeouts") > 0).then(pl.lit("data"))
                .otherwise(pl.lit("none")).alias("timeout"),
                **{name: pl.lit(value) for name, value in run.tags().items()},
            )
        )
    return pl.concat(frames)


def load_drops(runs):
    """Queue drops per run and port kind (fabric, downlink, host_nic), tagged with the
    run's settings."""
    return pl.concat(
        pl.read_csv(run.path / "links.csv")
        .group_by("port_kind").agg(pl.col("queue_drops").sum())
        .with_columns(**{name: pl.lit(value) for name, value in run.tags().items()})
        for run in runs
    )


def load_model_csv(batch, name, nodes=None, experiment="01-bypass-model"):
    """One CSV of the flow-level checker (test/bypass-model) from every finished run in a
    batch directory, or only those with this many nodes, tagged with its run's nodes,
    degree and seed.  Matching 0 of a seed is the permutation that 02-permutation simulates
    with that seed and network size."""
    frames = []
    for path in _finished(batch / experiment):
        options = _options(path)
        if nodes is not None and int(options["nodes"]) != nodes:
            continue
        # The types come from the whole file, since a column can start with whole numbers
        # (share 0) and turn fractional later.  The checker writes nan where a model does
        # not apply, such as 3-hop pairs' k.
        table = pl.read_csv(path / name, infer_schema_length=None, null_values=["nan"])
        frames.append(table.with_columns(
            nodes=pl.lit(int(options["nodes"])), degree=pl.lit(int(options["degree"])),
            seed=pl.lit(int(options["seed"]))))
    return pl.concat(frames)


def percentile(values, q):
    """The simulator's definition, as an expression over values: the smallest value with at
    least q of them at or below it."""
    return values.sort().gather((values.len() * q).ceil().cast(pl.Int64) - 1).first()


def small_flow_stats(flows, by):
    """Per group of small flows: how many, the median FCT, the clean p99 (of flows that
    waited for no timeout, which is queueing alone) and the percentage that waited for a
    timeout."""
    return (
        flows.filter(pl.col("class").is_in(SMALL_CLASSES))
        .group_by(by)
        .agg(
            flows=pl.len(),
            median_us=pl.col("fct_us").median(),
            clean_p99_us=percentile(pl.col("fct_us").filter(pl.col("timeout") == "none"), 0.99),
            timeout_pct=100 * pl.col("timeout").is_in(TIMEOUTS).mean(),
        )
        .sort(by)
    )


def throughput(where=None):
    """An expression for a group of flows' throughput in Gbps, over only the flows where
    the condition holds if given: all their bytes over their total completion time, what
    the group gets sending its flows one after another.  Unlike the mean of each flow's
    goodput, it weighs a slow flow by the time it takes, so a few fast flows can't hide it."""
    bytes_, fct = pl.col("bytes"), pl.col("fct_us")
    if where is not None:
        bytes_, fct = bytes_.filter(where), fct.filter(where)
    return bytes_.sum() * 8 / (fct.sum() * 1e3)


def large_flow_stats(flows, by):
    """Per group of large flows: how many, their clean throughput (see throughput) over the
    flows that waited for no timeout, which is queueing alone, and the percentage that
    waited for a timeout."""
    clean = pl.col("timeout") == "none"
    return (
        flows.filter(pl.col("class") == "large")
        .group_by(by)
        .agg(flows=pl.len(), clean_throughput=throughput(clean),
             timeout_pct=100 * pl.col("timeout").is_in(TIMEOUTS).mean())
        .sort(by)
    )


def side_by_side(table, index, on, values):
    """The table widened so that each value of on, in order of first appearance, gets its
    own group of the values columns, named "<on value>: <column>"."""
    groups = table[on].unique(maintain_order=True).to_list()
    wide = table.pivot(on=on, index=index, values=values)
    names = {(f"{value}_{group}" if len(values) > 1 else str(group)): f"{group}: {value}"
             for group in groups for value in values}
    return wide.select(*index, *names).rename(names)


def rounded(table, digits):
    """The table with its measured float columns rounded, for display; a run's settings
    (Run.tags), such as S = 0.0089, are left as they are."""
    return table.with_columns((cs.float() - cs.by_name(*SETTINGS, require_all=False)).round(digits))


def pair_modes(table, by):
    """The rows without the bypass beside the same group's with it: one row per group, the
    bypass's columns suffixed _bypass."""
    modes = {mode: table.filter(pl.col("bypass") == mode).drop("bypass") for mode in MODES}
    return modes["none"].join(modes["shortest"], on=by, suffix="_bypass").sort(by)


def change(column):
    """The bypass's change in a column of pair_modes' output, in percent."""
    return 100 * (pl.col(f"{column}_bypass") / pl.col(column) - 1)


def small_flow_change(flows, by):
    """Per group of small flows, the bypass's change: median and clean p99 FCT (%), and the
    timeout rate without and with it, as their difference in percentage points (both modes
    run the same flows, so the share that timed out only because of the bypass) and ratio."""
    stats = pair_modes(small_flow_stats(flows, by + ["bypass"]), by)
    return stats.select(
        *by,
        change("median_us").alias("median %"),
        change("clean_p99_us").alias("clean p99 %"),
        pl.col("timeout_pct").alias("timeouts, none"),
        pl.col("timeout_pct_bypass").alias("timeouts, bypass"),
        (pl.col("timeout_pct_bypass") - pl.col("timeout_pct")).alias("timeouts Δ (points)"),
        (pl.col("timeout_pct_bypass") / pl.col("timeout_pct")).alias("timeouts ×"),
    )


def large_flow_change(flows, by):
    """Per group of large flows, the bypass's change: clean throughput (%), and the timeout
    rate without and with it, as their difference in percentage points.  The two are kept
    apart: a timeout costs a large flow at least 1 ms, so a few of them swamp the queueing
    that clean throughput measures."""
    stats = pair_modes(large_flow_stats(flows, by + ["bypass"]), by)
    return stats.select(
        *by,
        change("clean_throughput").alias("clean throughput %"),
        pl.col("timeout_pct").alias("timeouts, none"),
        pl.col("timeout_pct_bypass").alias("timeouts, bypass"),
        (pl.col("timeout_pct_bypass") - pl.col("timeout_pct")).alias("timeouts Δ (points)"),
    )


def write_presentation_data(name, data):
    """Writes data, plain lists and dicts, to the slides' data/<name>.json."""
    import json

    PRESENTATION_DATA.mkdir(parents=True, exist_ok=True)
    path = PRESENTATION_DATA / f"{name}.json"
    path.write_text(json.dumps(data, indent=1) + "\n")
    print(f"wrote {path.relative_to(ROOT)}")


def records(table, digits=3):
    """A table's rows as dicts for write_presentation_data, with floats rounded."""
    return [{k: round(v, digits) if isinstance(v, float) else v for k, v in row.items()}
            for row in table.iter_rows(named=True)]


# A router pair's kind: its hops, and for 2-hop pairs k, its edge-disjoint shortest paths.
PAIR_KINDS = ["1 hop", "2 hops, k = 1", "2 hops, k = 2", "2 hops, k ≥ 3", "3 hops"]
PAIR = ["seed", "source_router", "destination_router"]


def pair_kinds(runs):
    """Every ordered router pair's kind (PAIR_KINDS) on each topology among runs, from a run's
    links.csv: the topology depends only on the seed.  A 2-hop pair's shortest paths go one
    through each common neighbor, so they are edge-disjoint and k is that count."""
    import numpy as np

    frames = []
    for run in {run.seed: run for run in runs}.values():
        links = pl.read_csv(run.path / "links.csv").filter(pl.col("port_kind") == "fabric")
        n = int(run.options["nodes"])
        adjacent = np.zeros((n, n), dtype=np.int64)
        adjacent[links["from"].to_numpy(), links["to"].to_numpy()] = 1
        common_neighbors = adjacent @ adjacent
        source, destination = np.nonzero(~np.eye(n, dtype=bool))
        neighbors = adjacent[source, destination] == 1
        k = common_neighbors[source, destination]
        kind = np.select([neighbors, k == 0, k == 1, k == 2], PAIR_KINDS[:1] + PAIR_KINDS[4:] + PAIR_KINDS[1:3],
                         default=PAIR_KINDS[3])
        frames.append(pl.DataFrame({"seed": run.seed, "source_router": source, "destination_router": destination,
                                    "pair": kind}).with_columns(pl.col("pair").cast(pl.Enum(PAIR_KINDS))))
    return pl.concat(frames).with_columns(pl.col("seed").cast(pl.Int64),
                                          pl.col("source_router", "destination_router").cast(pl.Int64))


def pair_heatmap(axis, table, value, rows, columns, title, limit, better="low"):
    """A heatmap of value with one row per (setting, pair kind) and one column per (S, load),
    on a diverging scale: blue where the bypass does better than no bypass, orange where worse.
    rows and columns are lists of (label, filter expression); better says which sign is good,
    and the title says so."""
    import numpy as np
    from matplotlib.colors import LinearSegmentedColormap, SymLogNorm

    grid = np.full((len(rows), len(columns)), np.nan)
    for r, (_, row) in enumerate(rows):
        for c, (_, column) in enumerate(columns):
            cell = table.filter(row & column)[value]
            if cell.len():
                grid[r, c] = cell[0]
    good, bad = "#2a6fdb", "#e8743b"  # validated on white
    cmap = LinearSegmentedColormap.from_list("gain-loss", [good, "white", bad] if better == "low" else [bad, "white", good])
    cmap.set_bad("#eeeeee")
    image = axis.imshow(grid, cmap=cmap, norm=SymLogNorm(linthresh=1, vmin=-limit, vmax=limit), aspect="auto")
    for (r, c), v in np.ndenumerate(grid):
        if not np.isnan(v):
            axis.text(c, r, f"{v:.0f}" if abs(v) >= 9.5 else f"{v:.1f}", ha="center", va="center", fontsize=6.5)
    axis.set_xticks(range(len(columns)), [label for label, _ in columns], fontsize=7, rotation=90)
    axis.set_yticks(range(len(rows)), [label for label, _ in rows], fontsize=7)
    axis.set_title(f"{title}\n{'lower' if better == 'low' else 'higher'} is better (blue)", fontsize=9)
    axis.grid(False)
    return image


# The pair heatmaps' shared layout: gain on the left, cost on the right, one row per bypass mode.
MODE_LABELS = {"shortest": "bypass", "load-aware": "load-aware bypass"}
COST_LIMIT = 70  # points
GAIN_LIMITS = {"small": 100, "large": 1000}  # µs; large flows take hundreds of µs, so their median moves further


def setting_label(pattern, active):
    """A traffic setting as every notebook figure names it, e.g. "matchings, f = 0.2"."""
    return f"{pattern}, f = {active:g}"


def pair_sweep(flows, kinds, modes):
    """Per flow size (small, large), setting, S (%), load and pair kind, against no bypass:
    gain_<mode>, how much the median FCT of flows that waited for no timeout falls (µs),
    extra_<mode>, the extra share of flows that waited for a timeout (points),
    net_<mode>, how much the mean FCT falls (µs), the gain net of the timeouts' cost, and
    worse_<mode>, whether the mean FCT is worse on every topology (seed).
    kinds is pair_kinds' table for the flows' topologies."""
    timed_out = pl.col("timeout").is_in(TIMEOUTS)
    index = ["size", "pattern", "active", "share", "load", "pair"]
    flows = (flows
             .with_columns(pl.when(pl.col("class") == "large").then(pl.lit("large")).otherwise(pl.lit("small")).alias("size"),
                           (100 * pl.col("share")).round(1).alias("share"), pl.col("seed").cast(pl.Int64),
                           pl.col("source_router", "destination_router").cast(pl.Int64))
             .join(kinds, on=PAIR))
    sweep = (flows.group_by(*index, "bypass")
             .agg(clean_median=pl.col("fct_us").filter(~timed_out).median(), timeouts=100 * timed_out.mean(),
                  mean=pl.col("fct_us").mean())
             .pivot(on="bypass", index=index, values=["clean_median", "timeouts", "mean"]))
    worse = (flows.group_by(*index, "seed", "bypass").agg(mean=pl.col("fct_us").mean())
             .pivot(on="bypass", index=[*index, "seed"], values="mean")
             .group_by(index).agg(*[(pl.col(mode) > pl.col("none")).all().alias(f"worse_{mode}") for mode in modes]))
    return sweep.join(worse, on=index).with_columns(
        *[(pl.col("clean_median_none") - pl.col(f"clean_median_{mode}")).alias(f"gain_{mode}") for mode in modes],
        *[(pl.col(f"timeouts_{mode}") - pl.col("timeouts_none")).alias(f"extra_{mode}") for mode in modes],
        *[(pl.col("mean_none") - pl.col(f"mean_{mode}")).alias(f"net_{mode}") for mode in modes])


PATTERNS = ["clique", "hubs", "matchings"]  # from spread to concentrated traffic


def pair_layout(settings, table):
    """The pair figures' groupby layout, each level increasing: rows grouped by pair kind (1 hop to
    3 hops), one row per setting (smaller f first, then clique, hubs, matchings); columns grouped by
    load, one column per S. Returns the settings in that order, shares, loads, rows and columns."""
    settings = sorted(settings, key=lambda setting: (setting[1], PATTERNS.index(setting[0])))
    shares, loads = sorted(table["share"].unique()), sorted(table["load"].unique())
    rows = [(setting_label(pattern, active),
             (pl.col("pattern") == pattern) & (pl.col("active") == active) & (pl.col("pair") == kind))
            for kind in PAIR_KINDS for pattern, active in settings]
    columns = [(f"S = {share:g}%", (pl.col("share") == share) & (pl.col("load") == load))
               for load in loads for share in shares]
    return settings, shares, loads, rows, columns


def pair_groups(axis, settings, shares, loads, kinds=True):
    """Group labels and separators for pair_layout: the pair kind left of its rows (if kinds; the
    left column only when rows are shared), the load above its columns."""
    for g, kind in enumerate(PAIR_KINDS):
        if kinds:
            axis.annotate(kind, xy=(0, g * len(settings) + (len(settings) - 1) / 2),
                          xycoords=axis.get_yaxis_transform(), xytext=(-90, 0), textcoords="offset points",
                          ha="right", va="center", fontsize=8, fontweight="bold")
        if g:
            axis.axhline(g * len(settings) - 0.5, color="black", lw=0.8)
    for g, load in enumerate(loads):
        axis.annotate(f"load {load:g}", xy=(g * len(shares) + (len(shares) - 1) / 2, 1),
                      xycoords=axis.get_xaxis_transform(), xytext=(0, 3), textcoords="offset points",
                      ha="center", va="bottom", fontsize=8, fontweight="bold")
        if g:
            axis.axvline(g * len(shares) - 0.5, color="black", lw=0.8)


def pair_figure(sweep, size, settings, modes):
    """pair_sweep's gain (left) and cost (right) for one flow size, one row of heatmaps per mode,
    in pair_layout's groupby layout."""
    import matplotlib.pyplot as plt

    table = sweep.filter(pl.col("size") == size)
    settings, shares, loads, rows, columns = pair_layout(settings, table)
    fig, axes = plt.subplots(len(modes), 2, figsize=(12, len(modes) * (2.5 + 0.28 * len(rows))),
                             sharey=True, squeeze=False, layout="constrained")
    metrics = [("gain", "Gain: median cut, no-timeout flows (µs)", GAIN_LIMITS[size], "high"),
               ("extra", "Cost: extra timeouts (points)", COST_LIMIT, "low")]
    for c, (prefix, name, limit, better) in enumerate(metrics):
        for r, mode in enumerate(modes):
            axis = axes[r][c]
            image = pair_heatmap(axis, table, f"{prefix}_{mode}", rows, columns, f"{name}, {MODE_LABELS[mode]}",
                                 limit, better)
            axis.set_title(axis.get_title(), fontsize=9, pad=16)
            pair_groups(axis, settings, shares, loads, kinds=c == 0)
        fig.colorbar(image, ax=axes[:, c], shrink=0.5, pad=0.02)
    fig.suptitle(f"{size.capitalize()} flows", fontsize=12, fontweight="bold")
    return fig


# Where each policy is free: its mean FCT is not worse on every topology, the rule of the slides'
# verdicts, so noise alone rarely makes a policy look costly. Blue and teal are the
# bypass's and the load-aware bypass's colors in the report; each verdict also carries a mark.
FREE_VERDICTS = [("bypass is free", "#2a6fdb", "B"),
                 ("only the load-aware bypass is free", "#1a9a7a", "LA"),
                 ("neither is free", "#e8743b", ""),
                 ("the bypass is not free; load-aware not run", "#f6c9b0", "–")]


def free_figure(sweep, settings):
    """For every setting and pair kind, small and large flows side by side: which policy is free,
    from pair_sweep's worse_shortest and, where 04 ran, worse_load-aware (null elsewhere)."""
    import matplotlib.pyplot as plt
    import numpy as np
    from matplotlib.colors import ListedColormap
    from matplotlib.patches import Patch

    verdict = (pl.when(~pl.col("worse_shortest")).then(0)
               .when(pl.col("worse_load-aware").is_null()).then(3)
               .when(~pl.col("worse_load-aware")).then(1)
               .otherwise(2))
    table = sweep.with_columns(verdict=verdict)
    settings, shares, loads, rows, columns = pair_layout(settings, table)
    fig, axes = plt.subplots(1, 2, figsize=(12, 2.5 + 0.28 * len(rows)), sharey=True, layout="constrained")
    cmap = ListedColormap([color for _, color, _ in FREE_VERDICTS])
    cmap.set_bad("#eeeeee")
    for axis, size in zip(axes, ["small", "large"]):
        sized = table.filter(pl.col("size") == size)
        grid = np.full((len(rows), len(columns)), np.nan)
        for r, (_, row) in enumerate(rows):
            for c, (_, column) in enumerate(columns):
                cell = sized.filter(row & column)["verdict"]
                if cell.len():
                    grid[r, c] = cell[0]
        axis.imshow(grid, cmap=cmap, vmin=-0.5, vmax=len(FREE_VERDICTS) - 0.5, aspect="auto")
        for (r, c), v in np.ndenumerate(grid):
            if not np.isnan(v):
                axis.text(c, r, FREE_VERDICTS[int(v)][2], ha="center", va="center", fontsize=7,
                          color="white" if v < 2 else "black")
        axis.set_xticks(range(len(columns)), [label for label, _ in columns], fontsize=7, rotation=90)
        axis.set_yticks(range(len(rows)), [label for label, _ in rows], fontsize=7)
        axis.grid(False)
        axis.set_title(f"{size.capitalize()} flows", fontsize=10, fontweight="bold", pad=16)
        pair_groups(axis, settings, shares, loads, kinds=axis is axes[0])
    fig.legend(handles=[Patch(color=color, label=f"{mark}  {label}" if mark else label)
                        for label, color, mark in FREE_VERDICTS] + [Patch(color="#eeeeee", label="no such pairs")],
               loc="outside lower center", ncol=3, frameon=False, fontsize=8)
    fig.suptitle("Where each policy is free: mean FCT not worse than with no bypass on every topology",
                 fontsize=12, fontweight="bold")
    return fig
