---
code:
  - label: SLO check, readiness review and go/no-go (notebook)
    path: code/nb-production-readiness.ipynb
  - label: SLO check
    path: code/slo.py
  - label: SLO targets
    path: code/slo.yaml
  - label: Secrets scan
    path: code/scan_secrets.py
  - label: Readiness checklist (template)
    path: code/readiness.md
  - label: Model licences
    path: code/licences.md
  - label: Capstone brief (template)
    path: code/capstone_brief.md
prev_url: 03-tracing-mlflow.md
next_url: ../projects/README.md
---
# 4.4 Production Readiness and Go/No-Go

In this lesson we define a per-run SLO with targets for success rate, p95 time per asset and cost per accepted asset, and run a pass/fail check against those targets. Then we review interruption recovery, safety, permissions, model licences and AI-content marking, complete the readiness checklist and make a go/no-go call. You're done when your readiness checklist is complete, your go/no-go decision is written down, and your capstone brief is drafted.

No GPU, no Devlab and no MLflow are needed for this lesson. Everything runs from your Module 3 run folder and, if you did lesson 4.3, its `trace_metrics.json`. Work through [code/nb-production-readiness.ipynb](code/nb-production-readiness.ipynb), or run the commands below. The numbers below come from the course's reference run (a real Module 3 run, see lesson 4.3); its filled outputs are in [examples/m3-reference-run/](examples/m3-reference-run/).

## Per-run SLO

An SLO here is three targets a single run must meet: success rate, p95 time per asset and cost per accepted asset. "Success" counts only assets the judge accepted, so the SLO covers quality too. Each target needs a reason; a target with no reason is a guess.

```yaml
# the example targets in code/slo.yaml, shortened
success_rate:                 { min: 0.90,  why: "below 9 in 10, a 1,000-record run leaves 100+ records to fix by hand" }
p95_time_per_asset_s:         { max: 60,    why: "10 workers finish 1,000 records in under 2 hours" }
cost_per_accepted_asset_usd:  { max: 0.012, why: "the budget allows $12 per 1,000 accepted cards" }
```

## Pass/fail check against the targets

```bash
uv run python 04-evaluation-observability-production/code/slo.py --check --run <your Module 3 run folder>
```

It reads `trace_metrics.json` from lesson 4.3 when it exists, and works the numbers out from the run's files otherwise. It prints a three-row table, writes it into `runs/04-evaluation-observability-production/<run_id>/slo.md`, and exits with 1 when a target is missed, so a script can stop on it. A missing number counts as a fail. Run the secrets scan (under Permissions below) first: `slo.md` includes its result.

| Target | Threshold | Reference run `[measured 2026-12-07, eu-north1, gpu-h100-sxm Spot]` | Result |
|---|---|---|---|
| Success rate | ≥ 0.90 | 0.0 | **FAIL** |
| p95 time per asset | ≤ 60 s | 1.22 s | PASS |
| Cost per accepted asset | ≤ $0.012 | none (0 accepted) | **FAIL** |

The reference run misses two targets. The judge accepted none of the 25 pictures, so the success rate is 0 and there is no cost per accepted picture: a number that cannot be computed fails. Without `trace_metrics.json` the verdict is the same, though p95 is then an approximation (the per-step p95s added up).

## Interruption recovery

Does a stopped run resume without redoing finished work? Lesson 3.2's resume proof answers it: `summary.json` → `regenerated_count` must be 0, after a run that really was stopped. `slo.py` prints this evidence for you. The reference run was stopped after 5 pictures, and the replacement Job drew the other 20 and redrew none, so the row is green.

## Safety

What stops an unsafe or off-brand asset from shipping? Name the check that runs before delivery and say what happens to a blocked asset. In Module 3, the lesson 2.4 judge reviews every picture before it counts as accepted. In the reference run it blocked all 25 for the same reason, a painted signature, so the check works; the pictures do not.

## Permissions

