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
