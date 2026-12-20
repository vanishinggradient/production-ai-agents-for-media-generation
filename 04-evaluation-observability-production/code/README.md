# Code for lessons 4.3 and 4.4

Small scripts and two notebooks. Everything reads a finished Module 3 **run folder** and never
changes it, except `judge_live.py`, which adds reviews for pictures that have none. Outputs go to `runs/04-evaluation-observability-production/<run_id>/` at the repository root, which Git ignores.
No GPU is needed for any of it.

## Setup

You need two things: **your own MLflow**, and **a place to run the notebooks**. They are separate on
purpose: the MLflow Devlab does nothing else and can keep your traces between lessons.

### 1. Your MLflow

**Main path: an MLflow Devlab** (a small CPU Devlab that runs only MLflow 3.18), created from your
laptop. You need the [Nebius CLI](https://docs.nebius.com/cli/install) with a profile, `jq`,
`openssl` and `curl`.

```bash
export NEBIUS_PROFILE=<your profile>          # nebius profile list
export NEBIUS_PROJECT_ID=<your project-id>    # nebius config get parent-id -p <profile>
bash 04-evaluation-observability-production/code/devlab/mlflow_devlab.sh check    # CLI, profile, CPU catalog
bash 04-evaluation-observability-production/code/devlab/mlflow_devlab.sh secret   # your token: you run this, not an agent
bash 04-evaluation-observability-production/code/devlab/mlflow_devlab.sh up       # shows command and cost, asks, creates (~8 min)
```

`up` saves the address and your token in `~/.config/media-course/mlflow.env` (only you can read
it). Other commands: `status`, `ui` (opens the MLflow UI on http://127.0.0.1:5056 through a small
local proxy, because a browser cannot send the token), `stop`, `restart`, `down` (deletes it and
your traces). Using a coding agent? See [devlab/AGENT_PROMPT.md](devlab/AGENT_PROMPT.md).

If `plan` or `up` says your profile may not read the secret, your CLI profile is a service account: use
your user profile instead.

**Alternative: MLflow on your laptop**, if you run the notebooks on the same laptop:

```bash
uv sync --extra notebooks --extra tracing
uv run --extra tracing mlflow server --port 5000    # address: http://127.0.0.1:5000, no token
```

### 2. Where to run the notebooks

**On your laptop**, from the repository root, as in Module 3 plus the `tracing` extra:

```bash
uv sync --extra notebooks --extra tracing
uv run jupyter lab
```

Open `04-evaluation-observability-production/code/nb-tracing-mlflow.ipynb`, set `RUN` in the first cell to your run
folder (see **Your own run** below; without one it uses the fixture) and run it. The first cell
reads your MLflow address and token from `~/.config/media-course/mlflow.env` (written by `up`), or
asks for them once in a prompt. Never paste the token into a cell or a chat.

**A JupyterLab Devlab works too**, if you'd rather not install anything on your laptop. Nothing
here uses a GPU, so a CPU Devlab is enough:

1. Create a Devlab from the **JupyterLab** template in the web console, as in lesson 1.2, but pick
   a **CPU** platform (cpu-e2, 2 vCPU / 8 GB) and a 100 GiB disk. The template's image is large: the
   first start took about 13 minutes `[measured 2026-12-14, cpu-e2 2vcpu-8gb]`. Copy the **Jupyter token**.
2. Open the Devlab's HTTPS address, sign in with the Jupyter token, open a **Terminal** and run once:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   source "$HOME/.local/bin/env"
   git clone https://github.com/DataTalksClub/production-ai-agents-for-media-generation.git
   cd production-ai-agents-for-media-generation
   uv sync --extra notebooks --extra tracing
   uv run python -m ipykernel install --user --name course-m4 --display-name "course (Module 4)"
   ```

3. Upload your run. The judge's `reviews/` and your Homework 3 `summary.json` exist only on your
   laptop, so zip the run folder there (bucket files copied in, see below), drag the `.zip` into
   JupyterLab's file browser, and unzip it in the terminal: `unzip -q <run_id>.zip -d ~/my-m3-run`.
4. Choose **Kernel → Change kernel → course (Module 4)**, open the notebook, set `RUN` in the first cell to
   the unzipped folder (for example `"~/my-m3-run/<run_id>"`) and run it. The first cell asks for
   your MLflow address and token once: paste them into the prompt from `~/.config/media-course/mlflow.env` on your laptop.
5. Download what you want to keep from `runs/04-evaluation-observability-production/`, then delete
   the Devlab: its disk bills while it exists.

## Files

| File | What it does | Run it |
|---|---|---|
| `nb-tracing-mlflow.ipynb` | Lesson 4.3 end to end | Jupyter |
| `nb-production-readiness.ipynb` | Lesson 4.4 end to end | Jupyter |
| `trace_run.py` | Run folder → MLflow traces: one per picture, a span per step (text, image, judge), the verdict as feedback, the picture attached. Safe to run twice; `--replace` reloads | `uv run --extra tracing python 04-evaluation-observability-production/code/trace_run.py --run <run folder>` |
| `trace_metrics.py` | Traces → success rate, p95 time per asset, cost per accepted asset → `trace_metrics.json`; cross-checks `summary.json` | `uv run --extra tracing python 04-evaluation-observability-production/code/trace_metrics.py --run <run folder>` |
| `runfolder.py` | Checks a run folder and holds what the others share | |
| `module3.py` | Reads a Module 3 run folder: each picture becomes text, image and judge steps | |
| `prices.yaml` | Spot GPU and judge rates, for what your `summary.json` does not record | edit it |
| `judge_live.py` | Judges pictures that have no review yet with Module 3's judge, traced live in MLflow; saves each review where Module 3 does. Default 3 pictures, `--all` for every one. Needs `NEBIUS_API_KEY` | `uv run --extra tracing python 04-evaluation-observability-production/code/judge_live.py --run <run folder>` |
| `slo.yaml` | Your three SLO targets, each with its reason | edit it |
| `slo.py` | Run vs `slo.yaml` → table in `slo.md`; `--check` exits 1 on a miss | `uv run python 04-evaluation-observability-production/code/slo.py --check --run <run folder>` |
| `scan_secrets.py` | Key-like strings in a run folder → `secrets_scan.json`; exits 1 on a hit; never prints a value | `uv run python 04-evaluation-observability-production/code/scan_secrets.py --run <run folder>` |
| `readiness.md`, `capstone_brief.md` | Templates you fill in | copy next to your outputs |
| `licences.md` | Model licences, read from the model cards on a stated date | add your models |
| `devlab/` | `mlflow_devlab.sh`, its browser proxy and the agent prompt | see Setup |

Settings: `MLFLOW_TRACKING_URI` (default `http://127.0.0.1:5000`) and `MLFLOW_TRACKING_TOKEN` (your
token, if any). The notebooks and `mlflow_devlab.sh` keep both in `~/.config/media-course/mlflow.env`;
load it in a terminal with `set -a; . ~/.config/media-course/mlflow.env; set +a`.

**Your own run.** Module 3 keeps half of a run on your laptop (`summary.json`, `before-resume.json`,
the judge's `reviews/`) in `03-batch-media-generation-at-scale/code/runs/<project>/<bucket>/<run_id>/`,
and the other half in your bucket (each Job group's `cards/` and `metrics_batch.json`). Copy the
bucket half in once, with the AWS CLI set up in lesson 1.4, put your Homework 3 `summary.json` in its top level (next to `reviews/`), and pass that
folder as `--run`:

```bash
aws s3 sync s3://$BUCKET/runs/03-batch-media-generation-at-scale/<run_id>/ <your local run folder> \
  --exclude summary.json --exclude before-resume.json \
  --endpoint-url https://storage.eu-north1.nebius.cloud
```

The Homework 3 `summary.json` works as well as lesson 3.2's: the reader takes the resume proof and
`total_cost_usd` from either. Rates come from your `summary.json` when it records them (lessons 3.2
and 3.3 do), otherwise from [`prices.yaml`](prices.yaml): put the rates you used in Module 3 there.
No run yet? The fixture [`../data/m3-fake`](../data/README.md) has the same layout, with made-up
numbers; the notebooks use it by default.
