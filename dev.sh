#!/usr/bin/env bash
# Start backend (FastAPI :8000) and frontend (Vite :5173) together for local dev.
set -euo pipefail
cd "$(dirname "$0")"

cleanup() { kill 0 2>/dev/null || true; }
trap cleanup EXIT

(
  cd backend
  [ -d .venv ] || python3 -m venv .venv
  # shellcheck disable=SC1091
  source .venv/bin/activate
  pip install -q -r requirements.txt
  uvicorn app.main:app --reload --port 8000
) &

(
  cd frontend
  [ -d node_modules ] || npm install
  npm run dev
) &

wait