Can a tool or a bug overspend or leak? Three pieces of evidence: a spending cap is set (at least a Job timeout; lesson 3.4 adds a budget, deadline and pass-rate floor), keys are scoped to what they need, and the run folder holds no secret.

```bash
uv run python 04-evaluation-observability-production/code/scan_secrets.py --run <your Module 3 run folder>
```

It writes `secrets_scan.json` and exits with 1 on a hit. A hit is reported by file, line, rule and a short fingerprint, never by its value, so the report is safe to share. A clean scan means none of its patterns matched; it does not prove there is no secret.

## Model licences

May we use each model for this purpose? [code/licences.md](code/licences.md) has one line per course model, read from the model cards on 2026-11-19 (Gemma's terms on 2026-12-08) and rated against this course's purpose: **research and education, not commercial use**. One of ours needs a closer look: the image model's card (Sana) says "intended for research purposes only". That fits this course, and it would rule Sana out for a commercial product. Module 3's judge, Gemma 3, has its own row. Check the cards again on the day you fill in your own table.

## AI-content marking

In the EU, generated images, audio and video must be marked or disclosed as AI-generated (EU AI Act, Article 50). None of the course models marks its output for you. State how your pipeline does it: metadata, a visible label, a watermark, or disclosure text next to the asset.

## Readiness checklist

[code/readiness.md](code/readiness.md) has five rows. Each is green or red, and each needs evidence: a file, a number or a named check. Every red row also needs an owner and a date.

| # | Row | Evidence | Reference run |
|---|---|---|---|
| 1 | Interruption recovery | `regenerated_count` = 0 after a real stop | green |
| 2 | Safety | named check before delivery; what happens to a blocked asset | green |
| 3 | Permissions | spending cap set; scoped keys; `secrets_scan.json` clean | green |
| 4 | Model licences | one line per model in `licences.md` | green (course use) |
| 5 | AI-content marking | how outputs are marked or disclosed | **red** |

How far do you trust the judge? If you did lesson 4.1, add the judge's agreement rate with your human labels under the table.

## Go/no-go decision

The rule: **go** if the SLO passes and no row is red. **Go with conditions** if the SLO passes and every red row has an owner and a date. Otherwise **no-go**.

```mermaid
flowchart TD
  A["Run folder + trace_metrics.json"] --> B{"slo.py --check<br/>passes?"}
  B -- no --> N["No-go<br/>fix, or change the target and say why"]
  B -- yes --> C{"Any red row in<br/>readiness.md?"}
  C -- no --> G["Go"]
  C -- yes --> D{"Every red row has<br/>an owner and a date?"}
  D -- yes --> GC["Go with conditions"]
  D -- no --> N
```

Ours is **no-go**. The judge accepted 0 of 25 pictures: every one has a painted signature, although the prompt already says "no signatures", so rewording the prompt will not fix it: the image step needs to change. Cost needs work too: 97% of the $0.244 went on start-up and model load, so more pictures per Job would make each one cheaper. And outputs are not marked as AI-generated yet. That is a good result: the check did its job before anything shipped. Write your decision and its reason under "Go / no-go decision" in `slo.md`, and the same decision on the last line of `readiness.md`.

## Practice: readiness checklist and capstone brief

1. Run `scan_secrets.py` on your run folder first: `slo.py` picks up its result.
2. Set your own targets in `slo.yaml`, each with its reason, and run `slo.py --check` on your run.
3. Fill in `readiness.md`: the notebook copies it to `runs/04-evaluation-observability-production/<run_id>/`. Every row needs evidence, and every red row an owner and a date.
4. Write your decision under "Go / no-go decision" in `slo.md`, and the same decision on the last line of `readiness.md`.
5. Fill in [code/capstone_brief.md](code/capstone_brief.md) (one page) and put it in your capstone. Reviewers score evaluation, reliability, and observability and SLO from it.

<!-- nav:start -->
[← Previous: 4.3 Tracing Runs with MLflow](03-tracing-mlflow.md) · [Next: Capstone Project: Production Multimodal Agent →](../projects/README.md)
<!-- nav:end -->
