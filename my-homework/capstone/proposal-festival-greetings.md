# Capstone proposal: Japan Habba festival greeting factory

Track: Standard. Status: proposal only, no code yet.

Review: Nikhil on 29 Dec 2026. Earliest Standard attempt: 7 Jan 2027 (`repo/projects/README.md`).

## 1. Problem and User

Japan Habba is a Japanese culture festival in Bengaluru. Nikhil volunteers there. After the festival, the volunteer team wants to thank the people who made it work: the ticketing desk, cosplayers, performers, workshop helpers and a sample of attendees.

Today that thank-you is a manual message, or it does not happen. The team is tired after the event and nobody has a list of personal details to work from.

This factory takes a table of people and produces three assets per person:

- a personalised illustrated thank-you card (PNG),
- a short spoken thank-you (MP3),
- for a 10-person sample, a 5-second animated card (MP4).

A run of 100 records covers the core team, volunteers and a sample of attendees. The team can send each card and voice note on WhatsApp or email.

**Open question:** the festival lead has not approved the use of AI for festival material. This may stay a personal demo until the team says yes.

## 2. Input Records (CSV or JSONL)

- Dataset: synthetic. 100 records, no real people. Names are invented.
- Schema: `id`, `name`, `role`, `favourite`, `language`.
  - `role`: ticketing volunteer, cosplayer, performer, workshop helper, attendee.
  - `favourite`: a Japanese culture element, for example matsuri, taiko, origami, anime style, calligraphy, ramen, sakura.
  - `language`: `en` or `ja`. The image prompt is always English. The spoken line is English, plus a one-line Japanese greeting only if the speech model supports it.
- Batch size: 100 records for image and speech. A deterministic 10-record sample for video, `seed=42`.
- The schema has no photo or voice upload, so the run needs no consent or PII handling. The inputs stay synthetic.

Sample rows:

| id | name | role | favourite | language |
|---|---|---|---|---|
| f001 | Meera | ticketing volunteer | taiko | en |
| f002 | Haruto | performer | matsuri | ja |
| f003 | Ananya | cosplayer | anime style | en |

## 3. GPU media models

All IDs, revisions, GPU platforms and presets below are copied from `repo/examples/mediafactory/config/models.yaml`.

