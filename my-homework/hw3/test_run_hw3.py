"""Offline tests for the Homework 3 driver. No bucket, GPU or judge calls."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import run_hw3


class FakeBatch:
    """The small part of SpotBatch that the driver uses, with a submit log."""

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.prefix = "runs/hw3-test"
        self.run_id = "hw3-test"
        self.submitted: list[tuple[str, list[str]]] = []

    def submit(self, label: str, children, **_kwargs) -> str:
        self.submitted.append((label, [order["id"] for order in children]))
        return f"job-{label}"


class FakeCompletions:
    """Capture the messages that reach the OpenAI client."""

    def __init__(self) -> None:
        self.requests: list[list[dict]] = []

    async def create(self, *_args, **kwargs):
        self.requests.append(kwargs["messages"])
        return "ok"


class FakeJudge:
    """The nested client shape that make_judge wraps."""

    def __init__(self) -> None:
        self.completions = FakeCompletions()
        self.model = SimpleNamespace(
            client=SimpleNamespace(
                chat=SimpleNamespace(completions=self.completions)
            )
        )


def fake_clock() -> datetime:
    return datetime(2026, 12, 21, 0, 0, tzinfo=UTC)


def late_clock() -> datetime:
    return datetime(2026, 12, 21, 3, 0, tzinfo=UTC)


def make_fakes(monkeypatch, groups, before_ids, resume_ids, drawn, *, job_minutes=10):
    """Wire the driver's course helpers to deterministic local fakes."""
    batch = FakeBatch(Path("/tmp/hw3-fake"))
    states: dict[str, str] = {}
    created = datetime(2026, 12, 21, 0, 0, tzinfo=UTC)
    finished = created + timedelta(minutes=job_minutes)

    monkeypatch.setattr(
        run_hw3,
        "submit_pausing_worker",
        lambda b, label, children, pause_after: b.submit(label, children),
    )
    monkeypatch.setattr(run_hw3, "wait_for_pictures", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        run_hw3, "cancel_and_wait", lambda job_id, label: states.__setitem__(job_id, "CANCELLED")
    )

    def fake_first_snapshot(_batch, _label):
        return {child_id: {"key": child_id} for child_id in before_ids}

    def fake_fingerprints(_batch, label):
        if label == "g01":
            return {child_id: {"key": child_id} for child_id in before_ids}
        if label == "g01-resume":
            return {child_id: {"key": child_id} for child_id in resume_ids}
        index = int(label[1:]) - 1
        return {order["id"]: {"key": order["id"]} for order in groups[index]}

    monkeypatch.setattr(run_hw3, "first_snapshot", fake_first_snapshot)
    monkeypatch.setattr(run_hw3, "fingerprints", fake_fingerprints)
    monkeypatch.setattr(run_hw3, "drawn_order_ids", lambda _batch, _label: set(drawn))

    def fake_wait_for_jobs(jobs, interval=15):
        for job_id in jobs.values():
            states[job_id] = "COMPLETED"
        return dict(jobs)

    monkeypatch.setattr(run_hw3, "wait_for_jobs", fake_wait_for_jobs)

    def fake_job_info(job_id):
        return {
            "metadata": {"id": job_id, "created_at": created.isoformat()},
            "status": {
                "state": states.get(job_id, "RUNNING"),
                "finished_at": finished.isoformat(),
            },
        }

    monkeypatch.setattr(run_hw3, "job_info", fake_job_info)
    monkeypatch.setattr(
        run_hw3,
        "finished_time",
        lambda _batch, _label, job, **_kwargs: datetime.fromisoformat(
            job["status"]["finished_at"]
        ),
    )

    async def fake_review(_batch, _label, job_id, order, _judge, *, brief=None):
        assert brief and "Must not show: lettering or logos." in brief
        assert order["wishlist"] in brief
        return {
            "id": order["id"],
            "verdict": "PASS",
            "job_id": job_id,
            "tokens_in": 100,
            "tokens_out": 20,
        }

    monkeypatch.setattr(run_hw3, "review_picture", fake_review)
    return batch


def test_default_grouping_is_eight_by_25():
    orders = run_hw3.load_orders()
    groups = run_hw3.split_kids(orders, 25)
    assert len(groups) == 8
    assert [len(group) for group in groups] == [25] * 8
    assert groups[0][0]["id"] == "k01"
    assert groups[-1][-1]["id"] == "k200"


def test_text_fields_are_filled_for_every_order():
    orders = run_hw3.load_orders()
    assert len(orders) == 200
    for order in orders:
        for field in ("wish", "greeting", "prompt"):
            assert order[field].strip()
        assert order["wishlist"] in order["prompt"]
        assert "child" in order["prompt"]
        assert "No lettering" in order["prompt"]


def test_replacement_gets_exactly_the_non_snapshot_ids():
    group = run_hw3.load_orders()[:25]
    before = {order["id"]: {"key": order["id"]} for order in group[:5]}
    replacement = run_hw3.replacement_orders(group, before)
    assert [order["id"] for order in replacement] == [order["id"] for order in group[5:]]
    assert not {order["id"] for order in replacement} & set(before)


