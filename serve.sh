#!/usr/bin/env bash
# Production single-port server: build the frontend and serve the whole app
# (UI + API) from FastAPI on ONE port, reachable over your LAN / Tailscale /
# a cloud box. For local dev with hot-reload use ./dev.sh instead.
#
#   ./serve.sh                 # build + serve on :8000
#   PORT=9000 ./serve.sh       # custom port
#
# Access from another device on your Tailscale/LAN:  http://<this-host-ip>:PORT
# If exposed publicly, set WHEELDECK_ACCESS_TOKEN in backend/.env first.
set -uo pipefail
cd "$(dirname "$0")"

echo "== 构建前端 =="
( cd frontend && [ -d node_modules ] || npm install; npm run build ) \
  || { echo "⚠ 前端构建失败"; exit 1; }

cd backend
PY=".venv/bin/python"; [ -x "$PY" ] || PY="python3"
PORT="${PORT:-8000}"
echo "== 服务启动 · http://0.0.0.0:$PORT (Ctrl-C 停止) =="
echo "   本机: http://localhost:$PORT"
exec "$PY" -m uvicorn app.main:app --host 0.0.0.0 --port "$PORT"