| Role | Exact model ID and revision | Modality | Target GPU and preset | Licence |
|---|---|---|---|---|
| Image | `Efficient-Large-Model/Sana_1600M_1024px_diffusers` (`ac0da2ff55fbe434795be0dce883042e4d49e2fc`) | Text-to-image, 1024x1024 PNG | `gpu-l40s-a` / `1gpu-8vcpu-32gb` | [Apache-2.0](https://huggingface.co/Efficient-Large-Model/Sana_1600M_1024px_diffusers/blob/main/LICENSE) |
| Speech | `hexgrad/Kokoro-82M` (`f3ff3571791e39611d31c381e3a41a3af07b4987`) | Text-to-speech, MP3 | `gpu-l40s-a` / `1gpu-8vcpu-32gb` | [Apache-2.0](https://huggingface.co/hexgrad/Kokoro-82M) |
| Video | `Wan-AI/Wan2.2-TI2V-5B-Diffusers` (`b8fff7315c768468a5333511427288870b2e9635`) | Image-to-video, 832x480 MP4, 5 s | `gpu-l40s-a` / `1gpu-8vcpu-32gb` | [Apache-2.0](https://huggingface.co/Wan-AI/Wan2.2-TI2V-5B-Diffusers) |

The default `video` role in `models.yaml` is `Wan-AI/Wan2.2-I2V-A14B-Diffusers` on `gpu-h100-sxm` / `1gpu-16vcpu-200gb`. This plan uses the `profiles.l40s.video` entry instead. The repo has a measured L40S time for the 5B model (`repo/01-consistent-media-generation-on-serverless-gpus/01-landscape.md:168`) and the L40S rate is much lower than the H100 rate.

Licences are from the model table in `repo/01-consistent-media-generation-on-serverless-gpus/01-landscape.md:193`.

## 4. Pipeline and Quality Checks

The flow is the one in `repo/examples/mediafactory/SPEC.md`:

brief -> planner (LLM) -> image tool -> judge -> speech tool -> video tool -> Object Storage.

1. **Plan (`llm`).** `openai/gpt-oss-120b` from `models.yaml` writes a JSON plan: `copy`, `image_prompt`, `speech_text`, `motion_prompt`. The plan is checked against a closed schema before any GPU call.
2. **Image (`image`) + judge (`judge`).** Sana draws the card. `moonshotai/Kimi-K3` scores it against the rubric. On RETRY, the judge's `fix` goes back to the planner and the image is redrawn, up to 3 attempts.
3. **Speech (`speech`).** Kokoro reads the `speech_text` for records whose image passed. The default voice is `af_heart` from `models.yaml`.
4. **Video (`video`).** The 10-record sample is animated from the winning keyframe. The video stage runs only after image PASS.
5. **Store and trace.** Each asset and its `result.json` go to Object Storage. `events.jsonl`, `metrics.json` and `summary.json` record the trace, cost and pass rate.

**Agent and async Jobs.** The agent has at least two tools: `plan_record` (LLM), `run_gpu_stage` (submits a batch Job), `judge_image` (VLM) and `resume_run` (reads a ticket). Image, speech and video run as Spot GPU Jobs. Each Job gets an ID and a persisted ticket (`intent`, `submitted`, `completed` or `failed`). A killed run checks `result.json` by `spec_hash` and skips finished work (`repo/examples/mediafactory/SPEC.md` section 8.2).

**Two observable judge acceptance criteria:**

1. The requested `favourite` element is clearly visible in the card.
2. The card has no readable text, logos or real brand marks. The greeting is spoken, not drawn.

A separate speech check measures duration and the word error rate of an ASR transcript against the greeting text.

**Human labels and SLO.** Two volunteers label 30 cards PASS or RETRY before the run. The judge's agreement with those labels is the quality baseline. The run report checks three SLOs: p95 generation time under 30 s for image, under 10 s for speech and under 5 min for video after the model is ready; cost per accepted asset under `$0.05`; and a trace for every record.

**Japanese line.** The repo does not pin a Japanese voice. `models.yaml` sets `voice: af_heart` and `models.py` sets `lang_code="a"` for American English (`repo/01-consistent-media-generation-on-serverless-gpus/code/models.py:99`). The repo says Kokoro has 54 voices in 8 languages (`repo/01-consistent-media-generation-on-serverless-gpus/01-landscape.md:123`) but does not list Japanese. So this plan does not promise a Japanese line. It adds one only after a test confirms a Japanese voice works through the same endpoint. If the test fails, the English line is the only speech.

## 5. Initial Budget Estimate (Lesson 1.5 Cost Model)

The template's formulas:

- `c = rate x t_gen`
- `F = rate x (t_start + t_ready)`

Inputs:

- Rate: `$1.5484/h` for an on-demand L40S in eu-north1, read 11 Nov 2026, which is `$0.0004301/s` (`repo/01-consistent-media-generation-on-serverless-gpus/01-landscape.md:127`, `repo/projects/proposal-template.md:66`).
- `t_gen`: image `4.42 s`, speech `1.88 s`, video `157.49 s` on L40S (`repo/01-consistent-media-generation-on-serverless-gpus/01-landscape.md:165-168`).
- `F` per worker: image `$0.1140` (`265.05 s`), speech `$0.1042` (`242.27 s`), video `$0.3106` (`722.20 s`). These are the worked example values at the same rate (`repo/projects/proposal-template.md:69-76`).

Target batch: 100 image and speech records, 10 video records, plus a 20% retry allowance. That is 120 image generations, 120 speech generations and 12 video generations.

| Step | `t_gen` | `c` per generation | Shard Jobs | `F` per Job | Generations | Marginal | Fixed | Subtotal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Image | 4.42 s | $0.001901 | 2 | $0.1140 | 120 | $0.2281 | $0.2280 | $0.4561 |
| Speech | 1.88 s | $0.000809 | 1 | $0.1042 | 120 | $0.0970 | $0.1042 | $0.2012 |
| Video | 157.49 s | $0.067738 | 2 | $0.3106 | 12 | $0.8128 | $0.6212 | $1.4340 |

Subtotals use the unrounded `c` value. The `c` column is rounded to 6 decimals.

Estimated total GPU compute: **about $2.09**. A run budget cap of `$5.00` leaves room for retries and price movement.

Planner and judge tokens are extra. `models.yaml` lists `$0.15` per million input tokens and `$0.60` per million output tokens for `openai/gpt-oss-120b`, and `$0.20` / `$0.80` for `moonshotai/Kimi-K3`.

Two image Jobs and two video Jobs keep wall time down. One Job per stage would lower `F` by `$0.4246` in total but take longer.

## Sources

- `repo/projects/proposal-template.md`
- `repo/projects/README.md`
- `repo/examples/mediafactory/config/models.yaml`
- `repo/examples/mediafactory/SPEC.md`
- `repo/01-consistent-media-generation-on-serverless-gpus/01-landscape.md`
- `repo/01-consistent-media-generation-on-serverless-gpus/code/models.py`
