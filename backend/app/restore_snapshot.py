"""Restore the last known-good snapshot after a bad pull.

`refresh_flex` keeps the previous good snapshot as <name>.bak.json whenever it
overwrites one. If a pull ever lands empty/wrong data anyway, put the good one
back:

    python -m app.restore_snapshot            # restore the wheel snapshot
    python -m app.restore_snapshot --intraday # restore the intraday snapshot
    python -m app.restore_snapshot --show     # just compare the two files

Positions are re-pulled fresh every refresh, so restoring only bridges the gap
until IBKR serves a properly settled statement again — the trade blotter
(ibkr_trades.json) accumulates separately and is never affected.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

_DATA = Path(__file__).resolve().parent.parent / "data"


def _describe(path: Path) -> str:
    if not path.exists():
        return "(不存在)"
    try:
        d = json.loads(path.read_text())
    except (json.JSONDecodeError, OSError) as exc:
        return f"(无法读取: {exc})"
    nav = (d.get("summary") or {}).get("net_liquidation") or 0
    return (f"结算日 {d.get('captured_at', '?')} · {len(d.get('positions', []))} 持仓 "
            f"· NLV ${float(nav):,.0f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--intraday", action="store_true", help="操作日内子账户快照")
    ap.add_argument("--show", action="store_true", help="只对比,不恢复")
    args = ap.parse_args()

    name = "intraday_snapshot" if args.intraday else "ibkr_snapshot"
    cur, bak = _DATA / f"{name}.json", _DATA / f"{name}.bak.json"

    print(f"当前 {cur.name}: {_describe(cur)}")
    print(f"备份 {bak.name}: {_describe(bak)}")

    if args.show:
        return
    if not bak.exists():
        raise SystemExit("没有备份可恢复(备份在下一次成功刷新覆盖旧快照时才会生成)。")

    cur.write_text(bak.read_text())
    print(f"✅ 已恢复 {cur.name} ← {bak.name}")
    print("   重启服务生效: sudo launchctl kickstart -k system/com.wheeldeck.serve")


if __name__ == "__main__":
    main()
