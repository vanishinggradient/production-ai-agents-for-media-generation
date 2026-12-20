"""Load a finished Module 3 run into MLflow as traces (lesson 4.3).

    uv run --extra tracing python 04-evaluation-observability-production/code/trace_run.py --run <run folder>

One trace per picture, one span per step (text, image, judge), the judge's verdict as feedback,
the picture attached to its image step, and one extra trace for the fixed cost.
Safe to run twice: records already loaded for this run are skipped (or replaced with --replace).
MLflow address: MLFLOW_TRACKING_URI (default http://127.0.0.1:5000); token: MLFLOW_TRACKING_TOKEN.
"""

from __future__ import annotations

import argparse
import os
from typing import Any
from urllib.parse import urlsplit, urlunsplit

os.environ.setdefault(
    "MLFLOW_ENABLE_ASYNC_TRACE_LOGGING", "false"
)  # feedback needs the trace saved
os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")  # MLflow's tips for coding agents

import mlflow  # noqa: E402
from mlflow.entities import AssessmentSource, SpanType  # noqa: E402
from mlflow.tracing.attachments import Attachment  # noqa: E402

from runfolder import FIXTURE_NOTE, RunFolder, load, span_window_ns  # noqa: E402

DEFAULT_URI = "http://127.0.0.1:5000"
OVERHEAD_ID = "_worker_overhead"
# MLflow trace search cannot filter on a tag named `run_id` (it clashes with its own run id field).
RUN_TAG = "source_run_id"
SPAN_TYPES = {"gpu_tool": SpanType.TOOL, "judge": SpanType.EVALUATOR}
EVENT_ATTRS = (
    "kind",
    "name",
    "group",
    "attempt",
    "status",
    "verdict",
    "t_gen_s",
    "cost_usd",
    "event_id",
    "judge_model",
)


def tracking_uri() -> str:
    uri = os.environ.get("MLFLOW_TRACKING_URI", DEFAULT_URI)
    mlflow.set_tracking_uri(uri)
    return uri


def safe_uri(uri: str) -> str:
    """The address without any user:password part, for printing."""
    parts = urlsplit(uri)
    if not parts.hostname:
        return uri
    netloc = parts.hostname + (f":{parts.port}" if parts.port else "")
    return urlunsplit(parts._replace(netloc=netloc))


def traces_link(uri: str, experiment_id: str) -> str:
    """Where to see an experiment's traces in a browser, over all time (a Module 3 run is
    often older than the UI's default 'Last 7 days'). A browser cannot send the Devlab's
    token, so a remote MLflow is opened through `mlflow_devlab.sh ui` on this laptop."""
    host = urlsplit(uri).hostname or ""
    if host in ("127.0.0.1", "localhost"):
        base = safe_uri(uri).rstrip("/")
    else:
        base = f"http://127.0.0.1:{os.environ.get('MLFLOW_UI_PORT', '5056')}"
    return f"{base}/#/experiments/{experiment_id}/traces?startTimeLabel=ALL"


def search(experiment_id: str, run_id: str, **kwargs: Any) -> list[Any]:
    """All traces of one run in an experiment."""
    return mlflow.search_traces(
        locations=[experiment_id],
        filter_string=f"tags.{RUN_TAG} = '{run_id}'",
        return_type="list",
        **kwargs,
    )


def loaded(experiment_id: str, run_id: str) -> dict[str, list[str]]:
    """record_id -> trace ids already in MLflow for this run."""
    traces = search(experiment_id, run_id, include_spans=False)
    found: dict[str, list[str]] = {}
    for trace in traces:
        found.setdefault(trace.info.tags.get("record_id", ""), []).append(trace.info.trace_id)
    return found


def span_name(event: dict[str, Any]) -> str:
    attempt = event.get("attempt") or 1
    return event["name"] if attempt == 1 else f"{event['name']} #{attempt}"


