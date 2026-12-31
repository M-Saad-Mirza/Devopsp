#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/backend"
[[ -f .env && -f ../frontend/dist/index.html ]] || { echo 'Run bash handover-ai/setup.sh first.' >&2; exit 1; }
.venv/bin/python -m pip --version >/dev/null || { echo 'Run setup.sh to repair the virtual environment.' >&2; exit 1; }
exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port "${PORT:-8000}" --workers 1
