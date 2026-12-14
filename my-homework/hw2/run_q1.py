"""Homework 2, Q1: the 2.3 Endpoint agent with Leo's idea, counting tool calls.

Run from this folder: uv run python run_q1.py
"""

import asyncio
import json
from pathlib import Path

from pydantic_ai.messages import ToolCallPart

NB = json.loads(Path("03-gpu-tools.ipynb").read_text())
cells = {i: "".join(c["source"]) for i, c in enumerate(NB["cells"]) if c["cell_type"] == "code"}
ns: dict = {}

LEO = '''IDEA = (
    "Leo's birthday card. Leo, 9, wished for a red bicycle. Show the bicycle with a big bow "
    "on its handlebars, on a green lawn on a sunny morning, with balloons tied to a fence "
    "behind it, in a whimsical children's-book style. "
    "No people, no faces, no text, no logos."
)
KEYFRAME_SIZE = (832, 480)
'''


async def main():
    for i in (3, 4):
        exec(cells[i], ns)
    exec(LEO, ns)
    for i in (8, 10, 12, 14):
        exec(cells[i], ns)
    agent = ns["media_agent"]
    try:
        result = await agent.run(ns["IDEA"], event_stream_handler=ns["NamedCallback"](agent))
    finally:
        ns["stop_endpoints"]()
    calls = [
        p.tool_name
        for m in result.all_messages()
        for p in getattr(m, "parts", [])
        if isinstance(p, ToolCallPart)
    ]
    out = {"tool_calls": len(calls), "sequence": calls, "output": str(result.output)}
    print("Q1", out)
    Path("q1_results.json").write_text(json.dumps(out, indent=2))


asyncio.run(main())
