#!/usr/bin/env python3
"""Cost per asset from one Sana run's timings, the way lesson 05 does it.

Reads the `metrics.json` that code/nb-first-generation-local.ipynb writes to
code/runs/01-consistent-media-generation-on-serverless-gpus/<timestamp>Z/, splits the run
into a fixed part (startup and model load, paid once) and a per-asset part (one generation),
and projects the cost per asset at N = 1, 10 and 1000.

Run it from the lesson's code/ folder, so `common` is importable:

    uv run python ../../my-homework/hw1/cost.py ../../my-homework/hw1/sample_metrics.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

MODULE = "01-consistent-media-generation-on-serverless-gpus"

# The notebook imports from code/: find it the same way, so this runs from code/ or the
# repo root. Generated cost.py lives outside code/, so its own folder isn't on sys.path.
_candidates = [Path.cwd(), Path.cwd() / "code", Path.cwd() / MODULE / "code"]
_found = [p for p in _candidates if (p / "common.py").is_file()]
if not _found:
    sys.exit("Run this from the repo's lesson 01 code/ folder (common.py not found)")
sys.path.insert(0, str(_found[0].resolve()))

from common import calculate_cost  # noqa: E402

# Preemptible L40S, eu-north1, as of the runs we could check:
#   01-consistent-media-generation-on-serverless-gpus/01-landscape.md:127
#     "an L40S template costs $0.7492/h preemptible or $1.5484/h on-demand"
#     (prices in eu-north1, 11 Nov 2026, Nebius pricing)
#   README.md:128 "02 | ... | $0.75 per hour, fixed preemptible price, read 2026-11-16"
# Lesson 05's price table has no L40S row, so those two lines are the source. Spot prices
# move every 15 minutes; check https://docs.nebius.com/compute/resources/pricing before
# quoting a number. Pass --rate to use what your run actually paid.
DEFAULT_RATE = 0.7492


def load_timings(path: Path) -> dict:
    """The notebook's metrics.json. latency_s is a list (batch files use a dict)."""
    if not path.expanduser().is_file():
        raise SystemExit(f"{path}: no such file")
    data = json.loads(path.expanduser().read_text())
    latencies = data.get("latency_s")
    if isinstance(latencies, dict):
        latencies = list(latencies.values())
    if not latencies:
        raise SystemExit(f"{path}: no latency_s values, so there is nothing to cost")
    data["latency_s"] = [float(value) for value in latencies]
    return data


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("metrics", type=Path, help="path to the run's metrics.json")
    parser.add_argument(
        "--rate",
        type=float,
        default=DEFAULT_RATE,
        help=f"USD per GPU-hour, billed per second (default: {DEFAULT_RATE}, preemptible L40S)",
    )
    args = parser.parse_args(argv)

    run = load_timings(args.metrics)

    # Endpoint runs record the wait for the model server (ready_wait_s) and leave startup_s
    # null; DevLab runs record the in-process load (load_s) instead.
    startup_s = run.get("startup_s") or 0.0
    ready_s = run.get("ready_wait_s") or run.get("load_s") or 0.0
    latencies = run["latency_s"]

    result = calculate_cost(
        startup_s=startup_s,
        ready_s=ready_s,
        latency_s=latencies,
        price_per_hour=args.rate,
        counts=(1, 10, 1000),
    )
    projected = result["projected_compute_usd_per_asset"]
    median_s = statistics.median(latencies)

    mode = run.get("mode", "unknown")
    print(f"Input     {args.metrics}  ({mode} run, {len(latencies)} assets)")
    print(f"Rate      ${args.rate:.4f}/hour  (${args.rate / 3600:.7f}/second)")
    print()
    print(f"Median generation     {median_s:.3f} s per asset")
    print(f"Fixed cost per run    ${result['fixed_run_usd']:.4f}"
          f"  (startup {startup_s:.1f} s + model ready {ready_s:.1f} s)")
    print(f"Cost per asset        ${result['marginal_compute_usd']:.6f}"
          f"  (one generation at {median_s:.3f} s)")
    print()
    print("Projected cost per asset, fixed part split across the batch")
    for n in (1, 10, 1000):
        print(f"  N = {n:<5}  ${projected[str(n)]:.6f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
