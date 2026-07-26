#!/usr/bin/env bash
# Install a macOS launchd job that keeps the dashboard server running at all
# times: starts on login, restarts if it crashes, survives terminal close.
# Serves UI + API on ONE port (default 8000) via FastAPI/uvicorn.
#
#   ./deploy/install-serve-daemon.sh           # build once, serve on :8000
#   PORT=9000 ./deploy/install-serve-daemon.sh # custom port
#   ./deploy/install-serve-daemon.sh --remove  # uninstall
#
# The frontend is built ONCE here at install time (not on every crash-restart).
# After you pull new code, re-run this script to rebuild + reload.
# Logs go to serve.log in the repo root.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="com.wheeldeck.serve"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

GUI="gui/$(id -u)"

if [ "${1:-}" = "--remove" ]; then
  launchctl bootout "$GUI/$LABEL" 2>/dev/null || launchctl unload "$PLIST" 2>/dev/null || true
  rm -f "$PLIST"
  echo "已卸载常驻服务。"
  exit 0
fi

PORT="${PORT:-8000}"

# 1) locate the backend python (prefer the venv you created)
PY="$REPO/backend/.venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "⚠ 未找到 backend/.venv/bin/python"
  echo "  请先建虚拟环境并装依赖:"
  echo "    cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi

# 2) build the frontend once (served as static files by FastAPI)
echo "== 构建前端(一次性)=="
( cd "$REPO/frontend" && { [ -d node_modules ] || npm install; } && npm run build ) \
  || { echo "⚠ 前端构建失败"; exit 1; }

# 3) write the launchd agent
mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>$PY</string>
    <string>-m</string>
    <string>uvicorn</string>
    <string>app.main:app</string>
    <string>--host</string>
    <string>0.0.0.0</string>
    <string>--port</string>
    <string>$PORT</string>
  </array>
  <key>WorkingDirectory</key><string>$REPO/backend</string>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$REPO/serve.log</string>
  <key>StandardErrorPath</key><string>$REPO/serve.log</string>
</dict>
</plist>
EOF

launchctl bootout "$GUI/$LABEL" 2>/dev/null || true
launchctl bootstrap "$GUI" "$PLIST" || launchctl load "$PLIST"
printf '✅ 已安装常驻服务 · http://0.0.0.0:%s\n   本机:   http://localhost:%s\n   Tailscale: http://<主机名>:%s\n   日志:   %s/serve.log\n   卸载:   ./deploy/install-serve-daemon.sh --remove\n' \
  "$PORT" "$PORT" "$PORT" "$REPO"
