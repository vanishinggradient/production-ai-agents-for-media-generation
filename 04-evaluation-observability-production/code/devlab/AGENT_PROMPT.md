# Prompt: let your coding agent set up your MLflow Devlab

Use this if you work with a coding agent (such as Claude Code) that has the Nebius agent skills
installed: `claude plugin marketplace add nebius/skills && claude plugin install nebius-cloud@nebius`.
Paste the block below. It produces the same Devlab as `mlflow_devlab.sh up`.

```text
Set up my MLflow Devlab for lessons 4.3 and 4.4, following the nebius-devlabs skill and its safety
tiers. Use the script 04-evaluation-observability-production/code/devlab/mlflow_devlab.sh; do not hand-write a
different create command.

1. Export AI_AGENT. Ask me for my Nebius profile and project, then export NEBIUS_PROFILE and
   NEBIUS_PROJECT_ID. Never use a default profile or project silently.
2. Run `bash 04-evaluation-observability-production/code/devlab/mlflow_devlab.sh check` and show me the result.
3. Run `plan`. If it reports that the token secret is missing, stop and ask me to run
   `bash 04-evaluation-observability-production/code/devlab/mlflow_devlab.sh secret` myself. You never create the
   token or the secret, and you never print or read the token. Otherwise show me the create
   command, the size and the hourly cost, and wait for my yes.
4. After my yes, run `up --yes` once. Never retry a failed create; run `status` and show me
   what you find.
5. Tell me the MLflow address, how to open the UI (`ui`), the hourly cost, and the `stop`
   command. Deleting (`down`) is my step, never yours.

Fixed values: CPU only (cpu-e2, 2vcpu-8gb), 20Gi disk, no public IP, no SSH key, no other secrets
on the Devlab, at most one MLflow Devlab.
```
