#!/bin/sh
set -eu
pyinstaller --onefile --name voicebridge src/voicebridge/__main__.py
