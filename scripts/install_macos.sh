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
    git -C "$INSTALL_DIR" checkout "$BRANCH"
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

python_ok() {
  local candidate="$1"
  if [ ! -x "$candidate" ] && ! need_cmd "$candidate"; then
    return 1
  fi
  "$candidate" - <<'PY' >/dev/null 2>&1
import sys
raise SystemExit(0 if sys.version_info >= (3, 12) else 1)
PY
}

find_python() {
  local candidates=(
    "/Library/Frameworks/Python.framework/Versions/3.12/bin/python3"
    "/usr/local/bin/python3.12"
    "$HOME/.local/bin/python3.12"
  )
  local candidate
  for candidate in "${candidates[@]}"; do
    if python_ok "$candidate"; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  if need_cmd python3.12 && python_ok "$(command -v python3.12)"; then
    command -v python3.12
    return 0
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
    if [ ! -x "$VENV_DIR/bin/python" ]; then
      "$python_bin" -m venv "$VENV_DIR"
    fi
    return
  fi
  ensure_uv
  log "Using uv-managed Python 3.12"
  uv python install 3.12
  if [ ! -x "$VENV_DIR/bin/python" ]; then
    uv venv --python 3.12 "$VENV_DIR"
  fi
}

install_package() {
  "$VENV_DIR/bin/python" -m pip install --upgrade pip
  "$VENV_DIR/bin/python" -m pip install -e "$INSTALL_DIR/[asr,whisper,translate,macos]"
}

download_models() {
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
    return
  fi
  launch_app
}

main "$@"
