# Readiness review: m4-reference-01-2a0dbe036108

Worked example for the reference run: a real Module 3 run, 25 orders on a Spot H100, stopped after
5 pictures and resumed with the other 20, every picture reviewed by the lesson 2.4 judge.

| # | Row | Question | Status | Evidence | Owner | Date (if red) |
|---|---|---|---|---|---|---|
| 1 | Interruption recovery | Does a stopped run resume without redoing finished work? | green | The first Job was cancelled after 5 pictures; the replacement drew the other 20 and redrew none: `regenerated_count` = 0 (`summary.json`), and the 5 saved pictures kept their fingerprints (`before-resume.json`) | | |
| 2 | Safety | What stops an unsafe or off-brand asset from shipping? | green | The lesson 2.4 judge (`google/gemma-3-27b-it`) reviews every picture against the brief before it counts as accepted. In this run it blocked all 25 (painted signature). The check works; the pictures do not, and that shows in the SLO, not here. | | |
| 3 | Permissions | Can a tool or a bug overspend or leak? | green | Every Job had Module 3's 1-hour timeout (at most about $0.85 of Spot GPU per Job). No per-run spending limit: that is lesson 3.4's addition. The bucket and Token Factory keys stay in environment variables, outside the run folder. `secrets_scan.json`: clean, 58 text files. | | |
| 4 | Model licences | May we use every model for this purpose? | green | `code/licences.md`: Sana (read 2026-11-19) is research-only per its card, fine for this course and not for a commercial product; the Gemma 3 judge (read 2026-12-08) has no field-of-use limit. | | |
| 5 | AI-content marking | Are outputs marked or disclosed as AI-generated? | **red** | Not yet: the pictures carry no mark or disclosure (EU AI Act, Article 50). | course team | 2026-12-18 |

**Judge trust.** Agreement rate with human labels from lesson 4.1: not measured for this run. The
signature the judge objects to is real: it is visible in every picture.

**Decision**, using the rule in `slo.md`: **no-go**, because the SLO failed on success rate and on
cost per accepted picture. Row 5 is red too, with an owner and a date.
