"""Loads experiment results from one batch,
experiments/results/<machine>/<batch>/<experiment>/<run>/, for report_figures.py, and
holds the figures' shared look."""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib.colors
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RESULTS_ROOT = ROOT / "experiments" / "results"

# The sweep the loaders read, 03-load-sweep unless SWEEP says otherwise; report_figures.py
# calls select for each sweep it reads.
SWEEP = os.environ.get("SWEEP", "03-load-sweep")
BASELINE_EXPERIMENT = f"{SWEEP}-baseline"
BYPASS_EXPERIMENT = f"{SWEEP}-bypass"

# What varies between a sweep's runs besides the seed and the bypass mode.  Most sweeps
# vary the offered load.  03-permutation varies the small flows' share of bytes and the
# load, and 04-patterns the traffic pattern and its active fraction as well.  The rest are
# the earlier experiments, kept for the archived results.  06-permutation varies both the small flows' share of bytes and
# the load under permutation traffic, as do 09-small-size and 12-small-size-extended under
# uniform traffic, with larger small flows.  10-websearch and
# 11-hadoop vary the small-flow cutoff on a published flow-size distribution, and the load.
_SWEEP_SETTINGS = {
    "03-permutation": ["share", "load"],
    "04-patterns": ["pattern", "active", "share", "load"],
    "06-permutation": ["share", "load"],
    "09-small-size": ["share", "load"],
    "12-small-size-extended": ["share", "load"],
    "10-websearch": ["cutoff", "load"],
    "11-hadoop": ["cutoff", "load"],
}
SETTINGS = _SWEEP_SETTINGS.get(SWEEP, ["load"])
SETTING = SETTINGS[-1]
SETTING_LABELS = {"load": "Offered load", "share": "Small flows' share of bytes",
                  "cutoff": "Small-flow cutoff", "pattern": "Traffic pattern",
                  "active": "Active fraction of routers"}
SETTING_LABEL = SETTING_LABELS[SETTING]


def _find_batch():
    """The batch to read: RESULTS_DIR if set, otherwise the newest batch with this sweep,
    from the machine in RESULTS_MACHINE ("local" or "remote") if set, and the batch in
    RESULTS_BATCH if set.  Batch names start with the date, so the newest sorts last."""
    if "RESULTS_DIR" in os.environ:
        return Path(os.environ["RESULTS_DIR"])
    machine = os.environ.get("RESULTS_MACHINE", "*")
    batch = os.environ.get("RESULTS_BATCH", "*")
    found = [path for path in RESULTS_ROOT.glob(f"{machine}/{batch}") if (path / BASELINE_EXPERIMENT).is_dir()]
    if not found:
        return RESULTS_ROOT / "no-batch-found"
    return max(found, key=lambda path: (path.name, path.parent.name))


RESULTS = _find_batch()
MACHINE, BATCH = RESULTS.parent.name, RESULTS.name


def select(sweep, results_dir):
    """Points every loader and table at one sweep in one batch, as if the module had been
    imported with SWEEP=sweep and RESULTS_DIR=results_dir.  For scripts that read several
    sweeps, such as experiments/analysis/report_figures.py."""
    global SWEEP, BASELINE_EXPERIMENT, BYPASS_EXPERIMENT, SETTINGS, SETTING, SETTING_LABEL
    global RESULTS, MACHINE, BATCH
    SWEEP = sweep
    BASELINE_EXPERIMENT, BYPASS_EXPERIMENT = f"{sweep}-baseline", f"{sweep}-bypass"
    SETTINGS = _SWEEP_SETTINGS.get(sweep, ["load"])
    SETTING = SETTINGS[-1]
    SETTING_LABEL = SETTING_LABELS[SETTING]
    RESULTS = Path(results_dir)
    MACHINE, BATCH = RESULTS.parent.name, RESULTS.name

# Flows starting this close to either end of the run are left out by default: the
# network starts empty and drains at the end, so they see less load.
TRIM_FRACTION = 0.1

