#!/usr/bin/env bash
# Keep the dashboard server running at all times on a headless always-on Mac.
# Installs a system LaunchDaemon (/Library/LaunchDaemons, boot volume) so it
# starts at BOOT without anyone logging in, restarts if it crashes, and works
# even when the home directory lives on an external volume (a per-user
# LaunchAgent there fails with "Input/output error" on modern macOS).
#
#   ./deploy/install-serve-daemon.sh           # build once, serve on :8000
#   PORT=9000 ./deploy/install-serve-daemon.sh # custom port
#   ./deploy/install-serve-daemon.sh --remove  # uninstall
#
# Needs sudo (writes to /Library/LaunchDaemons). Runs as the current user so it
# can read your data/.env on the external drive. Logs to serve.log in the repo.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="com.wheeldeck.serve"
PLIST="/Library/LaunchDaemons/$LABEL.plist"
RUN_USER="$(whoami)"

if [ "${1:-}" = "--remove" ]; then
  sudo launchctl bootout "system/$LABEL" 2>/dev/null || true
  sudo rm -f "$PLIST"
  # also clear any old user-domain agent from earlier attempts
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
  echo "已卸载常驻服务。"
  exit 0
fi

PORT="${PORT:-8000}"

PY="$REPO/backend/.venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "⚠ 未找到 backend/.venv/bin/python"
  echo "  请先: cd backend && python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi

echo "== 构建前端(一次性)=="
( cd "$REPO/frontend" && { [ -d node_modules ] || npm install; } && npm run build ) \
  || { echo "⚠ 前端构建失败"; exit 1; }

# clean up any stale user-domain agent from earlier (broken) attempts
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"

TMP="$(mktemp)"
cat > "$TMP" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>UserName</key><string>$RUN_USER</string>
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
  <key>EnvironmentVariables</key><dict><key>HOME</key><string>$HOME</string></dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$REPO/serve.log</string>
  <key>StandardErrorPath</key><string>$REPO/serve.log</string>
</dict>
</plist>
EOF

echo "== 安装系统服务(需要 sudo)=="
sudo cp "$TMP" "$PLIST"
sudo chown root:wheel "$PLIST"
sudo chmod 644 "$PLIST"
rm -f "$TMP"
sudo launchctl bootout "system/$LABEL" 2>/dev/null || true
sudo launchctl bootstrap system "$PLIST"

printf '✅ 已安装常驻服务(开机自启)· http://0.0.0.0:%s\n   本机:   http://localhost:%s\n   Tailscale: http://<主机名>:%s\n   日志:   %s/serve.log\n   卸载:   ./deploy/install-serve-daemon.sh --remove\n' \
  "$PORT" "$PORT" "$PORT" "$REPO"
