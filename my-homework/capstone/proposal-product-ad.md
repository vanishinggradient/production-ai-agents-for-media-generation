# Capstone proposal: product ad shot factory

Track: Standard. Status: proposal only, no code yet.

Review: Nikhil on 29 Dec 2026. Earliest Standard attempt: 7 Jan 2027 (`repo/projects/README.md`).

## 1. Problem and User

Small Indian D2C brands sell on Instagram, WhatsApp and their own store. They have a product photo and a short brief, but no studio budget to shoot a still, a voice-over and a short loop for every SKU. A brand with 40 SKUs cannot book 40 shoots.

This factory takes one record per SKU and produces a set of ad assets:

- a 1024x1024 keyframe,
- a spoken voice-over line,
- for a 10-SKU sample, a 5-second product loop.

A run of 100 records covers a season of SKUs. The keyframe and voice-over run for all records. The video runs only for the sample, and only after the keyframe passes the judge.

Concrete user: a fictional Bengaluru skincare brand with 40 SKUs and one marketing generalist. They need a week of posts, not a TV commercial. The assets are checked for product visibility and brand-safe text before delivery.

## 2. Input Records (CSV or JSONL)

Start from `repo/examples/mediafactory/applications/product_ad/records.csv`. Its schema already fits the task:

`id`, `product`, `audience`, `format`, `shot`, `must_show`, `must_not`.

- `id`: one SKU per row.
- `product`: the product name and a short description.
- `audience`: who the ad is for.
- `format`: for example `16:9` or `1:1`.
- `shot`: the scene and action.
- `must_show`: the product and props that must be visible.
- `must_not`: real brand names, logos, readable text or anything else that must stay out.

Add two optional columns:

- `style`: a preset name from `application.yaml`, for example `cinematic` or `clean_studio`.
- `voice`: a Kokoro voice ID for records that need a different voice.

Batch size: 100 synthetic SKUs for image and speech. A deterministic 10-SKU sample for video, `seed=42`.

The bundled CSV has 3 rows. The capstone needs 100 synthetic SKUs in the same schema. No real brand names or logos.

Sample row from `repo/examples/mediafactory/applications/product_ad/records.csv`:

| id | product | audience | format | shot | must_show | must_not |
|---|---|---|---|---|---|---|
| ad01 | Byte Brew, a fictional coffee brand | software developers | 16:9 | a developer at a desk late at night takes the first sip and relaxes | the cup, the developer, a laptop | real brand names, logos, readable text or code |

**What I would change in the application:**

- Add a `speech` stage after `image`, gated on image PASS.
- Add `speech_text` to `copy_schema`. Reuse the planner's `copy` field as the voice-over script, capped at 55 words.
- Add `video.sample` with `n: 10, seed: 42`.
- Keep the `must_show`, `must_not` and `shot_composition` rubric.
- Add a deterministic speech check: duration between 5 and 20 seconds, and the product name appears in the ASR transcript.
- Keep `record_budget_usd: 2.00`. Set `run_budget_usd` to `5.00` as a tighter cap for the capstone run.

## 3. GPU media models

All IDs, revisions, GPU platforms and presets below are copied from `repo/examples/mediafactory/config/models.yaml`.

