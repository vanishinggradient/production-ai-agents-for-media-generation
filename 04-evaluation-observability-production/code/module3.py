"""Read a Module 3 run folder as a RunFolder (lessons 4.3 and 4.4).

Module 3 keeps a run in two places. Your local folder (`03-.../code/runs/<project>/<bucket>/<run_id>/`)
has `summary.json`, `before-resume.json` and the judge's reviews in `reviews/<group>/<id>/*.json`.
The bucket prefix (`runs/03-batch-media-generation-at-scale/<run_id>/`) has, per Job group,
`<group>/cards/<id>/illustration.png` and, if the Job finished, `<group>/metrics_batch.json`.
Copy the bucket prefix into the local folder once (code/README.md) and point Module 4 at that folder.

Each picture becomes one record with three steps: `text` and `image` on the GPU worker, then
`judge`. Times come from the worker's `metrics_batch.json`: its start, the model load, then each
order's text and image latency in the order it drew them. A Job stopped before writing its
metrics (the interrupted one) has no per-order times: its records are marked untimed and left out
of p95. Costs use the rates your run recorded in summary.json, else those in prices.yaml; whatever
the run's total cost has left after the per-order costs (start-up, model load, waiting, the
interrupted Job) becomes the fixed cost.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

from runfolder import REJECTED, RunFolder, percentile

PRICES = Path(__file__).with_name("prices.yaml")
JUDGE_MODEL = "google/gemma-3-27b-it"  # Module 3's VISION_MODEL
NOT_DRAWN = {"MISSING", "INVALID"}
STATUS = {"PASS": "accepted", None: "unreviewed"}  # any other verdict: rejected


def _json(path: Path) -> Any:
    return json.loads(path.read_text()) if path.exists() else None


def _iso(ts: datetime) -> str:
    return ts.isoformat().replace("+00:00", "Z")


def _latest_review(folder: Path) -> dict[str, Any] | None:
    files = sorted(folder.glob("*.json"), key=lambda p: p.stat().st_mtime)
    return json.loads(files[-1].read_text()) if files else None


def _p95(values: list[float]) -> float | None:
    return round(percentile(values, 95), 3) if values else None


def prices(summary: dict[str, Any]) -> dict[str, Any]:
    """The run's own rates (lesson 3.2 or 3.3 summary.json), else prices.yaml."""
    rate = (summary.get("cost") or {}).get("spot_usd_per_hour") or summary.get("spot_usd_per_hour")
    judge = summary.get("judge_usd_per_million")
    if rate and judge:
        return {"spot_usd_per_hour": rate, "judge_usd_per_million": judge, "from": "summary.json"}
    defaults = yaml.safe_load(PRICES.read_text())
    return {
        "spot_usd_per_hour": rate or defaults["spot_usd_per_hour"],
        "judge_usd_per_million": judge or defaults["judge_usd_per_million"],
        "from": "summary.json and prices.yaml" if rate or judge else "prices.yaml",
    }