# The bypass modes analyzed.  The simulator also supports --bypass=adjacent, which the
# report sets aside (Section 3); load_runs skips such runs.
MODES = ["none", "shortest"]
MODE_NAMES = {"none": "No bypass", "shortest": "Shortest-path bypass"}
# One color scheme for every figure.  Hue says which routing a mark shows, blue without
# the bypass and orange with it; gray marks a reference, such as a model or the 0% and
# 100% lines.  The two hues stay apart under color blindness, and markers also tell the
# modes apart.
MODE_COLORS = {"none": "#257de0", "shortest": "#f47230"}
MODE_MARKERS = {"none": "o", "shortest": "^"}
# With the bypass, S is a magnitude, so its values take one orange hue from light to dark,
# from the bypass orange (OKLab lightness 0.70, 0.58, 0.33): 1 KB, 10 KB and 47.6 KB small
# flows, S = 0.9, 8.3 and 30%.
SHARE_COLORS = {0.0089: "#f47230", 0.0826: "#c4511a", 0.3: "#5a2206"}


def share_color(share):
    """The color of the S in SHARE_COLORS nearest share."""
    return SHARE_COLORS[min(SHARE_COLORS, key=lambda s: abs(s - share))]


def share_label(share):
    """S as a percentage, to one decimal: 0.9%, 8.3%, 30%."""
    return f"S = {round(100 * share, 1):g}%"
INK = "#191919"
SECONDARY_INK = "#666666"
REFERENCE_COLOR = "#666666"
GRID_COLOR = "#e7e7e7"
AXIS_COLOR = "#c2c2c2"
SMALL_CLASSES = ["small_adjacent", "small_other"]

# The handshake timeout is this many minimum RTOs: see ConnTimeout in
# src/tcp/tcp-experiment.cc.
CONN_TIMEOUT_RTOS = 10


@dataclass
class Run:
    name: str
    path: Path
    options: dict
    meta: dict
    summary: dict = field(repr=False)

    @property
    def load(self):
        return float(self.options["load"])

    @property
    def hosts(self):
        # The simulator's default, for runs that don't set it.
        return int(self.options.get("hostsPerRouter", 1))

    @property
    def share(self):
        """S, the small flows' share of the bytes offered, for the two-size workload.  It
        is the share the bypass moves, the S of the report's models.  NaN for a flow-size
        CDF."""
        if "flowSizeCdf" in self.options:
            return float("nan")
        # The simulator's defaults, for runs that don't set them.
        small = float(self.options.get("smallBytes", 10_000))
        large = float(self.options.get("largeBytes", 1_000_000))
        fraction = float(self.options.get("smallFraction", 0.9))
        return round(fraction * small / (fraction * small + (1 - fraction) * large), 4)

    @property
    def cutoff(self):
        """The largest flow size counted as small, in bytes: smallThreshold, which
        defaults to the small flow size."""
        return int(self.options.get("smallThreshold", self.options.get("smallBytes", 10_000)))

    @property
    def scenario(self):
        """A label for the run's condition other than load and seed: the start of its name
        (such as fraction-0.95 in fraction-0.95_load-0.3_seed-561), or "default" when the
        name has no other condition."""
        name = self.name.removeprefix(f"{self.bypass}_")
        return name.split("_load-")[0] if "_load-" in name else "default"

    @property
    def setting(self):
        """This run's values of SETTINGS: one value, or a tuple when there are several."""
        values = tuple(getattr(self, s) for s in SETTINGS)
        return values[0] if len(values) == 1 else values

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


def _parse_summary(text):
    summary = {}
    summary["min_rto_us"] = float(re.search(r"min-rto-us=(\S+)", text)[1])
    match = re.search(r"completed=(\d+)/(\d+) .*sim_end_us=(\S+)", text)
    summary["completed"], summary["flows"] = int(match[1]), int(match[2])
    summary["sim_end_us"] = float(match[3])
    summary["link_gbps"] = float(re.search(r"link-gbps=(\S+)", text)[1])
    summary["fabric_queue"] = int(re.search(r"fabric-queue=(\d+)", text)[1])
    summary["drops"] = {k: int(v) for k, v in re.findall(r"(\w+)=(\d+)", re.search(r"^drops (.*)$", text, re.M)[1])}
    summary["path_lengths"] = {
        name: {int(h): float(f) for h, f in re.findall(r"L(\d+)=(\S+)", line)}
        for name, line in re.findall(r"^path_length_fraction_(\w+) (.*)$", text, re.M)
    }
    summary["fct_us"] = {
        name: {k: float(v) for k, v in re.findall(r"(p50|p99|p999|max)=(\S+)", line)}
        for name, line in re.findall(r"^fct_us class=(\w+) (.*)$", text, re.M)
    }
    return summary


