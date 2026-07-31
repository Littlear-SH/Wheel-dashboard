#!/usr/bin/env bash
# One-command daily data refresh — no gateway, no 2FA, cron-friendly.
#   1) IBKR Flex  → positions / trades / cost basis / margin / cash
#   2) Yahoo      → greeks spot + implied vol (Δ / Θ)
#   3) record the day's equity point so the equity curve grows
#
# Put your Flex creds in backend/.env (FLEX_TOKEN, FLEX_QUERY_ID); see
# backend/.env.example. Then just run ./refresh.sh (or cron it).
set -uo pipefail
cd "$(dirname "$0")/backend"

PY=".venv/bin/python"
[ -x "$PY" ] || PY="python3"

# load creds/config from backend/.env (only KEY=VALUE lines; never executes)
if [ -f .env ]; then
  while IFS= read -r _line || [ -n "$_line" ]; do
    case "$_line" in
      '' | '#'*) ;;          # skip blanks / comments
      *=*) export "$_line" ;; # KEY=VALUE
    esac
  done < .env
fi

fail=0

echo "== 1/3 Flex · 持仓 / 成交 / 成本 / 保证金 / 现金 =="
if [ -n "${FLEX_TOKEN:-}" ] && [ -n "${FLEX_QUERY_ID:-}" ]; then
  "$PY" -m app.refresh_flex || { echo "  ⚠ Flex(主账户)拉取失败"; fail=$((fail + 1)); }
else
  echo "  跳过:未设置 FLEX_TOKEN / FLEX_QUERY_ID(见 backend/.env.example)"
fi
# Nothing extra to do here for either multi-account setup: refresh_flex handles
# BOTH internally — two-query mode (FLEX_QUERY_ID_INTRADAY set: each account has
# its own query) and split mode (one query covering both, partitioned by
# FLEX_ACCOUNT_INTRADAY). Only an explicit `--intraday` one-off needs a second
# invocation, which you can run by hand.

echo "== 2/3 Yahoo · Greeks 现价 + IV =="
"$PY" -m app.refresh_market --yahoo || {
  echo "  ⚠ Yahoo 行情拉取失败(需先 pip install yfinance)"
  fail=$((fail + 1))
}

echo "== 3/3 记录当日权益点(权益曲线自动生长) =="
"$PY" -m app.record_equity || { echo "  ⚠ 权益点记录失败"; fail=$((fail + 1)); }

# threshold alerts (macOS notifications) — only fires on material changes,
# and never fails the refresh
echo "== 阈值提醒 =="
"$PY" -m app.notify || echo "  (提醒步骤失败,忽略)"

echo "---------------------------------------------"
if [ "$fail" -eq 0 ]; then
  echo "✅ 刷新完成 · 打开/刷新 http://localhost:5173 查看最新面板"
else
  echo "⚠ 完成但有 $fail 步失败(见上方日志)"
fi
[ "$fail" -eq 0 ]
