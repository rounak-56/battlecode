#!/usr/bin/env bash
# Ship the arena lab to a Google Colab VM and drive it from this machine.
#
#   ./to_colab.sh push            package + upload + unpack on the VM
#   ./to_colab.sh serve           start the dashboard on the VM, print browser URL
#   ./to_colab.sh bench           32-match timing check on the VM
#   ./to_colab.sh run [MATCHES]   headless tournament (omit MATCHES for the default schedule)
#   ./to_colab.sh pull            download the latest run into ./colab_results
#   ./to_colab.sh status          is the dashboard alive, and which build
#   ./to_colab.sh logs            tail the dashboard log
#   ./to_colab.sh stop            stop the Colab session (releases the VM)
#
# Overrides: COLAB_SESSION, COLAB_PORT, REMOTE_DIR, JOBS.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
COLAB_BIN="${COLAB_BIN:-$(command -v colab || echo "$HOME/dark/.venv/bin/colab")}"
SESSION="${COLAB_SESSION:-deadlock-lab}"
REMOTE="${REMOTE_DIR:-/content/deadlock_lab}"
PORT="${COLAB_PORT:-8765}"
JOBS="${JOBS:-}"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

say() { printf '\033[1m[colab]\033[0m %s\n' "$*"; }

# on_vm(action, timeout, extra env assignments)
on_vm() {
  local action="$1" timeout="$2"; shift 2
  local args=(-s "$SESSION" -f "$HERE/colab/on_vm.py" --timeout "$timeout"
              --env "DEADLOCK_ACTION=$action" --env "REMOTE_DIR=$REMOTE"
              --env "COLAB_PORT=$PORT")
  local kv
  for kv in "$@"; do args+=(--env "$kv"); done
  "$COLAB_BIN" exec "${args[@]}" 2>&1 | grep -v -e '^\[colab\]' -e '^[[:space:]]*$' || true
}

ensure_session() {
  "$COLAB_BIN" sessions 2>/dev/null | grep -q "\[$SESSION\]" && return 0
  say "creating session '$SESSION'"
  "$COLAB_BIN" new -s "$SESSION" >/dev/null
  say "session ready"
}

push() {
  local tar="$WORK/lab.tar"
  tar -cf "$tar" -C "$HERE" --exclude='__pycache__' --exclude='.ipynb_checkpoints' arena_lab
  say "packed $(du -h "$tar" | cut -f1)"
  ensure_session
  # The VM's contents API will not create parent directories, so the tar lands flat.
  "$COLAB_BIN" upload "$tar" /content/lab.tar -s "$SESSION"
  on_vm unpack 300 UPLOAD_TAR=/content/lab.tar
}

serve() {
  ensure_session
  on_vm serve 240
  say "open in a browser:"
  "$COLAB_BIN" url -s "$SESSION" 2>/dev/null | tail -1
}

run() {
  local matches="${1:-}"
  ensure_session
  say "running the tournament on the VM"
  local envs=()
  [ -n "$matches" ] && envs+=(MATCHES="$matches")
  [ -n "$JOBS" ] && envs+=(JOBS="$JOBS")
  on_vm run "${TIMEOUT:-3600}" "${envs[@]}"
}

pull() {
  on_vm pull 300
  ensure_session
  "$COLAB_BIN" download -s "$SESSION" /content/pull.tar "$WORK/pull.tar" >/dev/null
  rm -rf "$HERE/colab_results/latest"
  mkdir -p "$HERE/colab_results"
  tar -xzf "$WORK/pull.tar" -C "$HERE/colab_results"
  mv -f "$HERE/colab_results/run" "$HERE/colab_results/latest"
  say "saved to $HERE/colab_results/latest"
}

case "${1:-}" in
  push) push ;;
  serve) serve ;;
  bench) run 32 ;;
  run) shift; run "${1:-}" ;;
  pull) pull ;;
  status) on_vm status 120 ;;
  logs) on_vm logs 120 ;;
  stop) "$COLAB_BIN" stop -s "$SESSION" && say "session stopped" ;;
  *) grep '^# ' "$0" | sed 's/^# //' | head -12; exit 1 ;;
esac
