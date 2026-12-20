#!/usr/bin/env bash
# mlflow_devlab.sh: your own MLflow 3 in a small CPU-only Nebius Devlab (lessons 4.3 and 4.4).
#
#   bash 04-evaluation-observability-production/code/devlab/mlflow_devlab.sh <command> [--yes]
#
# Commands, in the order you use them
#   check     CLI version, profile, project, tools, CPU catalog                     (read only)
#   secret    make an access token, store it as a Nebius secret, save your copy     (run it yourself)
#   plan      build the create command, validate it with --dry-run, show the cost   (read only)
#   up        plan, ask, create, wait until MLflow answers, save its address
#   status    state, address, running time, cost so far, the stop and delete commands (read only)
#   ui        open the MLflow UI in your browser through a local proxy that adds the token
#   stop      stop the compute; the disk still bills until you delete
#   restart   start again after stop, and check that MLflow answers
#   down      delete the Devlab and its disk; asks you to type its name             (run it yourself)
#
# Settings (environment variables)
#   NEBIUS_PROFILE        required: your Nebius CLI profile (see `nebius profile list`)
#   NEBIUS_PROJECT_ID     required: project-... (see `nebius config get parent-id -p <profile>`)
#   MLFLOW_DEVLAB_NAME    default: mlflow-<your user name>
#   MLFLOW_DEVLAB_PLATFORM, MLFLOW_DEVLAB_PRESET, MLFLOW_DEVLAB_DISK
#                         default: cpu-e2, 2vcpu-8gb, 20Gi (must be a CPU platform)
#   MLFLOW_UI_PORT        default: 5056
#   MLFLOW_ENV_DIR        default: ~/.config/media-course (where your env file goes)
#   MLFLOW_DEVLAB_WAIT_S, MLFLOW_DEVLAB_POLL_S   how long `up` waits (1200 s), how often it checks (10 s)
#
# Your copy of the token and the MLflow address go to ~/.config/media-course/mlflow.env (mode 600).
# Use them with:  set -a; . ~/.config/media-course/mlflow.env; set +a
# No prices are written in this script: costs come from `nebius billing ... calculator estimate`.

set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MIN_CLI="0.12.277"
# Official MLflow image ghcr.io/mlflow/mlflow:v3.18.0-full, pinned by digest so it cannot change.
IMAGE="ghcr.io/mlflow/mlflow@sha256:a8459ca08b1e8a0dc287b4e226d4f2338f56052d7e2d333a4aa5891be0670919"
PLATFORM="${MLFLOW_DEVLAB_PLATFORM:-cpu-e2}"
PRESET="${MLFLOW_DEVLAB_PRESET:-2vcpu-8gb}"
DISK="${MLFLOW_DEVLAB_DISK:-20Gi}"
USER_SLUG="$(printf '%s' "${USER:-learner}" | tr '[:upper:]' '[:lower:]' | tr -c 'a-z0-9-' '-' | cut -c1-40)"
NAME="${MLFLOW_DEVLAB_NAME:-mlflow-${USER_SLUG%-}}"
SECRET="${NAME}-token"
ENV_DIR="${MLFLOW_ENV_DIR:-$HOME/.config/media-course}"
ENV_FILE="$ENV_DIR/mlflow.env"
STATE_FILE="$ENV_DIR/mlflow.state"
UI_PORT="${MLFLOW_UI_PORT:-5056}"
POLL_S="${MLFLOW_DEVLAB_POLL_S:-10}"
WAIT_S="${MLFLOW_DEVLAB_WAIT_S:-1200}"
YES=0

die() { echo "error: $*" >&2; exit 1; }
say() { printf '%s\n' "$*"; }
nb() { nebius "$@" -p "$PROFILE"; }

