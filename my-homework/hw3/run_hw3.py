"""Homework 3 driver: 200 illustrations, one interrupted group, then a spare GPU.

The flow is the one from lessons 3.1, 3.2 and 3.3:

1. Split 200 orders into eight groups of 25.
2. Send g01 to a worker that pauses after five pictures, cancel it and snapshot
   the complete PNGs.
3. Send only the missing IDs to g01-resume.
4. Send g02 through g08 in waves of ``--parallel``.
5. Stop submitting when the estimated GPU spend or the deadline limit trips.
6. Judge the surviving pictures with the lesson 2.4 judge.
7. Write ``summary.json`` in the homework template shape and ``answers.md``.

The course helpers do the work. This file only orchestrates them. Run a dry run
first; it needs no bucket, no credentials and submits nothing::

    uv run python my-homework/hw3/run_hw3.py --dry-run
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

CODE = Path(__file__).resolve().parents[2] / "03-batch-media-generation-at-scale" / "code"
if str(CODE) not in sys.path:
    sys.path.insert(0, str(CODE))

DATA = Path(__file__).resolve().parents[2] / "examples" / "mediafactory" / "data" / "kids.csv"
OUT = Path(__file__).resolve().parent

from batch_costs import review_picture, split_kids  # noqa: E402
from batch_jobs import (  # noqa: E402
    TERMINAL,
    Order,
    SpotBatch,
    read_rows,
    wait_for_jobs,
)
from module2 import live_judge  # noqa: E402
from spot_resume import (  # noqa: E402
    cancel_and_wait,
    drawn_order_ids,
    fingerprints,
    finished_time,
    first_snapshot,
    job_info,
    submit_pausing_worker,
    wait_for_pictures,
)

# The H100 quotes the 3.3 and 3.4 notebooks use (nb-batch-costs.ipynb and
# nb-run-limits.ipynb): 0.85 USD per H100-hour for Spot.
SPOT_USD_PER_HOUR = 0.85
# Judge list price from the same notebooks: USD per million tokens.
JUDGE_INPUT_PER_M = 0.10
JUDGE_OUTPUT_PER_M = 0.30

INTERRUPTED_LABEL = "g01"

# The homework template keys. Keep this list and the summary in step.
SUMMARY_KEYS = [
    "records",
    "completed_records",
    "outcome",
    "job_ids",
    "peak_parallel_jobs",
    "actual_wall_min",
    "total_cost_usd",
    "accepted_illustrations",
    "reviewed_illustrations",
    "completed_before_interruption",
    "generated_on_resume",
    "regenerated_count",
]


@dataclass
class Config:
    """The command line, kept as data so tests can build it directly."""

    run_name: str = "hw3-vg-1"
    bucket: str = ""
    group_size: int = 25
    parallel: int = 1
    pause_after: int = 5
    review: str = "all"
    budget_usd: float = 10.0
    deadline_min: float = 180.0
    min_pass_rate: float = 0.5
    spot_rate: float = SPOT_USD_PER_HOUR
    dry_run: bool = False


@dataclass
class Attempt:
    """One Job's create-to-finish window, including cancelled attempts."""

    label: str
    job_id: str
    created: datetime
    finished: datetime

    @property
    def seconds(self) -> float:
        return max(0.0, (self.finished - self.created).total_seconds())


def fill_text(order: Order) -> None:
    """Fill the worker's required text fields from the ID, age and wishlist.

    The shipped 200-order CSV has only ``id``, ``name``, ``age`` and ``wishlist``.
    Lesson 3.1 reads a CSV that already has ``wish``, ``greeting`` and ``prompt``;
    this is the same idea, written here so the homework file stays unchanged.
    """
    name = order["name"]
    age = order["age"]
    wishlist = order["wishlist"]
    order["wish"] = (
        f"Dear {name}, at {age} you have a big imagination. "
        f"I heard you wished for {wishlist}. I hope this picture makes you smile."
    )
    order["greeting"] = f"Happy holidays, {name}! I heard you wished for {wishlist}."
    order["prompt"] = (
        f"A holiday storybook illustration of a {age}-year-old child happily using "
        f"{wishlist}. Whimsical children's-book style, warm colors, a cozy winter scene, "
        "gentle snow. No lettering, no words, no logos, no brand names."
    )


def load_orders(path: Path = DATA) -> list[Order]:
    """Read the 200 orders in their original order and fill the text fields."""
    orders = read_rows(path)
    if len({order["id"] for order in orders}) != len(orders):
        raise ValueError("Each order needs a unique ID.")
    for order in orders:
        fill_text(order)
    return orders


