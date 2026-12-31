#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
  for exe in python3.12 python3.11 python3.13 python3; do
    if command -v "$exe" >/dev/null && "$exe" -c 'import sys; assert (3,11) <= sys.version_info[:2] <= (3,13)' 2>/dev/null; then
      "$exe" -m venv .venv
      break
    fi
  done
fi
[[ -x .venv/bin/python ]] || { echo 'Install Python 3.12 with venv support.'; exit 1; }
.venv/bin/python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
.venv/bin/python -m pip install -r requirements.txt
exec .venv/bin/python ask.py "$@"
