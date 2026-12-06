# Homework 1 answers

Paste each answer into the matching box on the [Module 1 form](https://courses.datatalks.club/production-ai-agents-generative-media/homework/module1).

Q6 and Q7 need the run. Fill them from `cost.py` output, not from `sample_metrics.json`.

## Before the run

In `nb-first-generation-local.ipynb`, the generation cell loops `for index in range(3)`. Change it to `range(10)` before running. The homework needs 10 assets in one run, and the cell records only as many latencies as it loops.

## Q1. The idea, and why

Every kid I know wants a picture where they are inside the story, and parents keep asking for something more personal than a shop-bought card. So I am making a personalised story card: one recurring fox character, one scene per child, with the scene built from that child's wish in a small CSV. I picked it because the course's own `kids.csv` already has the names, ages and wishes, so Homework 3 can scale the same idea to 200 records without starting over.

## Q2. Model

`Efficient-Large-Model/Sana_1600M_1024px_diffusers`

Same weights revision in every run: `ac0da2ff55fbe434795be0dce883042e4d49e2fc`.

## Q3. Modality

Image

## Q4. How I ran it

Endpoint

## Q5. GPU

L40S

## Q6. Median generation time per asset

FROM RUN: median s

## Q7. Projected cost per asset at N = 1000

FROM RUN: cost.py N=1000 line

## After the run

1. Copy the run's `metrics.json` path from the notebook's last cell.
2. From `repo/01-consistent-media-generation-on-serverless-gpus/code`, run:

```bash
uv run python ../../my-homework/hw1/cost.py <path to metrics.json> --rate <what you paid per hour>
```

3. Q6 is the `Median generation` line, in seconds. Q7 is the `N = 1000` line as USD.
4. Stop the Endpoint before you open the form.