def test_regenerated_count_is_the_intersection():
    before = {"k01": {}, "k02": {}}
    drawn = {"k02", "k03", "k04"}
    assert run_hw3.regenerated_ids(before, drawn) == ["k02"]


def test_waves_and_planned_peak():
    entries = [(f"g{index:02d}", []) for index in range(2, 9)]
    waves = run_hw3.plan_waves(entries, 2)
    assert [len(wave) for wave in waves] == [2, 2, 2, 1]
    assert run_hw3.planned_peak(waves) == 2
    assert run_hw3.planned_peak(run_hw3.plan_waves(entries, 1)) == 1


def test_limit_reason():
    assert run_hw3.limit_reason(9.99, 10, 10.0, 180) is None
    assert run_hw3.limit_reason(10.0, 10, 10.0, 180) == "budget_limit"
    assert run_hw3.limit_reason(0.0, 180, 10.0, 180) == "deadline_limit"


def test_summary_has_exactly_the_template_keys():
    summary = run_hw3.build_summary(
        records=200,
        completed=0,
        outcome="completed",
        job_ids=[],
        peak_parallel_jobs=1,
        wall_min=0.0,
        total_cost_usd=0.0,
        accepted=0,
        reviewed=0,
        before_ids=[],
        resume_ids=[],
        regenerated_count=0,
    )
    assert list(summary) == run_hw3.SUMMARY_KEYS
    assert set(summary) == set(run_hw3.SUMMARY_KEYS)


def test_end_to_end_with_fakes(tmp_path, monkeypatch):
    orders = run_hw3.load_orders()
    groups = run_hw3.split_kids(orders, 25)
    before_ids = [order["id"] for order in groups[0][:5]]
    resume_ids = [order["id"] for order in groups[0][5:]]
    drawn = set(resume_ids) | {before_ids[0]}
    batch = make_fakes(monkeypatch, groups, before_ids, resume_ids, drawn)
    config = run_hw3.Config(
        run_name="hw3-test",
        bucket="fake",
        parallel=2,
        budget_usd=10.0,
    )

    summary = asyncio.run(
        run_hw3.execute_run(
            config, batch, judge=object(), clock=fake_clock, out_dir=tmp_path
        )
    )

    assert list(summary) == run_hw3.SUMMARY_KEYS
    assert summary["records"] == 200
    assert summary["completed_records"] == 200
    assert summary["completed_before_interruption"] == before_ids
    assert summary["generated_on_resume"] == sorted(drawn)
    assert summary["regenerated_count"] == 1
    assert summary["peak_parallel_jobs"] == 2
    assert summary["job_ids"][:2] == ["job-g01", "job-g01-resume"]
    assert summary["accepted_illustrations"] == 200
    assert summary["reviewed_illustrations"] == 200
    assert summary["outcome"] == "completed"

    submitted = dict(batch.submitted)
    assert submitted["g01"] == [order["id"] for order in groups[0]]
    assert submitted["g01-resume"] == resume_ids
    assert set(submitted) == {"g01", "g01-resume"} | {
        f"g{index:02d}" for index in range(2, 9)
    }

    saved = json.loads((tmp_path / "summary.json").read_text())
    assert list(saved) == run_hw3.SUMMARY_KEYS
    answers = (tmp_path / "answers.md").read_text()
    for question in ("Q1.", "Q2.", "Q3.", "Q4."):
        assert question in answers


def test_budget_limit_stops_submission(tmp_path, monkeypatch):
    orders = run_hw3.load_orders()
    groups = run_hw3.split_kids(orders, 25)
    before_ids = [order["id"] for order in groups[0][:5]]
    resume_ids = [order["id"] for order in groups[0][5:]]
    drawn = set(resume_ids)
    batch = make_fakes(
        monkeypatch, groups, before_ids, resume_ids, drawn, job_minutes=60
    )
    config = run_hw3.Config(
        run_name="hw3-test",
        bucket="fake",
        parallel=1,
        budget_usd=0.5,
    )

    summary = asyncio.run(
        run_hw3.execute_run(
            config, batch, judge=object(), clock=fake_clock, out_dir=tmp_path
        )
    )

    assert summary["outcome"] == "budget_limit"
    submitted = [label for label, _children in batch.submitted]
    assert submitted == ["g01", "g01-resume"]
    assert summary["completed_records"] == 25
    assert summary["job_ids"] == ["job-g01", "job-g01-resume"]


def test_custom_spot_rate_changes_total_cost(tmp_path, monkeypatch):
    orders = run_hw3.load_orders()
    groups = run_hw3.split_kids(orders, 25)
    before_ids = [order["id"] for order in groups[0][:5]]
    resume_ids = [order["id"] for order in groups[0][5:]]
    drawn = set(resume_ids)

    totals = {}
    for name, rate in (("low", 0.85), ("high", 1.70)):
        batch = make_fakes(monkeypatch, groups, before_ids, resume_ids, drawn)
        config = run_hw3.Config(
            run_name="hw3-test",
            bucket="fake",
            parallel=1,
            budget_usd=10.0,
            spot_rate=rate,
        )
        summary = asyncio.run(
            run_hw3.execute_run(
                config,
                batch,
                judge=object(),
                clock=fake_clock,
                out_dir=tmp_path / name,
            )
        )
        totals[name] = summary["total_cost_usd"]

    # Nine 10-minute Jobs are 1.5 GPU-hours. The judge fee is the same in both runs.
    assert totals["high"] - totals["low"] == pytest.approx(
        1.5 * (1.70 - 0.85), abs=2e-4
    )