def replacement_orders(group: list[Order], before: dict[str, Any]) -> list[Order]:
    """The replacement gets exactly the IDs that have no complete PNG yet."""
    return [order for order in group if order["id"] not in before]


def regenerated_ids(before: dict[str, Any], drawn: Iterable[str]) -> list[str]:
    """IDs the replacement drew again even though a complete PNG already existed."""
    return sorted(set(before).intersection(drawn))


def plan_waves(entries: list[tuple[str, list[Order]]], parallel: int) -> list[list[tuple[str, list[Order]]]]:
    """Split the remaining groups into submission waves of at most ``parallel``."""
    if parallel < 1:
        raise ValueError("Use at least one parallel Job.")
    return [entries[start : start + parallel] for start in range(0, len(entries), parallel)]


def planned_peak(waves: list[list[tuple[str, list[Order]]]]) -> int:
    """The most Jobs a single wave will put in a non-terminal state together."""
    return max([len(wave) for wave in waves] + [1])


def limit_reason(
    spent_usd: float, elapsed_min: float, budget_usd: float, deadline_min: float
) -> str | None:
    """Return the first limit that trips before a new wave, or None."""
    if spent_usd >= budget_usd:
        return "budget_limit"
    if elapsed_min >= deadline_min:
        return "deadline_limit"
    return None


def gpu_spend(attempts: Iterable[Attempt], rate: float = SPOT_USD_PER_HOUR) -> float:
    """Price every Job's create-to-finish seconds at the Spot rate."""
    return sum(attempt.seconds for attempt in attempts) / 3600 * rate


def judge_spend(reviews: Iterable[dict[str, Any]]) -> float:
    """Price the recorded judge tokens the way batch_costs.py does."""
    tokens_in = sum(int(review.get("tokens_in", 0)) for review in reviews)
    tokens_out = sum(int(review.get("tokens_out", 0)) for review in reviews)
    return (tokens_in * JUDGE_INPUT_PER_M + tokens_out * JUDGE_OUTPUT_PER_M) / 1e6


def build_summary(
    *,
    records: int,
    completed: int,
    outcome: str,
    job_ids: list[str],
    peak_parallel_jobs: int,
    wall_min: float,
    total_cost_usd: float,
    accepted: int,
    reviewed: int,
    before_ids: list[str],
    resume_ids: list[str],
    regenerated_count: int,
) -> dict[str, Any]:
    """Build the summary with exactly the homework template keys, in order."""
    return {
        "records": records,
        "completed_records": completed,
        "outcome": outcome,
        "job_ids": job_ids,
        "peak_parallel_jobs": peak_parallel_jobs,
        "actual_wall_min": round(wall_min, 2),
        "total_cost_usd": round(total_cost_usd, 4),
        "accepted_illustrations": accepted,
        "reviewed_illustrations": reviewed,
        "completed_before_interruption": before_ids,
        "generated_on_resume": resume_ids,
        "regenerated_count": regenerated_count,
    }


def write_outputs(
    summary: dict[str, Any],
    *,
    original_fingerprints_unchanged: bool,
    out_dir: Path = OUT,
) -> None:
    """Write summary.json and the four one-line answers."""
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    answers = [
        "# Homework 3 answers",
        "",
        (
            "Q1. Minutes from the first Job submission to the end of reviews: "
            f"{summary['actual_wall_min']}"
        ),
        f"Q2. Highest number of Spot Jobs running at once: {summary['peak_parallel_jobs']}",
        (
            "Q3. Estimated cost in USD, including recovery and reviews: "
            f"{summary['total_cost_usd']}"
        ),
        (
            "Q4. Previously saved pictures the replacement drew again: "
            f"{summary['regenerated_count']}"
        ),
        "",
        (
            "Recovery check. Original fingerprints unchanged after the replacement: "
            f"{original_fingerprints_unchanged}"
        ),
        "",
    ]
    (out_dir / "answers.md").write_text("\n".join(answers))