def load_record(run: RunFolder, record_id: str, events: list[dict[str, Any]], exp_id: str) -> str:
    item = run.item(record_id)
    windows = [span_window_ns(e) for e in events]
    cost = round(sum(e.get("cost_usd") or 0.0 for e in events), 6)
    status, verdict = item["status"], item["verdict"]
    root = mlflow.start_span_no_context(
        f"record {record_id}",
        span_type=SpanType.CHAIN,
        start_time_ns=min(w[0] for w in windows),
        experiment_id=exp_id,
        inputs={"record_id": record_id},
        tags={
            RUN_TAG: run.run_id,
            "record_id": record_id,
            "status": status,
            "verdict": str(verdict),
            "cost_usd": f"{cost:.6f}",
            "fixture": str(run.fake).lower(),
            "timed": str(item["timed"]).lower(),
        },
    )
    last_try = {e["name"]: e["event_id"] for e in events if e["kind"] == "gpu_tool"}
    judged = []
    for event, (start, end) in zip(events, windows, strict=True):
        attrs = {k: event[k] for k in EVENT_ATTRS if event.get(k) is not None}
        if event.get("reasons"):
            attrs["reasons"] = "; ".join(event["reasons"])
        span = mlflow.start_span_no_context(
            span_name(event),
            span_type=SPAN_TYPES.get(event["kind"], SpanType.UNKNOWN),
            parent_span=root,
            start_time_ns=start,
            attributes=attrs,
        )
        outputs = None
        asset = run.asset(record_id, event["name"])
        if asset and last_try.get(event["name"]) == event["event_id"]:
            outputs = {event["name"]: Attachment.from_file(asset)}
        failed = event.get("status") == "failed"
        span.end(outputs=outputs, end_time_ns=end, status="ERROR" if failed else "OK")
        if event["kind"] == "judge" and event.get("verdict"):
            judged.append((span.span_id, event))
    root.end(
        outputs={"status": status, "verdict": verdict, "cost_usd": cost, "fix": item.get("fix")},
        end_time_ns=max(w[1] for w in windows),
    )
    for span_id, event in judged:
        mlflow.log_feedback(
            trace_id=root.trace_id,
            span_id=span_id,
            name="judge_verdict",
            value=event["verdict"],
            source=AssessmentSource(
                source_type="LLM_JUDGE", source_id=event.get("judge_model") or "judge"
            ),
            rationale="; ".join(event.get("reasons") or []) or None,
            metadata={"attempt": str(event.get("attempt"))},
        )
    return root.trace_id


def load_overhead(run: RunFolder, exp_id: str, start_ns: int) -> str:
    """Fixed cost: start-up, model load, waiting and the interrupted Job, paid once per run. The
    run folder has no start time for it, so its span starts at the first picture and lasts as long
    as the model loads; only its cost and duration matter."""
    overhead = run.overhead
    span = mlflow.start_span_no_context(
        "fixed cost",
        span_type=SpanType.WORKFLOW,
        start_time_ns=start_ns,
        experiment_id=exp_id,
        attributes={"jobs": ", ".join(overhead["jobs"]), "load_s": overhead["load_s"]},
        tags={
            RUN_TAG: run.run_id,
            "record_id": OVERHEAD_ID,
            "kind": "overhead",
            "cost_usd": f"{overhead['fixed_usd']:.6f}",
            "fixture": str(run.fake).lower(),
        },
    )
    span.end(
        outputs={"fixed_cost_usd": overhead["fixed_usd"]},
        end_time_ns=start_ns + round(overhead["load_s"] * 1e9),
    )
    return span.trace_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True, help="Module 3 run folder")
    parser.add_argument("--replace", action="store_true", help="delete this run's traces first")
    args = parser.parse_args(argv)

    run = load(args.run)
    uri = tracking_uri()
    experiment = mlflow.set_experiment(run.run_id)
    exp_id = experiment.experiment_id
    existing = loaded(exp_id, run.run_id)
    if args.replace and existing:
        ids = [tid for tids in existing.values() for tid in tids]
        for i in range(0, len(ids), 100):  # MLflow deletes at most 100 traces per call
            mlflow.MlflowClient().delete_traces(exp_id, trace_ids=ids[i : i + 100])
        existing = {}

    records = run.records()
    created = skipped = 0
    for record_id, events in records.items():
        if record_id in existing:
            skipped += 1
            continue
        load_record(run, record_id, events, exp_id)
        created += 1
    if OVERHEAD_ID in existing:
        skipped += 1
    else:
        load_overhead(run, exp_id, min(span_window_ns(e)[0] for e in run.events))
        created += 1

    if run.fake:
        print(FIXTURE_NOTE)
    price = run.summary["prices"]
    print(f"Run {run.run_id}: {len(records)} pictures")
    print(
        f"Prices from {price['from']}: ${price['spot_usd_per_hour']} per Spot GPU-hour, judge "
        f"${price['judge_usd_per_million']['input_per_m']}/${price['judge_usd_per_million']['output_per_m']}"
        " per million tokens in/out"
    )
    print(f"Traces: {created} loaded, {skipped} already there")
    if uri.startswith("http"):
        print(f"Open: {traces_link(uri, exp_id)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