def load_module3(root: Path) -> RunFolder:
    summary = _json(root / "summary.json") or {}
    price = prices(summary)
    rate, judge_price = price["spot_usd_per_hour"], price["judge_usd_per_million"]
    before = _json(root / "before-resume.json") or {}
    jobs = summary.get("jobs") or {}  # lesson 3.2: group -> Job ID
    job_ids = list(jobs.values()) or summary.get("job_ids") or []  # Homework 3: a list
    groups = sorted(
        (p.parent.name for p in root.glob("*/cards")),
        key=lambda g: (list(jobs).index(g) if g in jobs else len(jobs), g),
    )

    events: list[dict[str, Any]] = []
    items: dict[str, dict[str, Any]] = {}
    assets: dict[tuple[str, str], Path] = {}
    attempts: dict[str, int] = {}
    latencies: dict[str, list[float]] = {"text": [], "image": []}
    load_s = 0.0
    for group in groups:
        metrics = _json(root / group / "metrics_batch.json")
        steps = (metrics or {}).get("steps", {})
        text = steps.get("text", {}).get("latency_s", {})
        image = steps.get("illustration", {}).get("latency_s", {})
        if metrics:
            load = sum(steps[s].get("load_s") or 0.0 for s in steps)
            load_s += load
            cursor = datetime.fromisoformat(metrics["started_at"]) + timedelta(seconds=load)
        drawn = [p.parent.name for p in sorted((root / group / "cards").glob("*/illustration.png"))]
        order = [i for i in image if i in drawn] + [i for i in drawn if i not in image]
        for rid in order:
            attempt = attempts[rid] = attempts.get(rid, 0) + 1
            timed = rid in image
            review = _latest_review(root / "reviews" / group / rid) or {}
            verdict = review.get("verdict")
            if timed:
                t_text, t_image = text.get(rid, 0.0), image[rid]
                latencies["text"].append(t_text)
                latencies["image"].append(t_image)
                text_end = cursor + timedelta(seconds=t_text)
                cursor = image_end = text_end + timedelta(seconds=t_image)
            else:  # no worker timings: place it at the time its picture was saved
                saved = (before.get(rid) or {}).get("last_modified")
                image_end = text_end = datetime.fromisoformat(saved) if saved else None
                t_text = t_image = None
            base = {"record_id": rid, "attempt": attempt, "group": group}
            for name, end, secs in (("text", text_end, t_text), ("image", image_end, t_image)):
                events.append(
                    {
                        **base,
                        "event_id": f"{group}-{rid}-{name}",
                        "kind": "gpu_tool",
                        "name": name,
                        "status": "failed" if name == "image" and verdict in NOT_DRAWN else "ok",
                        "t_gen_s": secs,
                        "cost_usd": round(secs * rate / 3600, 6) if secs is not None else 0.0,
                        "timestamp": _iso(end) if end else None,
                    }
                )
            if review:
                tokens_in, tokens_out = review.get("tokens_in", 0), review.get("tokens_out", 0)
                judge_cost = (
                    tokens_in * judge_price["input_per_m"]
                    + tokens_out * judge_price["output_per_m"]
                ) / 1e6
                events.append(
                    {
                        **base,
                        "event_id": f"{group}-{rid}-judge",
                        "kind": "judge",
                        "name": "judge",
                        "verdict": verdict,
                        "reasons": review.get("reasons") or [],
                        "judge_model": summary.get("judge_model") or JUDGE_MODEL,
                        "t_gen_s": 0.0,  # Module 3 does not record how long a review took
                        "cost_usd": round(judge_cost, 6),
                        "timestamp": _iso(image_end) if image_end else None,
                    }
                )
            assets[(rid, "image")] = root / group / "cards" / rid / "illustration.png"
            items[rid] = {
                "status": STATUS.get(verdict, "rejected"),
                "verdict": verdict,
                "timed": timed,
                "fix": review.get("fix"),
            }

    # Records with no time at all fall back to the run's first known time.
    first = min((e["timestamp"] for e in events if e["timestamp"]), default=_iso(datetime.now()))
    for event in events:
        event["timestamp"] = event["timestamp"] or first

    gpu_s = sum(e["t_gen_s"] or 0.0 for e in events if e["kind"] == "gpu_tool")
    rejected_s = sum(
        e["t_gen_s"] or 0.0
        for e in events
        if e["name"] == "image" and items[e["record_id"]]["verdict"] in REJECTED
    )
    record_cost = sum(e["cost_usd"] for e in events)
    judge_cost = sum(e["cost_usd"] for e in events if e["kind"] == "judge")
    gpu_estimate = (summary.get("cost") or {}).get("spot_usd_estimate")  # lesson 3.2's summary
    if summary.get("total_cost_usd") is not None:  # Homework 3's summary
        total, basis = summary["total_cost_usd"], "total_cost_usd in summary.json"
    elif gpu_estimate is not None:
        total, basis = gpu_estimate + judge_cost, "lesson 3.2's Spot estimate + judge tokens"
    else:  # no total at all: count at least the model load
        total, basis = record_cost + load_s * rate / 3600, "step costs + model load only"
    total = round(total, 6)
    fixed = max(total - record_cost, 0.0)
    accepted = sum(i["status"] == "accepted" for i in items.values())
    reviewed = sum(i["status"] != "unreviewed" for i in items.values())
    return RunFolder(
        path=root,
        summary={
            "run_id": summary.get("run_id") or root.name,
            "fake": bool(summary.get("fake")),
            "records": {"valid": len(items), "reviewed": reviewed, "accepted": accepted},
            "latency_s": {k: {"p95": _p95(v)} for k, v in latencies.items()},
            "cost": {
                "total_run_usd": total,
                "basis": basis,
                "fixed_gpu_overhead_usd": round(fixed, 6),
                "cost_per_accepted_asset_usd": round(total / accepted, 6) if accepted else None,
                "rejected_gpu_share": round(rejected_s / gpu_s, 4) if gpu_s else None,
            },
            "prices": price,
        },
        summary_json=summary,
        events=events,
        overhead={"jobs": job_ids, "load_s": round(load_s, 3), "fixed_usd": round(fixed, 6)},
        items=items,
        assets=assets,
    )