need_context() {
  PROFILE="${NEBIUS_PROFILE:-}"
  PROJECT="${NEBIUS_PROJECT_ID:-}"
  if [ -z "$PROFILE" ] || [ -z "$PROJECT" ]; then
    say "Set your profile and project first. Yours are probably:"
    say "  export NEBIUS_PROFILE=$(nebius profile current 2>/dev/null || echo '<profile>')"
    say "  export NEBIUS_PROJECT_ID=$(nebius config get parent-id 2>/dev/null || echo '<project-id>')"
    die "NEBIUS_PROFILE and NEBIUS_PROJECT_ID are required (this script never guesses them)"
  fi
}

version_ge() { # version_ge 0.12.305 0.12.277
  local IFS=. i a b
  read -r -a a <<<"$1"
  read -r -a b <<<"$2"
  for i in 0 1 2; do
    [ "${a[$i]:-0}" -gt "${b[$i]:-0}" ] && return 0
    [ "${a[$i]:-0}" -lt "${b[$i]:-0}" ] && return 1
  done
  return 0
}

has_tty() { (exec </dev/tty) 2>/dev/null; } # a terminal we can really read from

confirm() { # confirm "question"
  [ "$YES" = 1 ] && return 0
  has_tty || die "needs your confirmation; re-run in a terminal, or add --yes after reviewing"
  printf '%s [y/N] ' "$1" >/dev/tty
  local answer
  read -r answer </dev/tty
  case "$answer" in y | Y | yes | YES) return 0 ;; *) die "cancelled" ;; esac
}

human_only() { # agents (AI_AGENT set) must hand these steps to a person
  if [ -n "${AI_AGENT:-}" ]; then
    say "This step $1, so a person runs it, not an agent. Ask your user to run:"
    say "  bash $0 $2"
    exit 3
  fi
}

set_env() { # set_env KEY VALUE: update one line of the private env file
  mkdir -p "$ENV_DIR"
  chmod 700 "$ENV_DIR"
  local tmp
  tmp="$(umask 077 && mktemp "$ENV_DIR/.mlflow.env.XXXXXX")"
  [ -f "$ENV_FILE" ] && grep -v "^$1=" "$ENV_FILE" >"$tmp" || true
  printf '%s=%s\n' "$1" "$2" >>"$tmp"
  chmod 600 "$tmp"
  mv "$tmp" "$ENV_FILE"
}

env_value() { [ -f "$ENV_FILE" ] && sed -n "s/^$1=//p" "$ENV_FILE" | tail -1 || true; }

region() {
  local r
  r="$(nb iam v2 project get --id "$PROJECT" --format json 2>/dev/null | jq -r '.spec.region // empty')" || r=""
  [ -n "$r" ] || die "could not read the region of project $PROJECT"
  printf '%s\n' "$r"
}

check_catalog() {
  local platforms
  platforms="$(nb compute platform list --parent-id "$PROJECT" --format json --all)" ||
    die "could not read the platform catalog for $PROJECT"
  case "$PLATFORM" in cpu-*) ;; *) die "$PLATFORM is not a CPU platform; this Devlab is CPU only" ;; esac
  echo "$platforms" | jq -e --arg p "$PLATFORM" --arg s "$PRESET" \
    '.items[]? | select(.metadata.name == $p) | .spec.presets[]? | select(.name == $s)' >/dev/null ||
    die "preset $PRESET of platform $PLATFORM is not in this project's catalog"
}

lookup() { # prints "<id> <state>", or nothing when no Devlab has this name
  local out err
  err="$(mktemp)"
  if out="$(nb ai devlab get-by-name --parent-id "$PROJECT" --name "$NAME" --format json 2>"$err")"; then
    rm -f "$err"
    echo "$out" | jq -r '"\(.metadata.id) \(.status.state)"'
  elif grep -q NotFound "$err"; then
    rm -f "$err"
  else
    cat "$err" >&2
    rm -f "$err"
    die "could not look up Devlab $NAME (not creating anything after a failed lookup)"
  fi
}

endpoint() { nb ai devlab get --id "$1" --format json | jq -r '.status.public_endpoints[0] // empty'; }
state_of() { nb ai devlab get --id "$1" --format json | jq -r '.status.state'; }

