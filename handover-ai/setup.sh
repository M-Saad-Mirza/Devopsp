#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
root="$PWD"
source scripts/ensure-venv.sh
ensure_venv "$root/backend/.venv"
py="$root/backend/.venv/bin/python"
"$py" -m pip install --upgrade pip
"$py" -m pip install -r backend/requirements.txt
"$py" -m pip install torch==2.9.1 --index-url https://download.pytorch.org/whl/cpu
"$py" -m pip install -r backend/requirements-ai.txt
"$py" scripts/configure.py --sqlite
(cd frontend && npm ci && npm run build)
cd backend
case "${1:-}" in
  --demo) "$py" -m app.bootstrap --demo ;;
  --init-only) "$py" -m app.bootstrap --init-only ;;
  "") "$py" -m app.bootstrap ;;
  *) echo 'Usage: bash setup.sh [--demo|--init-only]' >&2; exit 1 ;;
esac
"$py" -m app.services.prepare_models --trained --embeddings --whisper