def merge_leading_system_messages(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Join consecutive leading system messages into one, separated by a blank line.

    google/gemma-3-27b-it on Token Factory rejects [system, system, user]. The
    lesson judge sends two system messages (instructions plus the PromptedOutput
    template), so merge them before the request leaves the client.
    """
    count = 0
    while count < len(messages) and messages[count].get("role") == "system":
        count += 1
    if count < 2:
        return messages
    texts = [_content_text(message.get("content")) for message in messages[:count]]
    merged = {**messages[0], "content": "\n\n".join(texts)}
    return [merged, *messages[count:]]


def _content_text(content: Any) -> str:
    """Read the text from an OpenAI message content string or part list."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = []
        for part in content:
            if isinstance(part, dict) and isinstance(part.get("text"), str):
                parts.append(part["text"])
            elif isinstance(part, str):
                parts.append(part)
        return "\n\n".join(parts)
    return "" if content is None else str(content)


def make_judge() -> Any:
    """Build the live judge and merge leading system messages before the request."""
    judge = live_judge()
    completions = judge.model.client.chat.completions
    original = completions.create

    async def create(*args: Any, **kwargs: Any) -> Any:
        if "messages" in kwargs:
            kwargs["messages"] = merge_leading_system_messages(kwargs["messages"])
        elif args:
            args = (merge_leading_system_messages(args[0]), *args[1:])
        return await original(*args, **kwargs)

    completions.create = create
    return judge


def record_attempt(
    batch: SpotBatch,
    label: str,
    job_id: str,
    *,
    clock: Callable[[], datetime],
) -> Attempt:
    """Read a terminal Job's create and finish times for the cost estimate."""
    job = job_info(job_id)
    created = datetime.fromisoformat(job["metadata"]["created_at"])
    fallback = {"fallback_key": "before-resume.json"} if label == INTERRUPTED_LABEL else {}
    try:
        finished = finished_time(batch, label, job, **fallback)
    except ValueError:
        # Some Spot failures have no end timestamp. Use the moment we looked.
        finished = clock()
    return Attempt(label=label, job_id=job_id, created=created, finished=finished)


def active_jobs(labels: Iterable[str], job_ids: dict[str, str]) -> int:
    """Count Jobs in a non-terminal state, the homework's peak-parallel measure."""
    count = 0
    for label in labels:
        try:
            state = job_info(job_ids[label])["status"]["state"]
        except Exception:
            state = "UNKNOWN"
        if state not in TERMINAL:
            count += 1
    return count


def job_start_time(job_id: str, fallback: datetime) -> datetime:
    """Use the first Job's creation time so a rerun counts the whole run."""
    try:
        return datetime.fromisoformat(job_info(job_id)["metadata"]["created_at"])
    except Exception:
        return fallback


def short_error(exc: BaseException, limit: int = 200) -> str:
    """One short line for a judge failure, without a traceback."""
    text = str(exc).strip().replace("\n", " ")
    return (text or exc.__class__.__name__)[:limit]


def cancel_unfinished(submitted: list[tuple[str, str]]) -> None:
    """Best-effort cleanup after a failure or Ctrl-C. Never hide the first error."""
    for label, job_id in submitted:
        try:
            if job_info(job_id)["status"]["state"] not in TERMINAL:
                cancel_and_wait(job_id, label)
        except Exception as exc:
            print(f"Could not cancel {label} ({job_id}): {exc}", flush=True)


async def execute_run(
    config: Config,
    batch: SpotBatch,
    judge: Any,
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    out_dir: Path = OUT,
) -> dict[str, Any]:
    """Run the batch, the interruption and the reviews. No dry run here."""
    orders = load_orders(DATA)
    groups = split_kids(orders, config.group_size)
    if len(groups) < 2:
        raise ValueError("Split the orders into at least two groups.")
    if not 0 < config.pause_after < len(groups[0]):
        raise ValueError("Pause after at least one picture and before the group finishes.")

    labels = [f"g{index:02d}" for index in range(1, len(groups) + 1)]
    job_ids: dict[str, str] = {}
    attempts: list[Attempt] = []
    submitted: list[tuple[str, str]] = []
    peak = 0
    outcome = "completed"
    resume_label: str | None = None
    before: dict[str, Any] = {}
    drawn: set[str] = set()
    reviewed_pictures: list[dict[str, Any]] = []

    t0 = clock()
    wall_start = t0
    try:
        # Group 1: pause after a few pictures, cancel, then snapshot the complete PNGs.
        first_label = labels[0]
        first_job = submit_pausing_worker(batch, first_label, groups[0], config.pause_after)
        # The wall clock spans the original run, including a rerun. The deadline
        # check below still uses t0 so a rerun does not skip finished groups.
        wall_start = job_start_time(first_job, t0)
        job_ids[first_label] = first_job
        submitted.append((first_label, first_job))
        peak = max(peak, active_jobs([first_label], job_ids))
        wait_for_pictures(batch, first_job, first_label, config.pause_after)
        cancel_and_wait(first_job, first_label)
        before = first_snapshot(batch, first_label)
        attempts.append(record_attempt(batch, first_label, first_job, clock=clock))
        print(f"Saved before interruption: {len(before)} complete pictures", flush=True)

        # Resume only the orders without a complete PNG.
        replacement = replacement_orders(groups[0], before)
        if replacement:
            resume_label = f"{first_label}-resume"
            resume_job = batch.submit(resume_label, replacement)
            job_ids[resume_label] = resume_job
            submitted.append((resume_label, resume_job))
            peak = max(peak, active_jobs([resume_label], job_ids))
            states = wait_for_jobs({resume_label: resume_job})
            attempts.append(record_attempt(batch, resume_label, resume_job, clock=clock))
            print(f"{resume_label}: {states[resume_label]}", flush=True)
            drawn = set(drawn_order_ids(batch, resume_label))

        # Check that the original files did not change after recovery.
        after = fingerprints(batch, first_label)
        originals_unchanged = after == before
        print(f"Original fingerprints unchanged: {originals_unchanged}", flush=True)

        # Remaining groups in waves of --parallel, checking limits before each wave.
        entries = list(zip(labels[1:], groups[1:], strict=True))
        for wave in plan_waves(entries, config.parallel):
            spent = gpu_spend(attempts, config.spot_rate)
            elapsed = (clock() - t0).total_seconds() / 60
            reason = limit_reason(spent, elapsed, config.budget_usd, config.deadline_min)
            if reason:
                outcome = reason
                print(f"Stopping before {wave[0][0]}: {reason}", flush=True)
                break
            wave_ids = {}
            for label, children in wave:
                wave_ids[label] = batch.submit(label, children)
                job_ids[label] = wave_ids[label]
                submitted.append((label, wave_ids[label]))
            peak = max(peak, active_jobs(wave_ids, job_ids))
            states = wait_for_jobs(wave_ids)
            for label in wave_ids:
                attempts.append(record_attempt(batch, label, wave_ids[label], clock=clock))
                print(f"{label}: {states[label]}", flush=True)

        # Read the complete PNGs once, then judge them in input order.
        output_labels = [first_label]
        if resume_label:
            output_labels.append(resume_label)
        output_labels.extend(label for label in labels[1:] if label in job_ids)
        pictures: dict[str, str] = {}
        for label in output_labels:
            for child_id in fingerprints(batch, label):
                pictures.setdefault(child_id, label)

        if not pictures:
            raise RuntimeError("No complete PNGs were saved. Nothing to review.")

        limit = None if config.review == "all" else int(config.review)
        review_errors = 0
        for order in orders:
            if order["id"] not in pictures:
                continue
            if limit is not None and len(reviewed_pictures) >= limit:
                break
            label = pictures[order["id"]]
            brief = (
                f"Storybook scene: {order['prompt']}\n"
                f"Must show: a child using this gift: {order['wishlist']}.\n"
                "Must not show: lettering or logos."
            )
            try:
                review = await review_picture(
                    batch,
                    label,
                    job_ids[label],
                    order,
                    judge,
                    brief=brief,
                )
            except Exception as exc:
                print(
                    f"Review failed for {order['id']}: {short_error(exc)}. Retrying once.",
                    flush=True,
                )
                try:
                    review = await review_picture(
                        batch,
                        label,
                        job_ids[label],
                        order,
                        judge,
                        brief=brief,
                    )
                except Exception as retry_exc:
                    review = {
                        "id": order["id"],
                        "verdict": "ERROR",
                        "reasons": [short_error(retry_exc)],
                    }
                    review_errors += 1
            reviewed_pictures.append(review)
            if len(reviewed_pictures) % 25 == 0:
                print(f"Reviewed {len(reviewed_pictures)} pictures", flush=True)

        print(f"Review errors: {review_errors}", flush=True)
        end = clock()
    except BaseException:
        cancel_unfinished(submitted)
        raise

    accepted = sum(review.get("verdict") == "PASS" for review in reviewed_pictures)
    reviewed = sum(
        review.get("verdict") not in {"MISSING", "INVALID", "ERROR"}
        for review in reviewed_pictures
    )
    if reviewed and accepted / reviewed < config.min_pass_rate and outcome == "completed":
        outcome = "pass_rate_below_minimum"

    total_cost = gpu_spend(attempts, config.spot_rate) + judge_spend(reviewed_pictures)
    summary = build_summary(
        records=len(orders),
        completed=len(pictures),
        outcome=outcome,
        job_ids=list(job_ids.values()),
        peak_parallel_jobs=peak,
        wall_min=(end - wall_start).total_seconds() / 60,
        total_cost_usd=total_cost,
        accepted=accepted,
        reviewed=reviewed,
        before_ids=sorted(before),
        resume_ids=sorted(drawn),
        regenerated_count=len(regenerated_ids(before, drawn)),
    )
    write_outputs(summary, original_fingerprints_unchanged=originals_unchanged, out_dir=out_dir)
    return summary


def dry_run(config: Config) -> dict[str, Any]:
    """Print the plan without touching a bucket, credentials or the Nebius CLI."""
    orders = load_orders(DATA)
    groups = split_kids(orders, config.group_size)
    if len(groups) < 2:
        raise ValueError("Split the orders into at least two groups.")
    if not 0 < config.pause_after < len(groups[0]):
        raise ValueError("Pause after at least one picture and before the group finishes.")

    labels = [f"g{index:02d}" for index in range(1, len(groups) + 1)]
    waves = plan_waves(list(zip(labels[1:], groups[1:], strict=True)), config.parallel)
    replacement = groups[0][config.pause_after:]

    print("HW3 dry run: no Jobs submitted, no bucket or credentials used.")
    print(f"Records: {len(orders)}")
    print(f"Groups: {len(groups)} x up to {config.group_size}")
    for label, group in zip(labels, groups, strict=True):
        print(f"  {label} ({len(group)}): {', '.join(order['id'] for order in group)}")
    print(f"Interrupted group: {labels[0]}")
    print(f"Pause point: {config.pause_after} pictures")
    print(
        f"Replacement IDs ({labels[0]}-resume): "
        f"{', '.join(order['id'] for order in replacement)}"
    )
    print(f"Planned peak parallel Jobs: {planned_peak(waves)}")
    return {
        "records": len(orders),
        "groups": {
            label: [order["id"] for order in group]
            for label, group in zip(labels, groups, strict=True)
        },
        "interrupted": labels[0],
        "pause_after": config.pause_after,
        "replacement": [order["id"] for order in replacement],
        "planned_peak": planned_peak(waves),
    }


def parse_args(argv: list[str] | None = None) -> Config:
    """Read the command line, with BUCKET as the bucket default."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-name", default="hw3-vg-1")
    parser.add_argument("--bucket", default=os.getenv("BUCKET") or "")
    parser.add_argument("--group-size", type=int, default=25)
    parser.add_argument("--parallel", type=int, default=1)
    parser.add_argument("--pause-after", type=int, default=5)
    parser.add_argument("--review", default="all")
    parser.add_argument("--budget-usd", type=float, default=10.0)
    parser.add_argument("--deadline-min", type=float, default=180.0)
    parser.add_argument("--min-pass-rate", type=float, default=0.5)
    parser.add_argument("--spot-rate", type=float, default=SPOT_USD_PER_HOUR)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    if args.review != "all":
        if not args.review.isdigit():
            parser.error("--review takes 'all' or a whole number")
        args.review = str(int(args.review))
    if args.parallel < 1:
        parser.error("--parallel must be at least 1")
    if args.group_size < 1:
        parser.error("--group-size must be at least 1")
    if args.spot_rate <= 0:
        parser.error("--spot-rate must be positive")
    return Config(
        run_name=args.run_name,
        bucket=args.bucket,
        group_size=args.group_size,
        parallel=args.parallel,
        pause_after=args.pause_after,
        review=args.review,
        budget_usd=args.budget_usd,
        deadline_min=args.deadline_min,
        min_pass_rate=args.min_pass_rate,
        spot_rate=args.spot_rate,
        dry_run=args.dry_run,
    )


def main(argv: list[str] | None = None) -> int:
    """Dry run, or open the batch and judge and run the whole flow."""
    config = parse_args(argv)
    if config.dry_run:
        dry_run(config)
        return 0
    if not config.bucket:
        raise SystemExit("Set BUCKET or pass --bucket.")
    batch = SpotBatch(config.bucket, run_id=config.run_name)
    judge = make_judge()
    summary = asyncio.run(execute_run(config, batch, judge))
    print(json.dumps(summary, indent=2))
    print((OUT / "answers.md").read_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