secret_exists() { nb mysterybox secret get-by-name --parent-id "$PROJECT" --name "$SECRET" --format json >/dev/null 2>&1; }

health() { # health URL: HTTP status of /health with your token (never on the command line)
  local token
  token="$(env_value MLFLOW_TRACKING_TOKEN)"
  printf 'Authorization: Bearer %s\n' "$token" |
    curl -s -o /dev/null -w '%{http_code}' --max-time 15 -H @- "$1/health" || true
}

disk_gib() { printf '%s' "$DISK" | sed -E 's/[^0-9].*$//'; }

cost() { # sets HOURLY (running, compute + disk) and DAILY_STOPPED (disk only); empty if unknown
  local vm dk
  vm="$(nb billing v1alpha1 calculator estimate \
    --resource-spec-compute-instance-spec-parent-id "$PROJECT" \
    --resource-spec-compute-instance-spec-resources-platform "$PLATFORM" \
    --resource-spec-compute-instance-spec-resources-preset "$PRESET" \
    --format json 2>/dev/null | jq -r '.hourly_cost.general.total.cost // empty')" || vm=""
  dk="$(nb billing v1alpha1 calculator estimate \
    --resource-spec-compute-disk-spec-parent-id "$PROJECT" \
    --resource-spec-compute-disk-spec-type network_ssd \
    --resource-spec-compute-disk-spec-size-gibibytes "$(disk_gib)" \
    --format json 2>/dev/null | jq -r '.hourly_cost.general.total.cost // empty')" || dk=""
  HOURLY=""
  DAILY_STOPPED=""
  if [ -n "$vm" ] && [ -n "$dk" ]; then
    HOURLY="$(awk -v a="$vm" -v b="$dk" 'BEGIN { printf "%.4f", a + b }')"
    DAILY_STOPPED="$(awk -v b="$dk" 'BEGIN { printf "%.4f", b * 24 }')"
  fi
}

print_cost() {
  cost
  if [ -n "$HOURLY" ]; then
    say "Cost (list price, from the Nebius calculator): about \$$HOURLY per hour running,"
    say "  about \$$DAILY_STOPPED per day stopped (the disk). It only stops when you delete it."
  else
    say "Cost: the calculator did not answer. Running = compute price of $PLATFORM/$PRESET +"
    say "  $DISK SSD disk; stopped = disk only. Prices: https://nebius.com/prices"
  fi
}

create_cmd() { # fills the CREATE array; add --dry-run or --async at the call site
  local hosts
  hosts="port5000-*.tunnel.applications.$(region).nebius.cloud,localhost:*,127.0.0.1:*"
  CREATE=(nebius ai devlab create -p "$PROFILE" --parent-id "$PROJECT" --name "$NAME"
    --image "$IMAGE" --primary-route-port 5000 --container-port 5000/http
    --container-command mlflow
    --args "server --host 0.0.0.0 --port 5000 --backend-store-uri sqlite:////workspace/mlflow/mlflow.db --artifacts-destination /workspace/mlflow/artifacts --allowed-hosts $hosts"
    --workspace-path /workspace --platform "$PLATFORM" --preset "$PRESET" --disk-size "$DISK"
    --auth-token-secret "$SECRET")
}

print_cmd() { local a; for a in "$@"; do printf '%q ' "$a"; done; printf '\n'; }

wait_for() { # wait_for ID STATE [need-endpoint]
  local waited=0 s
  while [ "$waited" -le "$WAIT_S" ]; do
    s="$(state_of "$1")"
    case "$s" in
      "$2") if [ -z "${3:-}" ] || [ -n "$(endpoint "$1")" ]; then return 0; fi ;;
      ERROR | FAILED) die "Devlab $1 is $s. Inspect: nebius ai devlab logs $1 -p $PROFILE --tail 100" ;;
    esac
    sleep "$POLL_S"
    waited=$((waited + POLL_S))
  done
  die "Devlab $1 did not reach $2 within ${WAIT_S}s (now: $s). Inspect before doing anything else."
}

