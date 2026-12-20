---
code:
  - label: Tracing a run with MLflow (notebook)
    path: code/nb-tracing-mlflow.ipynb
  - label: Load a run folder as traces
    path: code/trace_run.py
  - label: Read a Module 3 run folder
    path: code/module3.py
  - label: Judge pictures live, traced
    path: code/judge_live.py
  - label: Three numbers from the traces
    path: code/trace_metrics.py
  - label: Your own MLflow in a CPU Devlab
    path: code/devlab/mlflow_devlab.sh
prev_url: 02-fine-tune-style.md
next_url: 04-production-readiness.md
---
# 4.3 Tracing Runs with MLflow

In this lesson we start our own MLflow, in a Devlab or locally, trace a media-generation run, and inspect the generated assets, judge verdicts, timing, cost and failures for each record. Then we compute success rate, p95 time per asset and cost per accepted asset from the traces. You're done when all three numbers come from your traces of your Module 3 run.

> ⚠️ **Remove running resources after the lesson.** An MLflow Devlab bills while it runs, even when idle, and a stopped Devlab still bills its disk. The last section lists what to check.

A Module 3 run leaves its evidence in two places: pictures and worker timings in your bucket, judge reviews and `summary.json` on your laptop. Three questions are hard to answer from them: what happened to one picture, where the time went, and where the money went. A trace viewer answers all three on one screen.

```mermaid
flowchart LR
  subgraph You["Your laptop"]
    RF["Module 3 run folder<br/>cards, metrics_batch.json, reviews/, summary.json"]
    TR["trace_run.py"]
    TM["trace_metrics.py"]
  end
  subgraph ML["Your MLflow (CPU Devlab or local)"]
    UI["MLflow UI"]
    DB["SQLite + artifacts<br/>on /workspace"]
  end
  RF --> TR -->|"HTTPS + token"| ML
  ML --> TM --> OUT["trace_metrics.json"]
  OUT --> SLO["4.4: slo.py --check"]
```

## Start MLflow (Devlab or local)

Everyone gets their own MLflow. It stores traces in a SQLite file and the images next to it. Pick one way to run it:

| | MLflow Devlab (main path) | MLflow on your laptop |
|---|---|---|
| Start | `bash 04-evaluation-observability-production/code/devlab/mlflow_devlab.sh up` | `uv run --extra tracing mlflow server --port 5000` |
| Reached from | Anywhere, over HTTPS with your token | This laptop only |
| Cost | About $0.06 per hour running, about $0.05 per day stopped `[calculator list price, 2026-11-19, eu-north1, cpu-e2 2vcpu-8gb + 20 GiB]` | None |
| First start | About 8 minutes `[measured 2026-11-19, eu-north1]` | Seconds |