| Role | Exact model ID and revision | Modality | Target GPU and preset | Licence |
|---|---|---|---|---|
| Image | `Efficient-Large-Model/Sana_1600M_1024px_diffusers` (`ac0da2ff55fbe434795be0dce883042e4d49e2fc`) | Text-to-image, 1024x1024 PNG | `gpu-l40s-a` / `1gpu-8vcpu-32gb` | [Apache-2.0](https://huggingface.co/Efficient-Large-Model/Sana_1600M_1024px_diffusers/blob/main/LICENSE) |
| Speech | `hexgrad/Kokoro-82M` (`f3ff3571791e39611d31c381e3a41a3af07b4987`) | Text-to-speech, MP3 | `gpu-l40s-a` / `1gpu-8vcpu-32gb` | [Apache-2.0](https://huggingface.co/hexgrad/Kokoro-82M) |
| Video | `Wan-AI/Wan2.2-I2V-A14B-Diffusers` (`b8fff7315c768468a5333511427288870b2e9635`) | Image-to-video, 832x480 MP4, 5 s | `gpu-h100-sxm` / `1gpu-16vcpu-200gb` | [Apache-2.0](https://huggingface.co/Wan-AI/Wan2.2-I2V-A14B-Diffusers) |

The video model is the default `video` role in `models.yaml`. The product shape and label placement matter more here than in a greeting card, so the larger 14B model on H100 is a reasonable default. The cost is higher, which is why video runs on a 10-SKU sample.

Licences are from the model table in `repo/01-consistent-media-generation-on-serverless-gpus/01-landscape.md:193`.

## 4. Pipeline and Quality Checks

The flow is the one in `repo/examples/mediafactory/SPEC.md`:

brief -> planner (LLM) -> image tool -> judge -> speech tool -> video tool -> Object Storage.

1. **Plan (`llm`).** `openai/gpt-oss-120b` from `models.yaml` writes a JSON plan: `copy`, `image_prompt`, `speech_text`, `motion_prompt`. The plan is checked against `copy_schema` before any GPU call.
2. **Image (`image`) + judge (`judge`).** Sana draws the keyframe. `moonshotai/Kimi-K3` scores it against the rubric. On RETRY, the judge's `fix` goes back to the planner and the keyframe is redrawn, up to 3 attempts.
3. **Speech (`speech`).** Kokoro reads `speech_text` for records whose image passed. The default voice is `af_heart` from `models.yaml`.
4. **Video (`video`).** The 10-SKU sample is animated from the winning keyframe. The video stage runs only after image PASS.
5. **Store and trace.** Each asset and its `result.json` go to Object Storage. `events.jsonl`, `metrics.json` and `summary.json` record the trace, cost and pass rate.

**Agent and async Jobs.** The agent has at least two tools: `plan_record` (LLM), `run_gpu_stage` (submits a batch Job), `judge_image` (VLM) and `resume_run` (reads a ticket). The batch runs as Spot GPU Jobs:

- 4 image Jobs, 25 records each.
- 2 speech Jobs, 50 records each.
- 1 video Job for the 12 sampled clips (10 records plus retry allowance).

Each Job gets an ID and a persisted ticket (`intent`, `submitted`, `completed` or `failed`). A killed run checks `result.json` by `spec_hash` and skips finished work (`repo/examples/mediafactory/SPEC.md` section 8.2).

**Two observable judge acceptance criteria:**

1. The product and every element in `must_show` are clearly visible in the keyframe.
2. Nothing in `must_not` appears: no real brand names, logos, readable text or watermarks.

A third rubric check, `shot_composition`, confirms the keyframe is suitable for image-to-video. A separate speech check measures duration and checks the product name in the ASR transcript.

**Human labels and SLO.** The brand's marketing generalist labels 30 keyframes PASS or RETRY before the run. The judge's agreement with those labels is the quality baseline. The run report checks three SLOs: p95 generation time under 30 s for image, under 10 s for speech and under 5 min for video after the model is ready; cost per accepted asset under `$0.05`; and a trace for every record.

## 5. Initial Budget Estimate (Lesson 1.5 Cost Model)

The template's formulas:

- `c = rate x t_gen`
- `F = rate x (t_start + t_ready)`

Inputs for image and speech:

- Rate: `$1.5484/h` for an on-demand L40S in eu-north1, read 11 Nov 2026, which is `$0.0004301/s` (`repo/01-consistent-media-generation-on-serverless-gpus/01-landscape.md:127`, `repo/projects/proposal-template.md:66`).
- `t_gen`: image `4.42 s`, speech `1.88 s` on L40S (`repo/01-consistent-media-generation-on-serverless-gpus/01-landscape.md:165-166`).
- `F` per worker: image `$0.1140` (`265.05 s`), speech `$0.1042` (`242.27 s`). These are the worked example values at the same rate (`repo/projects/proposal-template.md:69-73`).

Inputs for video:

- Rate: `$4.50/h` for an on-demand H100 in eu-north1, read 11 Nov 2026, which is `$0.00125/s` (`repo/01-consistent-media-generation-on-serverless-gpus/01-landscape.md:127`).
- `t_gen`: `76.675 s` median for Wan2.2-I2V-A14B on H100 (`repo/01-consistent-media-generation-on-serverless-gpus/assets/example_runs/h100.json`).
- Startup: `157.7 s` (`repo/01-consistent-media-generation-on-serverless-gpus/05-measuring-costs.md:95`).
- Model load: `1045.976 s` (`repo/01-consistent-media-generation-on-serverless-gpus/assets/example_runs/h100.json`).
- `F = $0.00125 x (157.7 + 1045.976) = $1.5046` per video worker.

Target batch: 100 image and speech records, 10 video records, plus a 20% retry allowance. That is 120 image generations, 120 speech generations and 12 video generations.

| Step | `t_gen` | `c` per generation | Shard Jobs | `F` per Job | Generations | Marginal | Fixed | Subtotal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Image | 4.42 s | $0.001901 | 4 | $0.1140 | 120 | $0.2281 | $0.4560 | $0.6841 |
| Speech | 1.88 s | $0.000809 | 2 | $0.1042 | 120 | $0.0970 | $0.2084 | $0.3054 |
| Video | 76.68 s | $0.095844 | 1 | $1.5046 | 12 | $1.1501 | $1.5046 | $2.6547 |

Subtotals use the unrounded `c` value. The `c` column is rounded to 6 decimals.

Estimated total GPU compute: **about $3.64**. A run budget cap of `$5.00` leaves room for retries and price movement.

Planner and judge tokens are extra. `models.yaml` lists `$0.15` per million input tokens and `$0.60` per million output tokens for `openai/gpt-oss-120b`, and `$0.20` / `$0.80` for `moonshotai/Kimi-K3`.

One video Job keeps the fixed H100 load cost to one payment. Two video Jobs would halve the video wall time but add `$1.5046`. For a 10-SKU sample, one Job is the better trade.

## Sources

- `repo/projects/proposal-template.md`
- `repo/projects/README.md`
- `repo/examples/mediafactory/config/models.yaml`
- `repo/examples/mediafactory/SPEC.md`
- `repo/examples/mediafactory/applications/product_ad/application.yaml`
- `repo/examples/mediafactory/applications/product_ad/records.csv`
- `repo/examples/mediafactory/applications/product_ad/rubric.yaml`
- `repo/01-consistent-media-generation-on-serverless-gpus/01-landscape.md`
- `repo/01-consistent-media-generation-on-serverless-gpus/05-measuring-costs.md`
- `repo/01-consistent-media-generation-on-serverless-gpus/assets/example_runs/h100.json`