wait_healthy() {
  local waited=0 code=""
  while [ "$waited" -le 300 ]; do
    code="$(health "$1")"
    [ "$code" = 200 ] && return 0
    sleep "$POLL_S"
    waited=$((waited + POLL_S))
  done
  die "MLflow at $1 did not answer /health (last HTTP $code). Logs: nebius ai devlab logs <id> -p $PROFILE --tail 100"
}

mark_started() { printf 'id=%s\nstarted=%s\n' "$1" "$(date +%s)" >"$STATE_FILE"; }

after_start() { # after_start ID [reused]: wait, check MLflow, save its address, print how to use it
  wait_for "$1" RUNNING endpoint
  local url
  url="$(endpoint "$1")"
  wait_healthy "$url"
  set_env MLFLOW_TRACKING_URI "$url"
  [ -n "${2:-}" ] || mark_started "$1" # a reused Devlab keeps its unknown start time
  say "MLflow is up for $NAME. Address and token are in $ENV_FILE (mode 600)."
  say "  Use them:  set -a; . $ENV_FILE; set +a"
  say "  Browser:   bash $0 ui"
  print_cost
  say "  Stop:      bash $0 stop      Delete: bash $0 down"
}

cmd_check() {
  need_context
  local t v kind
  for t in nebius jq openssl curl; do command -v "$t" >/dev/null || die "$t is not installed"; done
  command -v python3 >/dev/null || say "note: python3 not found; the 'ui' command needs it"
  v="$(nebius version 2>/dev/null | grep -Eo '[0-9]+\.[0-9]+\.[0-9]+' | head -1)"
  [ -n "$v" ] || die "could not read the nebius CLI version: is it installed? https://docs.nebius.com/cli/install"
  version_ge "$v" "$MIN_CLI" || die "nebius CLI $v is older than $MIN_CLI; run: nebius update"
  nebius profile list 2>/dev/null | grep -Eq "^$PROFILE( |\$)" || die "profile $PROFILE not found"
  kind="$(nb iam whoami --format json 2>/dev/null | jq -r 'keys[0] // empty')" ||
    die "profile $PROFILE cannot reach the API (expired login?)"
  say "ok: nebius $v, profile $PROFILE ($kind), project $PROJECT in $(region)"
  if [ "$kind" = service_account_profile ]; then
    say "note: a service-account profile may lack permission to read secret values;"
    say "      'plan' will show it. A user profile avoids the problem."
  fi
  check_catalog
  say "ok: $PLATFORM/$PRESET is a CPU option in your catalog"
  say "Devlab name: $NAME   secret: $SECRET   your env file: $ENV_FILE"
}

cmd_secret() {
  human_only "creates a credential" secret
  need_context
  if secret_exists; then
    [ -n "$(env_value MLFLOW_TRACKING_TOKEN)" ] && { say "Secret $SECRET and your copy already exist."; return 0; }
    die "secret $SECRET exists but $ENV_FILE has no token. Delete the secret in the console, or set MLFLOW_DEVLAB_NAME to a new name"
  fi
  local token payload
  token="$(openssl rand -hex 32)"
  set_env MLFLOW_TRACKING_TOKEN "$token"
  # The token is on this one command line, so other users of this machine could see it in `ps`
  # while it runs. Run `secret` on your own laptop.
  payload="[{\"key\":\"AUTH_TOKEN\",\"string_value\":\"$token\"}]"
  if ! nb mysterybox secret create --parent-id "$PROJECT" --name "$SECRET" \
    --description "MLflow Devlab token (media course)" --secret-version-payload "$payload" >/dev/null; then
    set_env MLFLOW_TRACKING_TOKEN ""
    die "could not create secret $SECRET"
  fi
  say "Created secret $SECRET. Your copy of the token is in $ENV_FILE (mode 600); it was not printed."
}