def _peak_memory_mb(path):
    if not path.exists():
        return np.nan
    text = path.read_text()
    macos = re.search(r"(\d+)\s+maximum resident set size", text)
    if macos:
        return int(macos[1]) / 1e6
    linux = re.search(r"Maximum resident set size \(kbytes\): (\d+)", text)
    return int(linux[1]) / 1e3 if linux else np.nan


def load_runs(experiment):
    """Finished runs of one experiment, sorted by setting, seed, and bypass mode."""
    runs = []
    for path in sorted((RESULTS / experiment).glob("*")):
        # A run is only finished once common.sh renames it to its final name.
        if path.suffix in (".partial", ".failed") or not (path / "summary.txt").is_file():
            continue
        options = dict(
            line.lstrip("-").split("=", 1) for line in (path / "args.txt").read_text().split()
        )
        if options.get("bypass", "none") not in MODES:
            continue
        meta = dict(line.split(": ", 1) for line in (path / "meta.txt").read_text().splitlines())
        meta["peak_memory_mb"] = _peak_memory_mb(path / "resources.log")
        runs.append(Run(path.name, path, options, meta, _parse_summary((path / "summary.txt").read_text())))
    return sorted(runs, key=lambda r: (r.setting, r.seed, MODES.index(r.bypass)))


# The flow-level check of the bypass models (test/bypass-model), in the same batch; it was
# 05-bypass-model in the archived results.
MODEL_EXPERIMENT = "01-bypass-model"


def load_model_checks(experiment=None):
    """The finished runs of MODEL_EXPERIMENT in this batch, as two tables tagged with each
    run's nodes, degree and seed: oversubscription per permutation, bypass mode and share,
    and each pair's busiest links under ECMP.  Matching 0 of a seed is the permutation that
    06-permutation simulates with that seed and network size."""
    oversubscription, pairs = [], []
    for path in sorted((RESULTS / (experiment or MODEL_EXPERIMENT)).glob("*")):
        if path.suffix in (".partial", ".failed") or not (path / "summary.txt").is_file():
            continue
        options = dict(line.lstrip("-").split("=", 1) for line in (path / "args.txt").read_text().split())
        tags = {"nodes": int(options["nodes"]), "degree": int(options["degree"]), "seed": int(options["seed"])}
        oversubscription.append(pd.read_csv(path / "oversubscription.csv").assign(**tags))
        pairs.append(pd.read_csv(path / "pairs.csv").assign(**tags))
    if not oversubscription:
        return pd.DataFrame(), pd.DataFrame()
    return pd.concat(oversubscription, ignore_index=True), pd.concat(pairs, ignore_index=True)


def load_flows(runs, trim=TRIM_FRACTION):
    """One row per flow, with fct_us.  An unfinished flow has an infinite FCT, so it
    counts as the worst flow in a percentile instead of disappearing."""
    frames = []
    for run in runs:
        flows = pd.read_csv(run.path / "flows.csv")
        span_ns = flows["start_ns"].max()
        flows = flows[flows["start_ns"].between(trim * span_ns, (1 - trim) * span_ns)].copy()
        flows["fct_us"] = (flows["finish_ns"] - flows["start_ns"]) / 1e3
        flows["fct_us"] = flows["fct_us"].fillna(np.inf)
        flows["class"] = np.select(
            [(flows["small"] == 1) & (flows["adjacent"] == 1), flows["small"] == 1],
            ["small_adjacent", "small_other"],
            "large",
        )
        flows["goodput_gbps"] = flows["bytes"] * 8 / (flows["fct_us"] * 1e3)
        flows["timeout"] = _timeouts(flows, run.summary["min_rto_us"])
        flows["load"], flows["hosts"], flows["share"] = run.load, run.hosts, run.share
        flows["cutoff"] = run.cutoff
        flows["pattern"], flows["active"] = run.pattern, run.active
        flows["seed"], flows["bypass"] = run.seed, run.bypass
        frames.append(flows)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def _timeouts(flows, min_rto_us):
    """Which timeout, if any, a flow waited for: "handshake" for a lost SYN or SYN-ACK,
    "data" for a retransmission timeout, "unfinished", or "none".

    Runs since the simulator counts them (syn_retransmissions and data_timeouts in
    flows.csv) use the counts, for every flow.  Older runs infer them for small flows from
    completion time: a small flow that loses nothing finishes in well under the minimum
    RTO, so one that took at least the connection timeout lost its handshake, and one that
    took at least the minimum RTO and retransmitted data waited for a data timeout (see
    timeout_caveat).  There, large flows get "unknown" unless they waited for the
    connection timeout."""
    fct = flows["fct_us"]
    if "data_timeouts" in flows:
        return np.select(
            [~np.isfinite(fct), flows["syn_retransmissions"] > 0, flows["data_timeouts"] > 0],
            ["unfinished", "handshake", "data"],
            "none",
        )
    small = flows["small"] == 1
    retransmitted = flows["data_retransmissions"] > 0
    return np.select(
        [~np.isfinite(fct), fct >= CONN_TIMEOUT_RTOS * min_rto_us, ~small, (fct >= min_rto_us) & retransmitted],
        ["unfinished", "handshake", "unknown", "data"],
        "none",
    )


