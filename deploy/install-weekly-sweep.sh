#!/usr/bin/env bash
# Install a system LaunchDaemon that, once a week, refreshes the data and then
# auto-records the high-water-mark profit sweep (½ of profit-above-baseline,
# rounded to 百位) and ratchets the intraday baseline up. Runs Saturday morning
# by default, after Friday's trades have settled into the Flex report. Uses a
# system daemon (boot volume) because the home dir is on an external volume.
#
#   ./deploy/install-weekly-sweep.sh            # default Saturday 08:00
#   ./deploy/install-weekly-sweep.sh 6 9 30     # weekday 6=Sat, 09:30
#   ./deploy/install-weekly-sweep.sh --remove   # uninstall
#
# Needs sudo. launchd weekday: 0/7=Sun, 1=Mon … 6=Sat. The actual cash transfer
# between IBKR accounts is still done by YOU in IBKR; this only records it so
# the dashboard baseline stays correct. Log: weekly_sweep.log.
set -euo pipefail

REPO="$(cd "$(dirname "$0")/.." && pwd)"
LABEL="com.wheeldeck.weeklysweep"
PLIST="/Library/LaunchDaemons/$LABEL.plist"
RUN_USER="$(whoami)"

if [ "${1:-}" = "--remove" ]; then
  sudo launchctl bootout "system/$LABEL" 2>/dev/null || true
  sudo rm -f "$PLIST"
  launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
  rm -f "$HOME/Library/LaunchAgents/$LABEL.plist"
  echo "已卸载每周归集任务。"
  exit 0
fi

WD="${1:-6}"      # 6 = Saturday
HOUR="${2:-8}"
MIN="${3:-0}"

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
    <string>/bin/bash</string>
    <string>-lc</string>
    <string>cd "$REPO" && ./refresh.sh && cd backend && .venv/bin/python -m app.weekly_sweep</string>
  </array>
  <key>EnvironmentVariables</key><dict><key>HOME</key><string>$HOME</string></dict>
  <key>StartCalendarInterval</key>
  <dict>
    <key>Weekday</key><integer>$WD</integer>
    <key>Hour</key><integer>$HOUR</integer>
    <key>Minute</key><integer>$MIN</integer>
  </dict>
  <key>StandardOutPath</key><string>$REPO/weekly_sweep.log</string>
  <key>StandardErrorPath</key><string>$REPO/weekly_sweep.log</string>
  <key>RunAtLoad</key><false/>
</dict>
</plist>
EOF

echo "== 安装每周归集(需要 sudo)=="
sudo cp "$TMP" "$PLIST"
sudo chown root:wheel "$PLIST"
sudo chmod 644 "$PLIST"
rm -f "$TMP"
sudo launchctl bootout "system/$LABEL" 2>/dev/null || true
sudo launchctl bootstrap system "$PLIST"
printf '✅ 已安装:每周(weekday %s)%02d:%02d 刷新数据并自动归集\n   日志:%s/weekly_sweep.log\n   卸载:./deploy/install-weekly-sweep.sh --remove\n' \
  "$WD" "$HOUR" "$MIN" "$REPO"
