"""A finished Module 3 run as one list of steps (lessons 4.3 and 4.4). module3.py reads the run
folder; this file holds what the lessons share. Only judge_live.py writes to a run folder: it adds
reviews for pictures that have none.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
MODULE = Path(__file__).resolve().parents[1].name  # this module's folder, whatever it is called
REJECTED = {"RETRY", "WEAK"}  # judge verdicts that send a picture back
FIXTURE_NOTE = "FIXTURE: fake run; these numbers illustrate the method, they are not measurements."


@dataclass
class RunFolder:
    path: Path
    summary: dict[str, Any]  # numbers module3.py works out from the run's files
    summary_json: dict[str, Any]  # your summary.json as you wrote it
    events: list[dict[str, Any]]  # one per step: text, image, judge
    overhead: dict[str, Any] = field(default_factory=dict)  # Jobs, model load, fixed cost
    items: dict[str, dict[str, Any]] = field(default_factory=dict)  # record -> final state
    assets: dict[tuple[str, str], Path] = field(default_factory=dict)  # (record, step) -> file

    @property
    def run_id(self) -> str:
        return str(self.summary["run_id"])

    @property
    def fake(self) -> bool:
        return bool(self.summary.get("fake"))

    def records(self) -> dict[str, list[dict[str, Any]]]:
        """Steps grouped by record, in the order they finished."""
        grouped: dict[str, list[dict[str, Any]]] = {}
        for event in self.events:
            grouped.setdefault(event["record_id"], []).append(event)
        for events in grouped.values():
            events.sort(key=lambda e: span_window_ns(e)[1])  # stable: ties keep logged order
        return dict(sorted(grouped.items()))

    def item(self, record_id: str) -> dict[str, Any]:
        """The record's final state: `status` (accepted, rejected, unreviewed), `verdict`, `timed`,
        `fix`."""
        return self.items.get(record_id, {})

    def asset(self, record_id: str, step: str) -> Path | None:
        """The picture a step drew, if it is on disk."""
        return self.assets.get((record_id, step))


def load(path: str | Path) -> RunFolder:
    """Load a Module 3 run folder: your local run folder with its bucket files copied in."""
    root = Path(path)
    if not root.is_dir():
        raise FileNotFoundError(f"Run folder not found: {root}")
    if not any(root.glob("*/cards")):
        raise FileNotFoundError(
            f"{root} has no <group>/cards/ folders. Use your Module 3 run folder with its bucket "
            "files copied in (see code/README.md), or the fixture data/m3-fake."
        )
    from module3 import load_module3

    return load_module3(root)


def span_window_ns(event: dict[str, Any]) -> tuple[int, int]:
    """(start, end) in epoch nanoseconds. `timestamp` is when a step ended."""
    end = datetime.fromisoformat(event["timestamp"].replace("Z", "+00:00"))
    end_ns = int(end.timestamp() * 1_000_000) * 1_000
    duration_ns = round(float(event.get("t_gen_s") or 0.0) * 1e9)
    return end_ns - duration_ns, end_ns


def percentile(values: list[float], q: float) -> float:
    """Linear interpolation between closest ranks (numpy's default)."""
    xs = sorted(values)
    k = (len(xs) - 1) * q / 100
    lo, hi = math.floor(k), math.ceil(k)
    return xs[lo] + (xs[hi] - xs[lo]) * (k - lo)


def out_dir(run_id: str) -> Path:
    """Where the lesson writes its outputs for a run (Git ignores runs/)."""
    return REPO / "runs" / MODULE / run_id
