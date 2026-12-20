# Capstone brief: <your factory's name>

One page. Reviewers score evaluation, reliability, and observability and SLO from it, so every
claim should point to a file in your run folder or in `runs/04-evaluation-observability-production/<run_id>/`.

## What the factory does

Two or three sentences: who the output is for, what goes in (one record), what comes out
(for Module 3: a card and one illustration), and which models make it.

## SLO and last result

| Target | Threshold | Last result | Pass? |
|---|---|---|---|
| Success rate | | | |
| p95 time per asset | | | |
| Cost per accepted asset | | | |

Run: `<run_id>`, `<N>` records, `<date>`, `<hardware>`. Source: `trace_metrics.json` or
`summary.json`. If the run is a fixture, say so.

## Readiness checklist status

| Row | Status | Evidence | Owner and date (if red) |
|---|---|---|---|
| Interruption recovery | | | |
| Safety | | | |
| Permissions | | | |
| Model licences | | | |
| AI-content marking | | | |

Judge agreement with human labels (lesson 4.1, if you did it): ____ %.

## Decision

Go / go with conditions / no-go, and why, in two or three sentences.

## Known risks

Your main ones, each with what you would do about it. For example: the most expensive step and how to
cut it; a model whose licence limits use; a failure class the judge misses.