def timeout_caveat(flows):
    """A warning when these flows' small flows are larger than the 10 KB the timeout
    inference was designed for, or None."""
    if "data_timeouts" in flows:
        return None
    largest = flows.loc[flows["small"] == 1, "bytes"].max()
    if largest > 10_000:
        return (f"Timeouts are inferred from completion time: a data timeout needs at least 1 ms and a "
                f"data retransmission, and a lost handshake at least 10 ms. These small flows are up to "
                f"{largest / 1000:g} KB, so a few that were slow from queueing and had only a fast "
                f"retransmit, or took 10 ms from queueing alone, may count as timeouts.")
    return None


def timeout_table(flows, by):
    """For small flows: the percentage that waited for each kind of timeout, and FCT
    percentiles in microseconds of those that did not, which is the queueing alone."""

    def describe(group):
        timeout = group["timeout"]
        clean = group.loc[timeout == "none", "fct_us"].to_numpy()
        return pd.Series(
            {
                "flows": len(group),
                "data_timeout_pct": 100 * (timeout == "data").mean(),
                "handshake_timeout_pct": 100 * (timeout == "handshake").mean(),
                "any_timeout_pct": 100 * timeout.isin(["data", "handshake", "unfinished"]).mean(),
                "clean_p50": percentile(clean, 0.50) if len(clean) else np.nan,
                "clean_p99": percentile(clean, 0.99) if len(clean) else np.nan,
                "clean_max": clean.max() if len(clean) else np.nan,
            }
        )

    small = flows[flows["class"].isin(SMALL_CLASSES)]
    table = small.groupby(by, sort=True).apply(describe, include_groups=False)
    return table.astype({"flows": int})


def mean_hops_table(runs):
    """Mean fabric hops of delivered packets, including ACKs, by class, mode and setting."""
    paths = path_table(runs)
    paths["weighted"] = paths["hops"] * paths["fraction"]
    per_run = paths.groupby(["class", "bypass", *SETTINGS, "seed"])["weighted"].sum()
    return per_run.groupby(["class", "bypass", *SETTINGS]).mean().unstack(SETTINGS)


def goodput_table(flows, by):
    """Large-flow goodput in Gbps: each flow's bytes over its FCT.  The low percentiles
    are the slowest flows, which a hotspot would hurt first."""
    large = flows[flows["class"] == "large"]

    def describe(group):
        goodput = group["goodput_gbps"].to_numpy()
        return pd.Series(
            {
                "flows": len(goodput),
                "mean": goodput.mean(),
                "p50": percentile(goodput, 0.50),
                "p10": percentile(goodput, 0.10),
                "p1": percentile(goodput, 0.01),
            }
        )

    table = large.groupby(by, sort=True).apply(describe, include_groups=False)
    return table.astype({"flows": int})


def percentile(values, q):
    """The simulator's definition: the smallest value with at least q of the data at or
    below it."""
    return np.percentile(values, q * 100, method="inverted_cdf")


