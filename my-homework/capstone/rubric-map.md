# Rubric map: 11 Standard criteria

Source: `repo/cohorts/2026/review_criteria/mediagen-capstone.yaml`.

The table maps each criterion to where the festival proposal and the product-ad proposal earn 2 points. "Planned" means the proposal designs the evidence. "Not yet" means the proposal does not reach 2.

| Criterion | What earns 2 | Festival proposal | Product-ad proposal |
|---|---|---|---|
| Problem description (`problem`) | Explains who needs the media, what each run produces, and what the media helps them do. | Section 1. Volunteer team, 100 thank-you cards and greetings, 10 animated cards, post-festival follow-up. | Section 1. Small D2C brand, 100 SKUs, keyframe plus voice-over plus 10 loops, a week of posts without a studio. |
| System (`system`) | Records in, media out, 100 image and audio records or 10 video records on Nebius Serverless AI. | Planned. 100 image plus 100 speech plus 10 video on Serverless AI, saved in Object Storage. | Planned. Same batch sizes on Serverless AI, saved in Object Storage. |
| Agent (`agent`) | An agent with at least two tools orchestrates long GPU jobs with job IDs and persisted state. | Planned. Planner, image, judge, speech and video tools. Each GPU tool writes a ticket and polls the Job ID. | Planned. Same five tools. Video is gated on image PASS. Tickets and resume. |
| Image generation (`image`) | A GPU image model generates images for the run and saves them in Object Storage. | Planned. Sana on L40S, one PNG per record. | Planned. Sana on L40S, one keyframe per SKU. |
| Audio generation (`audio`) | A GPU audio model generates audio for the run and saves it in Object Storage. | Planned. Kokoro on L40S, one MP3 per record. Japanese line only after a voice check. | Planned. Kokoro on L40S, one voice-over MP3 per SKU. |
| Video generation (`video`) | A GPU video model generates videos for the run and saves them in Object Storage. | Planned. Wan2.2-TI2V-5B on L40S, 10 MP4s. | Planned. Wan2.2-I2V-A14B on H100, 10 MP4s. |
| Cost (`cost`) | A cost report explains the cost per asset or per request. | Section 5. `c` and `F` per step, per-asset subtotals, about $2.09. | Section 5. `c` and `F` per step, per-asset subtotals, about $3.64. |
| Reliability (`reliability`) | A killed run resumes without redoing finished work. | Planned. Tickets plus `spec_hash` skip. The Homework 3 interruption test is the smaller proof. | Planned. Same tickets, `spec_hash` skip and `--resume`. |
| Observability (`observability`) | Each request has a trace that answers why this cost and why this long, plus metrics, logs and a dashboard. | Planned. `events.jsonl` per record, `metrics.json`, `summary.json`, logs and a Module 4 dashboard. | Planned. Same run folder contract and dashboard. |
| Reproducibility (`reproducibility`) | Public MIT repository with pinned versions, inputs, run instructions, and API plus object storage setup. | Planned. Public MIT repo, pinned revisions from `models.yaml`, synthetic CSV, runbook, API and bucket config. | Planned. Same, starting from the product_ad application. |
| Sharing your project (`presentation`) | A detailed blog post plus a social media link. | **Not yet.** The proposal has no blog post or social post. | **Not yet.** The proposal has no blog post or social post. |

**Gap:** sharing is the only criterion neither plan reaches 2 on yet. Both need one detailed blog post after the first successful run, plus a link on LinkedIn or another social account.
