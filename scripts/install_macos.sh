#!/usr/bin/env bash
set -euo pipefail

REPO_URL="${VOICEBRIDGE_REPO_URL:-https://github.com/ReyanshDixit/voicebridge.git}"
INSTALL_DIR="${VOICEBRIDGE_HOME:-$HOME/voicebridge}"
VENV_DIR="$INSTALL_DIR/.venv"
BRANCH="${VOICEBRIDGE_BRANCH:-main}"

log() {
  printf '%s\n' "$*"
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1
}

clone_or_update() {
  if [ -d "$INSTALL_DIR/.git" ]; then
    log "Updating $INSTALL_DIR"
    git -C "$INSTALL_DIR" fetch origin "$BRANCH"
    if git -C "$INSTALL_DIR" show-ref --verify --quiet "refs/remotes/origin/$BRANCH"; then
      git -C "$INSTALL_DIR" checkout -B "$BRANCH" "origin/$BRANCH"
    elif git -C "$INSTALL_DIR" show-ref --verify --quiet "refs/heads/$BRANCH"; then
      git -C "$INSTALL_DIR" checkout "$BRANCH"
    else
      log "Branch $BRANCH is not available locally or on origin"
      exit 1
    fi
    git -C "$INSTALL_DIR" pull --ff-only origin "$BRANCH"
    return
  fi
  if [ -e "$INSTALL_DIR" ]; then
    log "Install directory exists but is not a git checkout: $INSTALL_DIR"
    exit 1
  fi
  log "Cloning VoiceBridge into $INSTALL_DIR"
  git clone --branch "$BRANCH" "$REPO_URL" "$INSTALL_DIR"
}

python_realpath() {
  "$1" -c 'import os, sys; print(os.path.realpath(sys.executable)); print(sys.prefix); print(getattr(sys, "base_prefix", sys.prefix))'
}

is_homebrew_python() {
  local candidate="$1"
  local details=""
  if [ ! -x "$candidate" ] && ! need_cmd "$candidate"; then
    return 1
  fi
  details="$(python_realpath "$candidate" 2>/dev/null || true)"
  case "$candidate $details" in
    *[Hh]omebrew*|*[Ll]inuxbrew*|*/Cellar/*|*/opt/homebrew/*)
      return 0
      ;;
  esac
  return 1
}

python_ok() {
  local candidate="$1"
  if [ ! -x "$candidate" ] && ! need_cmd "$candidate"; then
    return 1
  fi
  if is_homebrew_python "$candidate"; then
    return 1
  fi
  "$candidate" - <<'PY' >/dev/null 2>&1
import sys
if sys.version_info < (3, 12):
    raise SystemExit(1)
if sys.prefix != getattr(sys, "base_prefix", sys.prefix):
    raise SystemExit(1)
raise SystemExit(0)
PY
}

uv_managed_python() {
  local found=""
  if need_cmd uv; then
    found="$(uv python find --managed-python --no-project 3.12 2>/dev/null || true)"
  elif [ -x "$HOME/.local/bin/uv" ]; then
    found="$("$HOME/.local/bin/uv" python find --managed-python --no-project 3.12 2>/dev/null || true)"
  fi
  if [ -n "$found" ] && python_ok "$found"; then
    printf '%s\n' "$found"
    return 0
  fi
  return 1
}

find_python() {
  local candidate=""
  local candidates=(
    "$HOME/.local/share/uv/python/cpython-3.12-macos-aarch64-none/bin/python3.12"
    "$HOME/.local/share/uv/python/cpython-3.12-macos-x86_64-none/bin/python3.12"
    "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3"
    "$HOME/.local/bin/python3.12"
  )
  for candidate in "${candidates[@]}"; do
    if python_ok "$candidate"; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  if candidate="$(uv_managed_python)"; then
    case "$candidate" in
      */.venv/*|*/venv/*) ;;
      *)
        printf '%s\n' "$candidate"
        return 0
        ;;
    esac
  fi
  return 1
}

ensure_uv() {
  if need_cmd uv; then
    return 0
  fi
  if [ -x "$HOME/.local/bin/uv" ]; then
    export PATH="$HOME/.local/bin:$PATH"
    return 0
  fi
  log "Installing uv"
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
  need_cmd uv
}

create_venv() {
  local python_bin=""
  if python_bin="$(find_python)"; then
    log "Using Python $python_bin"
    if is_homebrew_python "$python_bin"; then
      log "Refusing Homebrew Python because its Tk build is unsafe on this macOS release."
      exit 1
    fi
    if [ ! -x "$VENV_DIR/bin/python" ]; then
      "$python_bin" -m venv "$VENV_DIR"
    fi
    return
  fi
  ensure_uv
  log "Using uv-managed Python 3.12"
  uv python install 3.12
  if ! python_bin="$(find_python)"; then
    log "Unable to locate a uv-managed or python.org Python 3.12 interpreter"
    exit 1
  fi
  if is_homebrew_python "$python_bin"; then
    log "Refusing Homebrew Python because its Tk build is unsafe on this macOS release."
    exit 1
  fi
  log "Using Python $python_bin"
  if [ ! -x "$VENV_DIR/bin/python" ]; then
    uv venv --python "$python_bin" "$VENV_DIR"
  fi
}

install_package() {
  if [ -x "$VENV_DIR/bin/python" ] && is_homebrew_python "$VENV_DIR/bin/python"; then
    log "Refusing Homebrew Python in $VENV_DIR"
    exit 1
  fi
  if command -v uv >/dev/null 2>&1; then
    uv pip install --python "$VENV_DIR/bin/python" -e "$INSTALL_DIR/[asr,whisper,translate,macos]"
    return
  fi
  "$VENV_DIR/bin/python" -m ensurepip --upgrade >/dev/null 2>&1 || true
  "$VENV_DIR/bin/python" -m pip install --upgrade pip
  "$VENV_DIR/bin/python" -m pip install -e "$INSTALL_DIR/[asr,whisper,translate,macos]"
}

download_models() {
  if [ "${VOICEBRIDGE_SKIP_MODELS:-0}" = "1" ]; then
    log "Skipping model download"
    return
  fi
  "$VENV_DIR/bin/voicebridge" download-models
}

print_permissions() {
  cat <<'EOF'
Grant these macOS permissions before speaking:
  1. System Settings > Privacy & Security > Microphone
  2. System Settings > Privacy & Security > Accessibility
  3. System Settings > Privacy & Security > Input Monitoring
Enable Terminal, Python, or VoiceBridge in each pane, then restart the app if macOS asks.
EOF
}

launch_app() {
  log "Starting VoiceBridge"
  exec "$VENV_DIR/bin/voicebridge" run
}

main() {
  if [ "$(uname -s)" != "Darwin" ]; then
    log "This installer is for macOS."
    exit 1
  fi
  clone_or_update
  create_venv
  install_package
  download_models
  print_permissions
  if [ "${VOICEBRIDGE_INSTALL_ONLY:-0}" = "1" ]; then
    log "Install complete. Launch with $VENV_DIR/bin/voicebridge run"
    "$VENV_DIR/bin/voicebridge" status
    return
  fi
  launch_app
}

main "$@"
