#!/usr/bin/env python3
"""Keep this checkout up to date by running `git pull --ff-only` on an interval.

Meant to run in a tmux pane next to the slide server, so the slides follow main:

    python3 presentation/autopull.py              # pull every 2 minutes
    python3 presentation/autopull.py --interval 60
    python3 presentation/autopull.py --once       # pull once and exit

Only fast-forwards: if local commits or edits get in the way, the pull fails, the
error is logged, and the next round tries again. Nothing local is ever overwritten.
Stop it with Ctrl-C.
"""

import argparse
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def log(msg: str) -> None:
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}", flush=True)


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(REPO), *args],
        capture_output=True,
        text=True,
        timeout=60,
    )


def pull() -> None:
    before = git("rev-parse", "--short", "HEAD").stdout.strip()
    try:
        result = git("pull", "--ff-only", "--quiet")
    except subprocess.TimeoutExpired:
        log("git pull timed out; will retry")
        return
    if result.returncode != 0:
        log("git pull failed:\n  " + (result.stderr or result.stdout).strip().replace("\n", "\n  "))
        return
    after = git("rev-parse", "--short", "HEAD").stdout.strip()
    if before == after:
        log(f"up to date at {after}")
    else:
        changed = git("diff", "--stat", before, after).stdout.rstrip()
        log(f"updated {before} -> {after}\n{changed}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--interval", type=float, default=120, help="seconds between pulls (default 120)")
    parser.add_argument("--once", action="store_true", help="pull once and exit")
    args = parser.parse_args()

    log(f"watching {REPO}" + ("" if args.once else f", pulling every {args.interval:g} s"))
    try:
        while True:
            pull()
            if args.once:
                return 0
            time.sleep(args.interval)
    except KeyboardInterrupt:
        log("stopped")
        return 0


if __name__ == "__main__":
    sys.exit(main())
