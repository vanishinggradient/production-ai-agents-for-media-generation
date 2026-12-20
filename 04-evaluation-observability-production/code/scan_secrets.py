"""Scan a run folder for things that look like keys or tokens (lesson 4.4).

    uv run python 04-evaluation-observability-production/code/scan_secrets.py --run <run folder>

Writes runs/04-evaluation-observability-production/<run_id>/secrets_scan.json and exits 1 on any hit. A hit is
reported by file, line, rule and a short fingerprint (the start of its sha256). The matched value
itself is never printed or written, so the report is safe to share.
A clean scan means none of these patterns matched; it does not prove the folder holds no secret.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import UTC, datetime
from pathlib import Path

from runfolder import load, out_dir

MAX_BYTES = 50 * 1024 * 1024
RULES = [
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("aws_access_key_id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("openai_style_key", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("huggingface_token", re.compile(r"\bhf_[A-Za-z0-9]{30,}")),
    ("github_token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}")),
    ("slack_token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("bearer_token", re.compile(r"(?i)\bbearer\s+([A-Za-z0-9._~+/=-]{20,})")),
    (
        "assigned_secret",
        re.compile(
            r"(?i)[\w-]*(?:api[_-]?key|secret|token|passw(?:or)?d)[\w-]*[\"']?\s*[:=]\s*[\"']?"
            r"([A-Za-z0-9/_+=.~-]{16,})"
        ),
    ),
]
ENV_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")  # `token_env: IMAGE_ENDPOINT_TOKEN` names a variable


def fingerprint(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:12]


def scan_text(text: str) -> list[tuple[int, str, str]]:
    """(line number, rule, matched value) for every hit. The value stays in memory only."""
    hits = []
    for number, line in enumerate(text.splitlines(), 1):
        for rule, pattern in RULES:
            for match in pattern.finditer(line):
                value = match.group(match.lastindex or 0)  # the captured value, else the match
                if rule == "assigned_secret" and ENV_NAME.match(value):
                    continue
                hits.append((number, rule, value))
    return hits


def scan(root: Path) -> tuple[int, list[dict[str, object]]]:
    files, findings = 0, []
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        if path.stat().st_size > MAX_BYTES:
            continue
        data = path.read_bytes()
        if b"\0" in data[:4096]:  # binary: images, audio, video
            continue
        files += 1
        for line, rule, value in scan_text(data.decode("utf-8", errors="replace")):
            findings.append(
                {
                    "file": path.relative_to(root).as_posix(),
                    "line": line,
                    "rule": rule,
                    "fingerprint": fingerprint(value),
                }
            )
    return files, findings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", required=True, help="run folder to scan")
    args = parser.parse_args(argv)

    root = Path(args.run)
    run_id = load(root).run_id
    files, findings = scan(root)
    out = out_dir(run_id) / "secrets_scan.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "run_id": run_id,
        "scanned_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "files_scanned": files,
        "clean": not findings,
        "findings": findings,
    }
    out.write_text(json.dumps(report, indent=2) + "\n")

    if findings:
        print(f"{len(findings)} possible secrets in {run_id} (values not shown):")
        for f in findings:
            print(f"  {f['file']}:{f['line']}  {f['rule']}  fingerprint {f['fingerprint']}")
    else:
        print(f"Clean: no key-like strings in {files} text files of {run_id}.")
    print(f"Wrote {out}")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
