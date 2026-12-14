"""Homework 2, Q2 and Q3: the 2.3 Job agent with Leo's idea, asked for 6 prompts.

Run from this folder: uv run python run_q2_q3.py
"""

import asyncio
import json
import time
from pathlib import Path

NB = json.loads(Path("03-gpu-tools.ipynb").read_text())
cells = {i: "".join(c["source"]) for i, c in enumerate(NB["cells"]) if c["cell_type"] == "code"}
ns: dict = {"RUNS": []}

LEO = '''IDEA = (
    "Leo's birthday card. Leo, 9, wished for a red bicycle. Show the bicycle with a big bow "
    "on its handlebars, on a green lawn on a sunny morning, with balloons tied to a fence "
    "behind it, in a whimsical children's-book style. "
    "No people, no faces, no text, no logos."
)
KEYFRAME_SIZE = (832, 480)
'''

# Q3 needs the tool's `seconds` and `paths`: record them as the tool computes them
TOOL_OLD = "    return paths"
TOOL_NEW = "    RUNS.append({'seconds': seconds, 'paths': paths})\n    print('seconds', seconds)\n    return paths"
assert cells[24].count(TOOL_OLD) == 1

OLD_FIRST = "Write 4 different prompts for the idea and generate them with one call to\ngenerate_keyframe_options."
NEW_FIRST = "Write 6 different prompts for the idea and generate them with one call to\ngenerate_keyframe_options."
assert OLD_FIRST in cells[26], "job_instructions first line changed upstream"


async def main():
    for i in (3, 4):
        exec(cells[i], ns)
    exec(LEO, ns)
    exec(cells[8], ns)  # imports ns (nebius_serverless) for the Job tool
    exec(cells[12], ns)  # ModelRetry
    exec(cells[22], ns)
    exec(cells[24].replace(TOOL_OLD, TOOL_NEW), ns)
    exec(cells[26].replace(OLD_FIRST, NEW_FIRST), ns)
    exec(cells[28], ns)
    agent, start = ns["job_agent"], time.monotonic()
    try:
        result = await agent.run(ns["IDEA"], event_stream_handler=ns["NamedCallback"](agent))
    finally:
        for job in ns["jobs"]:
            ns["cancel_job"](job)
    out = {
        "images": len(ns["options"]),
        "runs": ns["RUNS"],
        "wall_s": time.monotonic() - start,
        "output": str(result.output),
    }
    if ns["RUNS"]:
        r = ns["RUNS"][-1]
        out["cost_per_image"] = r["seconds"] / 3600 * 2.07 / len(r["paths"])
    print("Q2/Q3", out)
    Path("q2_q3_results.json").write_text(json.dumps(out, indent=2, default=str))


asyncio.run(main())