cmd_plan() {
  need_context
  check_catalog
  local found err
  found="$(lookup)"
  [ -n "$found" ] && say "A Devlab named $NAME already exists (${found#* }); 'up' will reuse it, not create one."
  secret_exists || die "secret $SECRET not found; run 'bash $0 secret' first"
  create_cmd
  err="$(mktemp)"
  if ! "${CREATE[@]}" --dry-run >/dev/null 2>"$err"; then
    if grep -q PermissionDenied "$err"; then
      rm -f "$err"
      die "profile $PROFILE may not read secret $SECRET (PermissionDenied). Use a user profile, or grant it read access to secret values"
    fi
    cat "$err" >&2
    rm -f "$err"
    die "dry run failed; nothing was created"
  fi
  rm -f "$err"
  say "Dry run passed. The create command (nothing is created by 'plan'):"
  print_cmd "${CREATE[@]}" --async
  say "Size: $PLATFORM/$PRESET, $DISK disk, no public IP, no SSH key; access only through the managed HTTPS address with your token."
  print_cost
}

cmd_up() {
  need_context
  local found id state out
  found="$(lookup)"
  if [ -n "$found" ]; then
    id="${found% *}"
    state="${found#* }"
    case "$state" in
      RUNNING) say "Reusing $NAME ($id), already RUNNING."; after_start "$id" reused; return 0 ;;
      STOPPED) die "$NAME is STOPPED; start it with: bash $0 restart" ;;
      *) die "$NAME is $state; check with: bash $0 status" ;;
    esac
  fi
  [ -n "$(env_value MLFLOW_TRACKING_TOKEN)" ] || die "no token in $ENV_FILE; run 'bash $0 secret' first"
  cmd_plan
  confirm "Create $NAME now? It bills from creation until you delete it."
  create_cmd
  if ! out="$("${CREATE[@]}" --async 2>&1)"; then
    echo "$out" | grep -v -i token >&2 || true
    case "$out" in
      *RESOURCE_EXHAUSTED* | *uota*) say "Quota: ask for more in the console, or free resources." ;;
      *"not enough resources"* | *apacity*) say "Not enough capacity right now: try later or another preset." ;;
    esac
    found="$(lookup)"
    [ -n "$found" ] && say "A Devlab $NAME exists anyway (${found#* }): inspect with 'bash $0 status' before trying again."
    die "create failed; not retrying"
  fi
  id="$(echo "$out" | grep -Eo 'devlab-[a-z0-9]+' | head -1)"
  [ -n "$id" ] || id="$(lookup | cut -d' ' -f1)"
  [ -n "$id" ] || die "create returned no Devlab ID; inspect with 'bash $0 status' before trying again"
  say "Creating $id. The first start takes about 8 minutes (most of it the image download)."
  after_start "$id"
}

cmd_status() {
  need_context
  local found id state url started now hours spent
  found="$(lookup)"
  [ -n "$found" ] || { say "No Devlab named $NAME in $PROJECT."; return 0; }
  id="${found% *}"
  state="${found#* }"
  url="$(endpoint "$id")"
  say "$NAME ($id): $state${url:+, $url}"
  cost
  if [ "$state" = RUNNING ]; then
    started=""
    [ -f "$STATE_FILE" ] && grep -q "^id=$id$" "$STATE_FILE" && started="$(sed -n 's/^started=//p' "$STATE_FILE")"
    if [ -n "$started" ]; then
      now="$(date +%s)"
      hours="$(awk -v s="$started" -v n="$now" 'BEGIN { printf "%.1f", (n - s) / 3600 }')"
      spent="${HOURLY:+$(awk -v h="$hours" -v r="$HOURLY" 'BEGIN { printf "%.2f", h * r }')}"
      say "Running for $hours h since this script last started it${spent:+, about \$$spent so far}."
      awk -v h="$hours" 'BEGIN { exit !(h > 8) }' && say "WARNING: running more than 8 hours. Stop it when you are not using it."
    else
      say "Running time unknown: it was not started by this script on this machine."
    fi
    [ -n "$url" ] && say "MLflow /health: HTTP $(health "$url")"
  fi
  [ -n "$HOURLY" ] && say "Cost: about \$$HOURLY per hour running, about \$$DAILY_STOPPED per day stopped."
  say "Stop:   bash $0 stop"
  say "Delete: bash $0 down   (deletes the traces stored in it)"
}

