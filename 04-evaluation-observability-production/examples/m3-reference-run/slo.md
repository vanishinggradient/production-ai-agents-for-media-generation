# SLO check: m4-reference-01-2a0dbe036108

<!-- slo-check:start -->

Source: `trace_metrics.json (MLflow traces)`

| Target | Threshold | Actual | Result | Why this target |
|---|---|---|---|---|
| Success rate | >= 0.9 | 0.0 | **FAIL** | Only judge-accepted assets count, so this also guards quality. Below 9 in 10, a 1,000-record run leaves 100+ records to fix by hand. |
| p95 time per asset (s) | <= 60 | 1.222 | PASS | At 60 s per asset, 10 parallel workers finish a 1,000-record run in under 2 hours. |
| Cost per accepted asset ($) | <= 0.012 | None | **FAIL** | The budget allows $12 per 1,000 accepted cards, start-up cost included. |

**SLO: FAIL (2 of 3 targets missed)**

Evidence for `readiness.md`:

- Judge coverage: 25 of 25 pictures reviewed
- Recovery: green: resumed after 5 pictures; regenerated_count = 0
- Permissions (secrets part only; budgets and key scopes are yours to state): green: secrets scan clean (58 files)

<!-- slo-check:end -->

## Go / no-go decision

The rule: **go** if the SLO passes and `readiness.md` has no red row. **Go with conditions** if
the SLO passes and every red row has an owner and a date. Otherwise **no-go**.

**No-go.** The judge accepted 0 of 25 pictures, so the success rate is 0 and there is no cost per accepted picture. Every review names a painted signature in the bottom-right corner, although the prompt already says "no signatures": the fix belongs in the image step, not the prompt wording. Cost: 97% of the $0.244 total was start-up and model load, so more pictures per Job would cut the cost of each. Outputs are not marked as AI-generated yet (readiness row 5, red).
