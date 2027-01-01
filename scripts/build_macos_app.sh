#!/bin/sh
set -eu
ROOT="$(CDPATH='' cd -- "$(dirname "$0")/.." && pwd)"
PYTHON="${VOICEBRIDGE_PYTHON:-}"
if [ -z "$PYTHON" ]; then
  if [ -x "$HOME/.local/share/uv/python/cpython-3.12-macos-aarch64-none/bin/python3.12" ]; then
    PYTHON="$HOME/.local/share/uv/python/cpython-3.12-macos-aarch64-none/bin/python3.12"
  elif [ -x "$HOME/.local/share/uv/python/cpython-3.12-macos-x86_64-none/bin/python3.12" ]; then
    PYTHON="$HOME/.local/share/uv/python/cpython-3.12-macos-x86_64-none/bin/python3.12"
  elif [ -x /Library/Frameworks/Python.framework/Versions/3.12/bin/python3 ]; then
    PYTHON="/Library/Frameworks/Python.framework/Versions/3.12/bin/python3"
  else
    PYTHON="python3"
  fi
fi
BUILD_VENV="$ROOT/packaging/macos/.venv"
if [ ! -x "$BUILD_VENV/bin/python" ]; then
  if command -v uv >/dev/null 2>&1; then
    uv venv --python "$PYTHON" "$BUILD_VENV"
  else
    "$PYTHON" -m venv "$BUILD_VENV"
  fi
fi
if command -v uv >/dev/null 2>&1; then
  uv pip install --python "$BUILD_VENV/bin/python" py2app setuptools
  uv pip install --python "$BUILD_VENV/bin/python" -e "$ROOT/[macos]"
else
  "$BUILD_VENV/bin/python" -m pip install py2app setuptools
  "$BUILD_VENV/bin/python" -m pip install -e "$ROOT/[macos]"
fi
cd "$ROOT/packaging/macos"
"$BUILD_VENV/bin/python" setup_py2app.py py2app
echo "Built $ROOT/packaging/macos/dist/VoiceBridge.app"
