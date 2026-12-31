#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ../../handover-ai/scripts/ensure-venv.sh
ensure_venv "$PWD/.venv"
.venv/bin/python -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
.venv/bin/python -m pip install -r requirements.txt
exec .venv/bin/python ask.py "$@"
