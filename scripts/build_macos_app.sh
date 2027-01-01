#!/bin/sh
set -eu
ROOT="$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)"
PYTHON="${VOICEBRIDGE_PYTHON:-}"
if [ -z "$PYTHON" ]; then
  if command -v uv >/dev/null 2>&1; then
    PYTHON="$(uv python find 3.12 2>/dev/null || true)"
  fi
fi
if [ -z "$PYTHON" ]; then
  PYTHON="python3"
fi
cd "$ROOT/packaging/macos"
"$PYTHON" -m pip install py2app
"$PYTHON" setup_py2app.py py2app
echo "Built $ROOT/packaging/macos/dist/VoiceBridge.app"
