# Capstone brief: Christmas card illustrations at scale (worked example)

Worked example for the reference run, a real Module 3 run.

## What the factory does

For each child's order (name, age, wish), a GPU worker writes a greeting and an image prompt, draws
one storybook illustration with Sana on a Spot H100, and saves both to object storage. A vision-LLM
judge (Gemma 3 27B on Token Factory) checks every picture against the brief before it counts.

## SLO and last result

| Target | Threshold | Last result | Pass? |
|---|---|---|---|
| Success rate | ≥ 0.90 | 0.0 (0 of 25) | **no** |
| p95 time per asset | ≤ 60 s | 1.22 s | yes |
| Cost per accepted asset | ≤ $0.012 | none accepted ($0.244 in total) | **no** |

Run: `m4-reference-01-2a0dbe036108`, 25 orders, 2026-12-07, two Spot Jobs on one H100 (the first
cancelled after 5 pictures). Source: `trace_metrics.json` (MLflow traces); the run's own files give
the same verdict.

## Readiness checklist status

| Row | Status | Evidence | Owner and date (if red) |
|---|---|---|---|
| Interruption recovery | green | stopped after 5, resumed with 20, 0 redrawn | |
| Safety | green | judge reviews every picture before acceptance | |
| Permissions | green | 1-hour Job timeout; keys outside the run folder; secrets scan clean | |
| Model licences | green | `licences.md`, research and education use | |
| AI-content marking | **red** | pictures are not marked yet | course team, 2026-12-18 |

Judge agreement with human labels (lesson 4.1): not measured.

## Decision

**No-go.** The judge accepted none of the 25 pictures: each has a painted signature in the corner,
although the prompt says "no signatures". 97% of the cost was start-up and model load. Outputs are
not marked as AI-generated yet.

## Known risks

1. **The image model paints signatures** despite the prompt. Change the image step and re-run
   before trusting the success rate.
2. **Fixed cost dominates small Jobs.** Model load took 168 s against about 0.8 s per picture; put
   more pictures in each Job and re-check the cost target.
3. **The image model is research-only** per its card. Fine for this course; a commercial version
   needs a different image model.
4. **p95 rests on 20 timed pictures.** Re-measure on the full 200-order run.
