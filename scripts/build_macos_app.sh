#!/bin/sh
set -eu
ROOT="$(CDPATH= cd -- "$(dirname "$0")/.." && pwd)"
cd "$ROOT/packaging/macos"
python3 -m pip install py2app
python3 setup_py2app.py py2app
echo "Built $ROOT/packaging/macos/dist/VoiceBridge.app"