def test_review_cap_limits_judge_calls(tmp_path, monkeypatch):
    orders = run_hw3.load_orders()
    groups = run_hw3.split_kids(orders, 25)
    before_ids = [order["id"] for order in groups[0][:5]]
    resume_ids = [order["id"] for order in groups[0][5:]]
    drawn = set(resume_ids)
    batch = make_fakes(monkeypatch, groups, before_ids, resume_ids, drawn)
    config = run_hw3.Config(
        run_name="hw3-test",
        bucket="fake",
        parallel=1,
        budget_usd=10.0,
        review="7",
    )

    summary = asyncio.run(
        run_hw3.execute_run(
            config, batch, judge=object(), clock=fake_clock, out_dir=tmp_path
        )
    )

    assert summary["completed_records"] == 200
    assert summary["reviewed_illustrations"] == 7
    assert summary["accepted_illustrations"] == 7


def test_make_judge_merges_leading_system_messages(monkeypatch):
    fake = FakeJudge()
    monkeypatch.setattr(run_hw3, "live_judge", lambda: fake)
    judge = run_hw3.make_judge()
    completions = judge.model.client.chat.completions

    asyncio.run(
        completions.create(
            model="test",
            messages=[
                {"role": "system", "content": "first"},
                {"role": "system", "content": "second"},
                {"role": "user", "content": "hello"},
            ],
        )
    )
    assert completions.requests[0] == [
        {"role": "system", "content": "first\n\nsecond"},
        {"role": "user", "content": "hello"},
    ]

    asyncio.run(
        completions.create(
            model="test",
            messages=[
                {"role": "system", "content": "only"},
                {"role": "user", "content": "hello"},
            ],
        )
    )
    assert completions.requests[1] == [
        {"role": "system", "content": "only"},
        {"role": "user", "content": "hello"},
    ]


def test_review_retry_then_error(tmp_path, monkeypatch, capsys):
    orders = run_hw3.load_orders()
    groups = run_hw3.split_kids(orders, 25)
    before_ids = [order["id"] for order in groups[0][:5]]
    resume_ids = [order["id"] for order in groups[0][5:]]
    batch = make_fakes(monkeypatch, groups, before_ids, resume_ids, set(resume_ids))
    calls: dict[str, int] = {}

    async def flaky_review(_batch, _label, job_id, order, _judge, *, brief=None):
        child = order["id"]
        calls[child] = calls.get(child, 0) + 1
        if child == "k01" and calls[child] == 1:
            raise RuntimeError("temporary judge error")
        if child == "k02":
            raise RuntimeError("judge still failing")
        return {
            "id": child,
            "verdict": "PASS",
            "job_id": job_id,
            "tokens_in": 100,
            "tokens_out": 20,
        }

    monkeypatch.setattr(run_hw3, "review_picture", flaky_review)
    config = run_hw3.Config(
        run_name="hw3-test",
        bucket="fake",
        parallel=1,
        budget_usd=10.0,
        review="3",
    )

    summary = asyncio.run(
        run_hw3.execute_run(
            config, batch, judge=object(), clock=fake_clock, out_dir=tmp_path
        )
    )

    assert calls["k01"] == 2
    assert calls["k02"] == 2
    assert calls["k03"] == 1
    assert summary["reviewed_illustrations"] == 2
    assert summary["accepted_illustrations"] == 2
    assert "Review errors: 1" in capsys.readouterr().out


def test_wall_min_uses_first_job_created_at(tmp_path, monkeypatch):
    orders = run_hw3.load_orders()
    groups = run_hw3.split_kids(orders, 25)
    before_ids = [order["id"] for order in groups[0][:5]]
    resume_ids = [order["id"] for order in groups[0][5:]]
    batch = make_fakes(monkeypatch, groups, before_ids, resume_ids, set(resume_ids))
    config = run_hw3.Config(
        run_name="hw3-test",
        bucket="fake",
        parallel=1,
        budget_usd=10.0,
        deadline_min=1000.0,
        review="0",
    )

    summary = asyncio.run(
        run_hw3.execute_run(
            config, batch, judge=object(), clock=late_clock, out_dir=tmp_path
        )
    )

    assert summary["actual_wall_min"] == 180.0


def test_job_start_time_falls_back(monkeypatch):
    def missing(_job_id):
        raise RuntimeError("no receipt")

    monkeypatch.setattr(run_hw3, "job_info", missing)
    fallback = datetime(2026, 12, 21, 3, 0, tzinfo=UTC)
    assert run_hw3.job_start_time("missing", fallback) == fallback
