# Runs for lessons 4.3 and 4.4

## `m3-fake/`: a Module 3 fixture (the notebooks' default)

A small run in Module 3's layout, made by `make_m3_sample.py`: 8 orders, the first Job cancelled
after 3 pictures, a replacement Job for the other 5, and one judge review per picture (6 PASS,
2 RETRY). **Every time, cost and verdict is made up** and the pictures are flat colour squares:
`summary.json` says `"fake": true`. Use it to try the lessons before you have a run of your own.

| What | Where | In a real run, written by |
|---|---|---|
| Resume proof and totals (Homework 3 template) | `summary.json` | your homework notebook |
| Fingerprints of the pictures saved before the stop | `before-resume.json` | lesson 3.2 |
| One judge review per picture: verdict, reasons, fix, tokens | `reviews/<group>/<id>/<hash>.json` | `review_picture` in `batch_costs.py` |
| Pictures and cards | `first/cards/<id>/`, `resume/cards/<id>/` | the worker, in your bucket |
| Worker timings: start, model load, per-order latency | `resume/metrics_batch.json` | the worker, in your bucket |

The cancelled Job has no `metrics_batch.json`, as in a real run, so its 3 pictures are untimed and
left out of p95. The numbers on the lesson pages come from the course's reference run, a real
Module 3 run that is not in this repository.

Never modify this folder. Lesson outputs go to `runs/04-evaluation-observability-production/<run_id>/`.
