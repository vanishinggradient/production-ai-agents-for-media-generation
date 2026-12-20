"""Compute three numbers from the MLflow traces of a run (lesson 4.3).

    uv run --extra tracing python 04-evaluation-observability-production/code/trace_metrics.py --run <run folder>

Writes runs/04-evaluation-observability-production/<run_id>/trace_metrics.json and prints it next to the run's own
summary.json as a cross-check. Load the traces first with trace_run.py.
"""

from __future__ import annotations

import argparse
import json
import os
from datetime import UTC, datetime
from typing import Any

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")  # MLflow's tips for coding agents

import mlflow  # noqa: E402

from runfolder import FIXTURE_NOTE, MODULE, REJECTED, load, out_dir, percentile  # noqa: E402
from slo import from_summary  # noqa: E402
from trace_run import OVERHEAD_ID, search, tracking_uri  # noqa: E402


def attr(span: Any, key: str, default: Any = None) -> Any:
    return span.attributes.get(key, default)  # trace_run never stores None


def record_stats(trace: Any) -> dict[str, Any]:
    steps = [s for s in trace.data.spans if s.parent_id is not None]
    rejected = {
        attr(s, "attempt")
        for s in steps
        if attr(s, "kind") == "judge" and attr(s, "verdict") in REJECTED
    }
    gpu = [s for s in steps if attr(s, "kind") == "gpu_tool"]
    by_step: dict[str, float] = {}
    for s in steps:
        name = attr(s, "name", s.name)
        by_step[name] = by_step.get(name, 0.0) + attr(s, "cost_usd", 0.0)
    return {
        "record_id": trace.info.tags["record_id"],
        "accepted": trace.info.tags["status"] == "accepted",
        "reviewed": trace.info.tags["status"] != "unreviewed",
        "timed": trace.info.tags["timed"] == "true",
        "seconds": sum(attr(s, "t_gen_s", 0.0) for s in gpu),  # time on the worker: text + image
        "cost_usd": sum(by_step.values()),
        "cost_by_step": {k: round(v, 6) for k, v in sorted(by_step.items(), key=lambda kv: -kv[1])},
        "gpu_s": sum(attr(s, "t_gen_s", 0.0) for s in gpu),
        "rejected_gpu_s": sum(
            attr(s, "t_gen_s", 0.0)
            for s in gpu
            if attr(s, "name") == "image" and attr(s, "attempt") in rejected
        ),
    }


def compute(traces: list[Any], run_id: str, fixture: bool) -> dict[str, Any]:
    records = [record_stats(t) for t in traces if t.info.tags.get("record_id") != OVERHEAD_ID]
    overhead = [t for t in traces if t.info.tags.get("record_id") == OVERHEAD_ID]
    fixed = sum(float(t.info.tags["cost_usd"]) for t in overhead)
    accepted = sum(r["accepted"] for r in records)
    reviewed = sum(r["reviewed"] for r in records)
    step_cost = sum(r["cost_usd"] for r in records)
    total = step_cost + fixed
    gpu_s = sum(r["gpu_s"] for r in records)
    top = max(records, key=lambda r: r["cost_usd"]) if records else None
    timed = [r["seconds"] for r in records if r["timed"]]
    return {
        "run_id": run_id,
        "fixture": fixture,
        "source": "mlflow traces",
        "computed_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "records": {
            "valid": len(records),
            "reviewed": reviewed,
            "accepted": accepted,
            "untimed": sum(not r["timed"] for r in records),
        },
        "success_rate": round(accepted / len(records), 4) if records else None,
        "p95_time_per_asset_s": round(percentile(timed, 95), 3) if timed else None,
        "cost_per_accepted_asset_usd": round(total / accepted, 6) if accepted else None,
        "fixed_cost_share": round(fixed / total, 4) if total else None,
        "rejected_gpu_share": round(sum(r["rejected_gpu_s"] for r in records) / gpu_s, 4)
        if gpu_s
        else None,
        "totals": {
            "step_cost_usd": round(step_cost, 6),
            "fixed_cost_usd": round(fixed, 6),
            "total_cost_usd": round(total, 6),
            "gpu_s": round(gpu_s, 3),
        },
        "most_expensive_record": {k: top[k] for k in ("record_id", "cost_usd", "cost_by_step")}
        if top
        else None,
    }


def fetch(run_folder: str, run_id: str) -> list[Any]:
    """The run's traces, from the experiment named after the run."""
    exp = mlflow.get_experiment_by_name(run_id)
    traces = search(exp.experiment_id, run_id) if exp else []
    if not traces:
        raise SystemExit(
            f"No traces of {run_id} in your MLflow. Load them first:\n"
            f"  uv run --extra tracing python {MODULE}/code/trace_run.py --run {run_folder}"
        )
    return traces


def compare(metrics: dict[str, Any], summary: dict[str, Any]) -> list[tuple[str, Any, Any]]:
    cost, steps = summary.get("cost", {}), summary.get("latency_s", {})
    return [
        ("success rate", metrics["success_rate"], from_summary(summary)["success_rate"]),
        (
            "p95 time per asset (s)",
            metrics["p95_time_per_asset_s"],
            ", ".join(f"{k} {v.get('p95')}" for k, v in steps.items()) + " (per step)",
        ),
        (
            "cost per accepted asset ($)",
            metrics["cost_per_accepted_asset_usd"],
            cost.get("cost_per_accepted_asset_usd"),
        ),
        (
            "fixed cost share",
            metrics["fixed_cost_share"],
            round(cost["fixed_gpu_overhead_usd"] / cost["total_run_usd"], 4)
            if cost.get("total_run_usd")
            else None,
        ),
        ("rejected GPU share", metrics["rejected_gpu_share"], cost.get("rejected_gpu_share")),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True, help="run folder the traces were loaded from")
    args = parser.parse_args(argv)

    run = load(args.run)
    tracking_uri()
    metrics = compute(fetch(args.run, run.run_id), run.run_id, run.fake)
    out = out_dir(run.run_id) / "trace_metrics.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(metrics, indent=2) + "\n")

    if run.fake:
        print(FIXTURE_NOTE)
    recs = metrics["records"]
    if recs["reviewed"] < recs["valid"]:
        print(
            f"The judge reviewed {recs['reviewed']} of {recs['valid']} pictures; an unreviewed "
            "picture does not count as accepted. Review the rest: judge_live.py --all"
        )
    if run.summary["cost"]["basis"] == "step costs + model load only":
        print(
            "summary.json has no total_cost_usd, so start-up and waiting are not counted. "
            "Add your billed total there."
        )
    print(f"{'number':<30}{'from traces':>14}   from the run's files")
    for name, ours, theirs in compare(metrics, run.summary):
        print(f"{name:<30}{str(ours):>14}   {theirs}")
    top = metrics["most_expensive_record"]
    if top:
        steps = ", ".join(f"{k} ${v}" for k, v in list(top["cost_by_step"].items())[:3])
        print(f"Most expensive record: {top['record_id']} (${round(top['cost_usd'], 6)}): {steps}")
    print(f"Wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
