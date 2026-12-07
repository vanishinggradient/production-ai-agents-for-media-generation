# Homework 1 answers

Paste each answer into the matching box on the [Module 1 form](https://courses.datatalks.club/production-ai-agents-generative-media/homework/module1).

Run: 10 images on a preemptible L40S Endpoint, eu-north1, 7 Dec 2026. Timings in `run/metrics.json`, images in `run/`. Rate $0.81/h, the console's estimate for this Endpoint (GPU plus disk).

```
Median generation     3.343 s per asset
Fixed cost per run    $0.0765  (startup 162 s + model ready 178 s)
Cost per asset        $0.000752
N = 1000              $0.000829 per asset
```

## Q1. The idea, and why

A holiday card illustration for one kid, drawn from their wish: this run is Emma, 7, who wished for a telescope, so it's a brass telescope on snow with presents under a starry sky. I picked it because the course's kids.csv already has a name, age and wish per child, so the same idea scales to 200 cards in Homework 3.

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

3.34

## Q7. Projected cost per asset at N = 1000

0.00083

## After the run

1. Copy the run's `metrics.json` path from the notebook's last cell.
2. From `repo/01-consistent-media-generation-on-serverless-gpus/code`, run:

```bash
uv run python ../../my-homework/hw1/cost.py <path to metrics.json> --rate <what you paid per hour>
```

3. Q6 is the `Median generation` line, in seconds. Q7 is the `N = 1000` line as USD.
4. Stop the Endpoint before you open the form.
