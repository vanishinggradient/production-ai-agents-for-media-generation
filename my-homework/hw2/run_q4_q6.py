"""Homework 2, Q4 to Q6: runs the 2.4 notebook's code with the homework's edits.

Run from this folder: uv run python run_q4_q6.py
"""

import asyncio
import json
from pathlib import Path

NB = json.loads(Path("04-judge-loop.ipynb").read_text())
cells = {i: "".join(c["source"]) for i, c in enumerate(NB["cells"]) if c["cell_type"] == "code"}
ns: dict = {}


def run(i, src=None):
    exec(src or cells[i], ns)


FULL = "Must not show: people or faces, readable text or letters, logos or brand names"
SHORT = "Must not show: people or faces"
assert FULL in cells[6]


def set_brief(line):
    run(6, cells[6].replace(FULL, line))
    run(10)  # IMAGE_JUDGE picks up the brief
    ns["image_judge"] = ns["image_judge_for"](ns["token_factory_model"](ns["MODEL_NAME"]))


async def main():
    for i in (3, 4, 8, 12, 14):
        run(i)
    run(6)
    run(10)
    cases, judge, out = ns["CASES"], ns["judge"], {}
    print("Judge model:", ns["MODEL_NAME"])

    # Q4: shorter brief, one call per image
    set_brief(SHORT)
    q4 = {}
    for name in cases:
        r = await judge(ns["image_judge"], ns["FIXTURES"] / name)
        q4[name] = r.output.verdict
    out["Q4"] = {"verdicts": q4, "passes": sum(v == "PASS" for v in q4.values())}
    print("Q4", out["Q4"])

    # Q5: full brief, 5 calls per image
    set_brief(FULL)
    matches, q5 = 0, []
    for name, expected in cases.items():
        for _ in range(5):
            r = await judge(ns["image_judge"], ns["FIXTURES"] / name)
            q5.append((name, r.output.verdict))
            matches += r.output.verdict == expected
    out["Q5"] = {"matches": matches, "verdicts": q5}
    print("Q5", matches, q5)

    # Q6: the review-and-retry loop with one keyframe batch (full brief judge)
    for i in (27, 29, 31, 33, 37, 39):
        run(i)
    card = ns["Card"](max_batches=1)
    result = await ns["media_agent"].run(
        ns["brief"], deps=card, event_stream_handler=ns["NamedCallback"](ns["media_agent"])
    )
    out["Q6"] = {
        "reviews": len(card.reviews),
        "review_verdicts": {k: v.verdict for k, v in card.reviews.items()},
        "clips": card.clips,
        "agent_output": result.output,
    }
    print("Q6", out["Q6"])
    Path("q4_q6_results.json").write_text(json.dumps(out, indent=2, default=str))


asyncio.run(main())
