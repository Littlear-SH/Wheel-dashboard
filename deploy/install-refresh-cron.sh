#!/usr/bin/env bash
# Install a macOS launchd job that runs ./refresh.sh every weekday morning,
# so the dashboard stays current without you thinking about it.
#
#   ./deploy/install-refresh-cron.sh          # default 08:00
#   ./deploy/install-refresh-cron.sh 7 30      # 07:30
#   ./deploy/install-refresh-cron.sh --remove  # uninstall
#
# Flex reports are end-of-day, so a weekday-morning run captures the prior
# settled trading day. Output is appended to refresh.log in the repo root.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="com.wheeldeck.refresh"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

GUI="gui/$(id -u)"

if [ "${1:-}" = "--remove" ]; then
  launchctl bootout "$GUI/$LABEL" 2>/dev/null || launchctl unload "$PLIST" 2>/dev/null || true
  rm -f "$PLIST"
  echo "已卸载定时任务。"
  exit 0
fi

HOUR="${1:-8}"
MIN="${2:-0}"

mkdir -p "$HOME/Library/LaunchAgents"
{
  cat <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/bash</string>
    <string>-lc</string>
    <string>cd "$REPO" && ./refresh.sh</string>
  </array>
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
} > "$PLIST"

launchctl bootout "$GUI/$LABEL" 2>/dev/null || true
launchctl bootstrap "$GUI" "$PLIST" || launchctl load "$PLIST"
printf '✅ 已安装:工作日 %02d:%02d 自动运行 refresh.sh\n   日志:%s/refresh.log\n   卸载:./deploy/install-refresh-cron.sh --remove\n' "$HOUR" "$MIN" "$REPO"
