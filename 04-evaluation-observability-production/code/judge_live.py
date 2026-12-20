"""Judge a Module 3 run's pictures live, with MLflow tracing on (lesson 4.3).

    uv run --extra tracing python 04-evaluation-observability-production/code/judge_live.py --run <run folder>

Reviews pictures that have no review yet with Module 3's judge: the same model
(google/gemma-3-27b-it on Token Factory), instructions and Review schema, and the brief in
`brief()` below. One setting differs: the answer comes back as native structured output, because Module 3's prompted
output sends two system messages, which Token Factory rejects with HTTP 400.

MLflow's PydanticAI tracing records every call as it happens: the request with the picture, the
answer, tokens and time. Each review is saved where Module 3 saves it,
`reviews/<group>/<id>/<hash>.json`, so trace_run.py picks it up. Existing reviews are never
changed: if every picture has one, it judges the first 3 again for the trace only and saves nothing.
Needs NEBIUS_API_KEY (Module 2's code/.env, or your environment). Default: 3 pictures;
--all reviews every picture that has no review.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")  # MLflow's tips for coding agents

import mlflow  # noqa: E402
from mlflow.entities import SpanType  # noqa: E402
from pydantic_ai import Agent, BinaryContent, NativeOutput, UnexpectedModelBehavior  # noqa: E402

from runfolder import MODULE, REPO, RunFolder, load  # noqa: E402
from trace_run import traces_link, tracking_uri  # noqa: E402

sys.path.insert(0, str(REPO / "03-batch-media-generation-at-scale" / "code"))
from batch_costs import picture_brief  # noqa: E402
from module2 import INSTRUCTIONS, VISION_MODEL, Review, judge_model  # noqa: E402


def brief(order: dict[str, Any]) -> str:
    """The checklist the judge reviews a picture against: lesson 3.3's, built from the order in
    the picture's card.json. If your run used its own brief (Homework 3 does), return that here,
    so every review in the run uses one checklist."""
    return picture_brief(order)


def make_judge() -> Agent:
    """Module 3's judge, answering as native structured output."""
    return Agent(
        judge_model(),
        output_type=NativeOutput(Review),
        instructions=INSTRUCTIONS,
        model_settings={"temperature": 0},
    )


def unreviewed(root: Path) -> list[tuple[str, Path]]:
    """(group, picture) for every picture with no review file yet."""
    return [
        (png.parents[2].name, png)
        for png in sorted(root.glob("*/cards/*/illustration.png"))
        if not any((root / "reviews" / png.parents[2].name / png.parent.name).glob("*.json"))
    ]


async def review(
    judge: Agent, run: RunFolder, group: str, png: Path, save: bool = True
) -> dict[str, Any]:
    """Judge one picture inside a traced span; save the review as Module 3 does if `save`."""
    order = json.loads((png.parent / "card.json").read_text())["kid"]
    data = png.read_bytes()
    checklist = brief(order)
    identity = hashlib.sha256(  # Module 3 names a review file after what was judged
        data + checklist.encode() + VISION_MODEL.encode() + INSTRUCTIONS.encode()
    ).hexdigest()
    jobs = run.summary_json.get("jobs")  # lesson 3.2 maps groups to Job IDs
    result: dict[str, Any] = {
        "id": order["id"],
        "name": order.get("name", ""),
        "job_id": jobs.get(group, "") if isinstance(jobs, dict) else "",
        "key": f"runs/03-batch-media-generation-at-scale/{run.run_id}/{png.relative_to(run.path)}",
        "image_sha256": hashlib.sha256(data).hexdigest(),
    }
    with mlflow.start_span(f"judge {order['id']}", span_type=SpanType.CHAIN) as span:
        span.set_inputs({"record_id": order["id"], "group": group, "brief": checklist})
        mlflow.update_current_trace(tags={"record_id": order["id"], "live_judge_of": run.run_id})
        try:
            answer = await judge.run([checklist, BinaryContent(data=data, media_type="image/png")])
            out, usage = answer.output, answer.usage
            result.update(verdict=out.verdict, reasons=out.problems, fix=out.fix)
            result.update(tokens_in=usage.input_tokens, tokens_out=usage.output_tokens)
        except UnexpectedModelBehavior as exc:  # as Module 3: an answer that is not a Review
            result.update(verdict="UNPARSEABLE", reasons=[str(exc)], tokens_in=0, tokens_out=0)
        span.set_outputs({k: result.get(k) for k in ("verdict", "reasons", "fix")})
    if not save:
        return result
    path = run.path / "reviews" / group / order["id"] / f"{identity}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2) + "\n")
    return result


async def judge_all(
    run: RunFolder, todo: list[tuple[str, Path]], save: bool
) -> list[dict[str, Any]]:
    judge = make_judge()
    return [await review(judge, run, group, png, save) for group, png in todo]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True, help="Module 3 run folder")
    parser.add_argument("--limit", type=int, default=3, help="pictures to judge (default 3)")
    parser.add_argument("--all", action="store_true", help="judge every picture with no review")
    args = parser.parse_args(argv)

    run = load(args.run)
    todo, save = unreviewed(run.path), True
    if not todo and args.all:
        print(f"Every picture in {run.run_id} has a review already. Nothing to judge.")
        return 0
    if not todo:  # nothing missing: judge a few again, for the trace only
        pictures = sorted(run.path.glob("*/cards/*/illustration.png"))
        todo, save = [(png.parents[2].name, png) for png in pictures], False
        print("Every picture has a review: judging some again for the trace only (nothing saved).")
    todo = todo if args.all else todo[: args.limit]
    uri = tracking_uri()
    experiment = mlflow.set_experiment(f"{run.run_id}-live-judge")
    # Every model call becomes a span, with its messages and tokens. silent=True hides the
    # PydanticAI deprecation warnings MLflow 3.18's integration prints on each call.
    mlflow.pydantic_ai.autolog(silent=True)
    print(f"Judging {len(todo)} pictures of {run.run_id} with {VISION_MODEL}, traced live.")
    for r in asyncio.run(judge_all(run, todo, save)):
        print(f"  {r['id']}: {r['verdict']}  {'; '.join(r.get('reasons') or [])[:100]}")
    if save:
        left = len(unreviewed(run.path))
        print(f"Saved under {run.path / 'reviews'}. Still without a review: {left}.")
        print("Reload the run's traces so they include the new reviews:")
        print(
            f"  uv run --extra tracing python {MODULE}/code/trace_run.py --run {args.run} --replace"
        )
    if uri.startswith("http"):
        print(f"Open the live traces: {traces_link(uri, experiment.experiment_id)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