The MLflow Devlab is used for nothing else. You run the lesson notebook on your laptop, as in Module 3 (or in a CPU JupyterLab Devlab), and it reaches MLflow over HTTPS. Setup, step by step: [code/README.md](code/README.md#setup).

```bash
export NEBIUS_PROFILE=<your profile> NEBIUS_PROJECT_ID=<your project-id>
bash 04-evaluation-observability-production/code/devlab/mlflow_devlab.sh check
bash 04-evaluation-observability-production/code/devlab/mlflow_devlab.sh secret   # makes your token; you run this yourself
bash 04-evaluation-observability-production/code/devlab/mlflow_devlab.sh up       # shows the command and the cost, asks, creates
```

Your browser cannot send the token, so open the UI through a small proxy on your laptop: `mlflow_devlab.sh ui`, then http://127.0.0.1:5056.

## Trace a media-generation run

We load a finished Module 3 run into MLflow. Each picture becomes one trace with three steps: the worker's text step, the image, and the judge's review. The image is attached to its step, and the judge's verdict becomes feedback you can filter on. One extra trace holds the fixed cost: start-up, model load, waiting and the interrupted Job.

```bash
set -a; . ~/.config/media-course/mlflow.env; set +a   # your MLflow address and token
uv run --extra tracing python 04-evaluation-observability-production/code/trace_run.py --run <your Module 3 run folder>
```

The numbers on this page come from the course's **reference run**, a real Module 3 run made the Homework 3 way: 25 orders on a Spot H100, stopped after 5 pictures and resumed with the other 20 (lesson 3.2), and every picture reviewed by the lesson 2.4 judge `[measured 2026-12-07, eu-north1, gpu-h100-sxm Spot, Sana 1600M, judge google/gemma-3-27b-it]`. It is not in this repository: you use your own run. No run yet? `04-evaluation-observability-production/data/m3-fake` is a small fixture in the same layout, with made-up numbers ([data/README.md](data/README.md)). Loading twice is safe: the second load adds nothing (`--replace` reloads).

**Your own run.** Module 3 keeps the reviews and `summary.json` in your local run folder (`03-batch-media-generation-at-scale/code/runs/<project>/<bucket>/<run_id>/`) and the pictures in your bucket. Copy the bucket part in once, put your Homework 3 `summary.json` in the folder's top level (next to `reviews/`), then use that folder as `--run`:

```bash
aws s3 sync s3://$BUCKET/runs/03-batch-media-generation-at-scale/<run_id>/ <your local run folder> \
  --exclude summary.json --exclude before-resume.json \
  --endpoint-url https://storage.eu-north1.nebius.cloud
```

**Live traces.** `trace_run.py` rebuilds traces from files after the run. To watch a live one, judge a few pictures now with MLflow recording every call:

```bash
uv run --extra tracing python 04-evaluation-observability-production/code/judge_live.py --run <your Module 3 run folder>
```

It uses Module 3's judge (the same model, instructions, Review schema and brief) on up to 3 pictures that have no review yet, and saves each review where Module 3 saves it; reload the run with `trace_run.py --replace` afterwards (the script prints the command). If every picture already has a review, it judges the first 3 again for the trace only and saves nothing. Open the experiment `<run_id>-live-judge`: each trace shows the judge span, the agent run and the model request, with the brief (the picture appears as `[binary: image/png]`), the answer, the tokens and the time. One review took about 2 s and 334 + 109 tokens `[measured 2026-12-14, Token Factory, google/gemma-3-27b-it]`. It needs `NEBIUS_API_KEY`, as in Module 3.

If your run has pictures without a review (for example, because the judge failed during Homework 3), `judge_live.py --all` reviews every one of them; 200 pictures cost about $0.013 at the judge's token price (334 + 109 tokens each `[measured 2026-12-14, Token Factory, google/gemma-3-27b-it]`). Then reload with `trace_run.py --replace`. In the notebook this step is off until you set `JUDGE_LIVE = True`.

```mermaid
flowchart TD
  T["Trace: picture k06<br/>tags: source_run_id, record_id, status, cost_usd"]
  T --> X["text (GPU worker)"]
  T --> I["image (GPU worker)<br/>attached PNG"]
  T --> J["judge: RETRY<br/>feedback with reasons"]
```

## Inspect assets, verdicts, timing, cost and failures

Open your most expensive picture in the MLflow UI (the experiment named after your run → Traces, with the time range set to **All time**: the default, Last 7 days, hides an older run), or in section 4 of the notebook. In the reference run that is `k06`. Read it top to bottom: text, image, then the judge's RETRY and its reason. Then open a few more: the judge says RETRY to all 25, and every review names the same problem, a painted signature in the bottom-right corner, although the prompt says "no signatures".

| Question | Where to look |
|---|---|
| What happened to this picture? | The trace's steps in order, its `status` tag, the judge feedback and its suggested fix |
| Where did the time go? | The step durations (from the reference run's `metrics_batch.json`): an image takes about 0.8 s, and `k06`, the first after the model load, 6.5 s |
| Where did the money go? | `cost_usd` on each step, and the fixed-cost trace: here 97% of the cost |
| What failed? | Pictures whose `status` is `rejected` (here all 25: none passed the judge) or `unreviewed`, and steps with status ERROR |

The model load (168 s), Job start-up and the interrupted Job are not in any picture: they are paid once per Job. This is the fixed cost from lesson 1.5, seen in a real run: on 25 pictures it dwarfs the 0.8 s each picture takes.

## Success rate, p95 time per asset and cost per accepted asset

```bash
uv run --extra tracing python 04-evaluation-observability-production/code/trace_metrics.py --run <your Module 3 run folder>
```

It writes `runs/04-evaluation-observability-production/<run_id>/trace_metrics.json` and prints each number next to the one computed from the run's own files.

| Number | Definition | Reference run |
|---|---|---|
| Success rate | Pictures the judge accepted ÷ pictures drawn (an unreviewed picture is not accepted) | 0.0 (0 of 25) |
| p95 time per asset | 95th percentile of each picture's time on the worker (text + image) | 1.22 s |
| Cost per accepted asset | (all step costs + fixed cost) ÷ accepted pictures | none: nothing was accepted ($0.244 in total) |

Two more numbers come with them: the **fixed-cost share** (97% here) and the **rejected-GPU share**, GPU time spent on pictures the judge sent back (96% here: every picture was sent back; the other 4% is the text step). Costs use the rates your run's `summary.json` recorded, and [code/prices.yaml](code/prices.yaml) for the rest: put the rates you used in Module 3 there. The reference run used $0.85 per Spot H100-hour and $0.10/$0.30 per million judge tokens in/out.

p95 is the time 95 out of 100 assets beat. The interrupted Job stopped before writing its timings, so 20 of the 25 pictures have a time. With 20 values, p95 falls between the two slowest: 19 pictures take 0.79–0.94 s, `k06` takes 6.54 s, and p95 is 1.22 s. One warm-up picture barely moves it. Repeat this on your full run for the capstone.

## Practice: trace your run

1. Start your MLflow (Devlab or laptop) and open [code/nb-tracing-mlflow.ipynb](code/nb-tracing-mlflow.ipynb).
2. Set `RUN` in the first cell to your own Module 3 run folder (with its bucket files copied in; without one it uses the fixture) and run it.
3. Open your slowest and your most expensive picture in the UI and say why each cost what it did.
4. Keep `trace_metrics.json`: lesson 4.4 checks it against your SLO.

For your capstone agent, trace it live the way [code/judge_live.py](code/judge_live.py) does: `mlflow.pydantic_ai.autolog()` once, then every model and tool call becomes a span.

**Before you leave:** run `mlflow_devlab.sh status`. Stop the MLflow Devlab if you will use it again soon (`stop`), or delete it (`down`) when you are done with the module. Delete the JupyterLab Devlab when you no longer need it.

<!-- nav:start -->
[← Previous: 4.2 Fine-Tuning for Consistent Style (Optional)](02-fine-tune-style.md) · [Next: 4.4 Production Readiness and Go/No-Go →](04-production-readiness.md)
<!-- nav:end -->