def fct_table(flows, by):
    """Flow counts and FCT percentiles in microseconds, pooling everything in each group."""

    def describe(group):
        fct = group["fct_us"].to_numpy()
        return pd.Series(
            {
                "flows": len(fct),
                "unfinished": int(np.isinf(fct).sum()),
                "p50": percentile(fct, 0.50),
                "p99": percentile(fct, 0.99),
                "p99.9": percentile(fct, 0.999),
                "beyond_p99": int(len(fct) * 0.01),
            }
        )

    table = flows.groupby(by, sort=True).apply(describe, include_groups=False)
    return table.astype({"flows": int, "unfinished": int, "beyond_p99": int})


def load_links(runs):
    """One row per directed fabric link, with its utilization while flows kept arriving,
    which is when the network carries the offered load, and whether its queue ever filled."""
    frames = []
    for run in runs:
        links = pd.read_csv(run.path / "links.csv")
        # Newer files also include host-facing ports; older files contain fabric only.
        if "port_kind" in links.columns:
            links = links[links["port_kind"] == "fabric"].copy()
        last_start_ns = pd.read_csv(run.path / "flows.csv", usecols=["start_ns"])["start_ns"].max()
        capacity_bytes = run.summary["link_gbps"] * 1e9 / 8 * last_start_ns * 1e-9
        links["utilization"] = links["sent_bytes_during_arrivals"] / capacity_bytes
        links["filled"] = links["max_queue_packets"] >= run.summary["fabric_queue"]
        links["load"], links["hosts"], links["share"] = run.load, run.hosts, run.share
        links["cutoff"] = run.cutoff
        links["seed"], links["bypass"] = run.seed, run.bypass
        frames.append(links)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def link_table(links, by):
    """How evenly traffic spreads across links."""
    return links.groupby(by).agg(
        mean_utilization=("utilization", "mean"),
        p99_utilization=("utilization", lambda u: percentile(u.to_numpy(), 0.99)),
        max_utilization=("utilization", "max"),
        hotspot_ratio=("utilization", lambda u: u.max() / u.mean()),
        share_of_links_filled=("filled", "mean"),
        mean_queue_packets=("mean_queue_packets_during_arrivals", "mean"),
    )


def path_table(runs):
    """Share of delivered packets at each fabric hop count."""
    rows = [
        {"bypass": run.bypass, "load": run.load, "hosts": run.hosts, "share": run.share, "cutoff": run.cutoff,
         "pattern": run.pattern, "active": run.active, "seed": run.seed, "class": name, "hops": hops,
         "fraction": fraction}
        for run in runs
        for name, lengths in run.summary["path_lengths"].items()
        for hops, fraction in lengths.items()
    ]
    return pd.DataFrame(rows)


def setup_plots():
    """The shared look: white surface, hairline horizontal grid, no left spine or y ticks
    (the grid carries the values), gray axis text, and markers ringed in white so they
    stay legible where they cross a line."""
    plt.rcParams.update(
        {
            "figure.dpi": 110,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "savefig.facecolor": "white",
            "axes.edgecolor": AXIS_COLOR,
            "axes.linewidth": 0.8,
            "axes.labelcolor": SECONDARY_INK,
            "axes.titlecolor": INK,
            "axes.titlesize": 11,
            "axes.labelsize": 10,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "axes.axisbelow": True,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.spines.left": False,
            "grid.color": GRID_COLOR,
            "grid.linewidth": 0.8,
            "xtick.color": SECONDARY_INK,
            "ytick.color": SECONDARY_INK,
            "xtick.major.size": 3,
            "xtick.major.width": 0.8,
            "xtick.minor.size": 0,
            "ytick.major.size": 0,
            "ytick.minor.size": 0,
            "xtick.labelsize": 9,
            "ytick.labelsize": 9,
            "legend.frameon": False,
            "legend.fontsize": 9,
            "lines.linewidth": 2,
            "lines.markersize": 7,
            "lines.markeredgecolor": "white",
            "lines.markeredgewidth": 0.8,
            "lines.solid_capstyle": "round",
            "lines.solid_joinstyle": "round",
        }
    )


def load_colors(values):
    """Matplotlib's default colors (tab10: blue, orange, green, red, ...) for loads, in
    order, as most papers' plots use them."""
    values = sorted(set(values))
    return {value: matplotlib.colors.to_hex(plt.get_cmap("tab10")(i)) for i, value in enumerate(values)}


