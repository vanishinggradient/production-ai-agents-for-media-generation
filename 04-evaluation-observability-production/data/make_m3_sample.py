"""Write the Module 3 fixture `m3-fake/` (course authors only). Usage: python make_m3_sample.py

A small run in Module 3's layout, the Homework 3 way: 8 orders, the first Job cancelled after 3
pictures (so it has no metrics_batch.json), a replacement Job for the other 5, and one judge review
per picture. Every time, cost and verdict is made up, and the pictures are flat colour squares.
"""

import hashlib
import json
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent / "m3-fake"
ORDERS = ["k01", "k02", "k03", "k04", "k05", "k06", "k07", "k08"]
FIRST, RESUME = ORDERS[:3], ORDERS[3:]
RETRY = {
    "k03": "A signature is visible in the bottom-right corner.",
    "k06": "The gift is not shown.",
}
GIFTS = [
    "a telescope",
    "a red bicycle",
    "a plush reindeer",
    "a paint set",
    "a toy train",
    "a kite",
    "a microscope",
    "a sled",
]
IMAGE_S = {
    "k04": 6.5,
    "k05": 0.8,
    "k06": 0.9,
    "k07": 0.8,
    "k08": 0.85,
}  # k04: first after model load


def png(rgb: tuple[int, int, int], size: int = 16) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
        )

    raw = b"".join(b"\x00" + bytes(rgb) * size for _ in range(size))
    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(raw))
        + chunk(b"IEND", b"")
    )


def write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n")


def main() -> None:
    before = {}
    for i, order in enumerate(ORDERS):
        group = "first" if order in FIRST else "resume"
        card = OUT / group / "cards" / order
        card.mkdir(parents=True, exist_ok=True)
        picture = png((40 + 20 * i, 120, 200 - 15 * i))
        sha = hashlib.sha256(picture).hexdigest()
        key = f"runs/03-batch-media-generation-at-scale/m3-fake/{group}/cards/{order}/illustration.png"
        (card / "illustration.png").write_bytes(picture)
        write(
            card / "card.json",
            {  # the Module 1 worker's card.json: the order it drew, as Module 3 reads it
                "kid": {
                    "id": order,
                    "name": f"Child {order}",
                    "age": 4 + i % 5,
                    "wishlist": GIFTS[i],
                    "prompt": f"Fixture scene: {GIFTS[i]} under a starry sky. No signatures.",
                },
            },
        )
        verdict = "RETRY" if order in RETRY else "PASS"
        write(
            # Module 3's PictureReview (batch_costs.py), named by a hash as Module 3 names it.
            OUT / "reviews" / group / order / f"{hashlib.sha256(sha.encode()).hexdigest()}.json",
            {
                "id": order,
                "name": f"Child {order}",
                "job_id": f"aijob-fake-{group}",
                "key": key,
                "verdict": verdict,
                "tokens_in": 560,
                "tokens_out": 60,
                "image_sha256": sha,
                "reasons": [RETRY[order]] if order in RETRY else [],
                "fix": "Change the image step." if order in RETRY else None,
            },
        )
        if group == "first":
            before[order] = {
                "key": key,
                "last_modified": f"2026-12-01T10:00:0{i + 1}+00:00",
                "sha256": sha,
            }
    write(OUT / "before-resume.json", before)
    write(
        OUT / "resume" / "metrics_batch.json",
        {
            "n": len(RESUME),
            "started_at": "2026-12-01T10:06:00+00:00",
            "finished_at": "2026-12-01T10:09:10+00:00",
            "steps": {
                "text": {"load_s": None, "latency_s": dict.fromkeys(RESUME, 0.03)},
                "illustration": {"load_s": 170.0, "latency_s": IMAGE_S},
            },
        },
    )
    write(
        OUT / "summary.json",
        {
            "fake": True,
            "run_id": "m3-fake",
            "records": len(ORDERS),
            "completed_records": len(ORDERS),
            "outcome": "completed",
            "job_ids": ["aijob-fake-first", "aijob-fake-resume"],
            "peak_parallel_jobs": 1,
            "actual_wall_min": 12.0,
            "total_cost_usd": 0.12,
            "accepted_illustrations": len(ORDERS) - len(RETRY),
            "reviewed_illustrations": len(ORDERS),
            "completed_before_interruption": FIRST,
            "generated_on_resume": RESUME,
            "regenerated_count": 0,
        },
    )
    print("wrote", OUT)


if __name__ == "__main__":
    main()
