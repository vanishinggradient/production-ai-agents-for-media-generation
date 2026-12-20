# Readiness review: <run_id>

Five rows. Each one is **green** or **red**, and each needs evidence: a file, a number or a named
check. A red row also needs an owner and a date by which it turns green.
`slo.py --check` prints the evidence for rows 1 and 3 into `slo.md`; copy it here.

| # | Row | Question | Status | Evidence | Owner | Date (if red) |
|---|---|---|---|---|---|---|
| 1 | Interruption recovery | Does a stopped run resume without redoing finished work? | | `summary.json` → `regenerated_count` (must be 0, after a real stop) | | |
| 2 | Safety | What stops an unsafe or off-brand asset from shipping? | | Name the check that runs before delivery, and say what happens to a blocked asset | | |
| 3 | Permissions | Can a tool or a bug overspend or leak? | | Spending cap set (at least a Job timeout; lesson 3.4's budget, deadline and pass-rate floor), with values; keys scoped to what they need; `secrets_scan.json` clean | | |
| 4 | Model licences | May we use every model for this purpose? | | One line per model in `licences.md`, checked on a stated date | | |
| 5 | AI-content marking | Are outputs marked or disclosed as AI-generated? | | How: metadata, visible label, watermark, or disclosure text. See EU AI Act, Article 50 | | |

**Judge trust.** How far do you trust the judge? If you did lesson 4.1, give its agreement rate
with your human labels: ____ % on ____ labelled assets.

**Decision**, using the rule in `slo.md`: go / go with conditions / no-go, because ____.