cmd_ui() {
  local url
  url="$(env_value MLFLOW_TRACKING_URI)"
  [ -n "$url" ] || die "no MLFLOW_TRACKING_URI in $ENV_FILE; run 'bash $0 up' first"
  command -v python3 >/dev/null || die "the ui command needs python3"
  MLFLOW_ENV_FILE="$ENV_FILE" exec python3 "$HERE/ui_proxy.py" "$url" "$UI_PORT"
}

cmd_stop() {
  need_context
  local found id
  found="$(lookup)"
  [ -n "$found" ] || die "no Devlab named $NAME"
  id="${found% *}"
  [ "${found#* }" = RUNNING ] || die "$NAME is ${found#* }, not RUNNING"
  cost
  say "Stopping $NAME ($id). Traces in /workspace are kept.${DAILY_STOPPED:+ The disk still bills about \$$DAILY_STOPPED per day.}"
  confirm "Stop $NAME now?"
  nb ai devlab stop --id "$id" --async >/dev/null
  wait_for "$id" STOPPED
  rm -f "$STATE_FILE"
  say "$NAME is STOPPED. Start again: bash $0 restart   Delete: bash $0 down"
}

cmd_restart() {
  need_context
  local found id
  found="$(lookup)"
  [ -n "$found" ] || die "no Devlab named $NAME; create one with: bash $0 up"
  id="${found% *}"
  cost
  say "Restarting $NAME ($id): ${found#* } now.${HOURLY:+ It bills about \$$HOURLY per hour while running.}"
  confirm "Restart $NAME now?"
  nb ai devlab restart --id "$id" --async >/dev/null
  after_start "$id"
}

cmd_down() {
  human_only "deletes the Devlab and every trace stored in it" down
  need_context
  local found id typed secret_id
  found="$(lookup)"
  [ -n "$found" ] || { say "No Devlab named $NAME; nothing to delete."; return 0; }
  id="${found% *}"
  say "Deleting $NAME ($id) removes its disk: the MLflow database and every trace and attachment in it."
  say "Export anything you need first. This cannot be undone."
  printf 'Type the Devlab name (%s) to delete it: ' "$NAME"
  if has_tty; then read -r typed </dev/tty; else read -r typed; fi
  [ "$typed" = "$NAME" ] || die "name did not match; nothing deleted"
  nb ai devlab delete --id "$id" >/dev/null
  rm -f "$STATE_FILE"
  say "Deleted $NAME."
  secret_id="$(nb mysterybox secret get-by-name --parent-id "$PROJECT" --name "$SECRET" --format json 2>/dev/null | jq -r '.metadata.id // empty')" || true
  [ -n "$secret_id" ] && say "The token secret remains. Remove it with: nebius mysterybox secret delete --id $secret_id -p $PROFILE"
  say "Your env file remains too: rm $ENV_FILE"
}

main() {
  local cmd="${1:-}"
  shift || true
  while [ $# -gt 0 ]; do
    case "$1" in
      --yes) YES=1 ;;
      *) die "unknown option $1" ;;
    esac
    shift
  done
  case "$cmd" in
    check) cmd_check ;;
    secret) cmd_secret ;;
    plan) cmd_plan ;;
    up) cmd_up ;;
    status) cmd_status ;;
    ui) cmd_ui ;;
    stop) cmd_stop ;;
    restart) cmd_restart ;;
    down) cmd_down ;;
    *) sed -n '2,/^set -euo/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//'; [ -z "$cmd" ] || exit 2 ;;
  esac
}

main "$@"
