#!/usr/bin/env bash
# Install a system LaunchDaemon that runs ./refresh.sh every weekday morning,
# so the dashboard stays current without you thinking about it. Uses a system
# daemon (boot volume) rather than a user LaunchAgent because the home dir is on
# an external volume (a LaunchAgent there fails with "Input/output error").
#
#   ./deploy/install-refresh-cron.sh          # default 08:00
#   ./deploy/install-refresh-cron.sh 6 0      # 06:00
#   ./deploy/install-refresh-cron.sh --remove # uninstall
#
# Needs sudo. Flex reports are end-of-day, so a weekday-morning run captures the
# prior settled trading day. Runs as the current user. Log: refresh.log.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="com.wheeldeck.refresh"
PLIST="/Library/LaunchDaemons/$LABEL.plist"
RUN_USER="$(whoami)"

if [ "${1:-}" = "--remove" ]; then
  sudo launchctl bootout "system/$LABEL" 2>/dev/null || true
  sudo rm -f "$PLIST"
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
  echo "已卸载定时任务。"
  exit 0
fi

HOUR="${1:-8}"
MIN="${2:-0}"

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"

TMP="$(mktemp)"
{
  cat <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>UserName</key><string>$RUN_USER</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>-lc</string>
    <string>cd "$REPO" && ./refresh.sh</string>
  </array>
  <key>EnvironmentVariables</key><dict><key>HOME</key><string>$HOME</string></dict>
  <key>StartCalendarInterval</key>
  <array>
EOF
  for wd in 1 2 3 4 5; do
    printf '    <dict><key>Weekday</key><integer>%s</integer><key>Hour</key><integer>%s</integer><key>Minute</key><integer>%s</integer></dict>\n' "$wd" "$HOUR" "$MIN"
  done
  cat <<EOF
  </array>
  <key>StandardOutPath</key><string>$REPO/refresh.log</string>
  <key>StandardErrorPath</key><string>$REPO/refresh.log</string>
  <key>RunAtLoad</key><false/>
</dict>
</plist>
EOF
} > "$TMP"

echo "== 安装每日刷新(需要 sudo)=="
sudo cp "$TMP" "$PLIST"
sudo chown root:wheel "$PLIST"
sudo chmod 644 "$PLIST"
rm -f "$TMP"
sudo launchctl bootout "system/$LABEL" 2>/dev/null || true
sudo launchctl bootstrap system "$PLIST"
printf '✅ 已安装:工作日 %02d:%02d 自动运行 refresh.sh\n   日志:%s/refresh.log\n   卸载:./deploy/install-refresh-cron.sh --remove\n' "$HOUR" "$MIN" "$REPO"
