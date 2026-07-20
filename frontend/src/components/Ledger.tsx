import { useState } from "react";
import type { LedgerRow } from "../types";

const COLS = "74px 88px 120px 1fr 78px 96px 90px";

function Chip({ label, active, onClick }: { label: string; active: boolean; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      style={{
        font: "600 10px 'JetBrains Mono'",
        padding: "4px 10px",
        borderRadius: 6,
        cursor: "pointer",
        background: active ? "#12233a" : "#12181f",
        color: active ? "var(--blue)" : "var(--gray)",
        border: `1px solid ${active ? "#1c3a5a" : "var(--border)"}`,
      }}
    >
      {label}
    </button>
  );
}

export default function Ledger({ ledger }: { ledger: LedgerRow[] }) {
  const [ticker, setTicker] = useState("全部");
  const [act, setAct] = useState("全部");

  const tickers = ["全部", ...Array.from(new Set(ledger.map((l) => l.t)))];
  const actions = ["全部", ...Array.from(new Set(ledger.map((l) => l.type)))];
  const rows = ledger.filter(
    (l) => (ticker === "全部" || l.t === ticker) && (act === "全部" || l.type === act),
  );
  const last30 = rows.reduce((sum, l) => {
    const n = Number(l.prem.replace(/[+$,]/g, "")) * (l.prem.startsWith("-") ? -1 : 1);
    return sum + (Number.isFinite(n) ? n : 0);
  }, 0);

  return (
    <div style={{ borderTop: "1px solid var(--line)", padding: "16px 20px 20px" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12, flexWrap: "wrap", gap: 8 }}>
        <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          已实现权利金流水
        </span>
        <span className="mono" style={{ fontSize: 11, color: "var(--mute)" }}>
          当前筛选累计{" "}
          <span style={{ color: "var(--green)", fontWeight: 600 }}>
            {last30 >= 0 ? "+" : "-"}${Math.abs(last30).toLocaleString("en-US")}
          </span>
        </span>
      </div>

      <div style={{ display: "flex", flexWrap: "wrap", gap: 18, alignItems: "center", marginBottom: 14 }}>
        <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
          <span className="mono" style={{ fontSize: 9, color: "var(--dim)", letterSpacing: ".06em", textTransform: "uppercase" }}>
            标的
          </span>
          {tickers.map((t) => (
            <Chip key={t} label={t} active={ticker === t} onClick={() => setTicker(t)} />
          ))}
        </div>
        <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap" }}>
          <span className="mono" style={{ fontSize: 9, color: "var(--dim)", letterSpacing: ".06em", textTransform: "uppercase" }}>
            操作
          </span>
          {actions.map((a) => (
            <Chip key={a} label={a} active={act === a} onClick={() => setAct(a)} />
          ))}
        </div>
      </div>

      <div className="xscroll">
        <div style={{ minWidth: 646 }}>
          <div
            className="mono"
            style={{
              display: "grid",
              gridTemplateColumns: COLS,
              padding: "0 12px 8px",
              fontSize: 9,
              color: "var(--dim)",
              letterSpacing: ".04em",
              textTransform: "uppercase",
              borderBottom: "1px solid var(--line)",
            }}
          >
            <span>日期</span>
            <span>标的</span>
            <span>合约</span>
            <span>操作</span>
            <span style={{ textAlign: "right" }}>持有</span>
            <span style={{ textAlign: "right" }}>权利金</span>
            <span style={{ textAlign: "right" }}>年化</span>
          </div>

          {/* ~10 rows visible; scroll for the rest */}
          <div style={{ maxHeight: 340, overflowY: "auto" }}>
            {rows.map((l, i) => (
              <div
                key={`${l.date}-${l.t}-${i}`}
                style={{
                  display: "grid",
                  gridTemplateColumns: COLS,
                  padding: "10px 12px",
                  borderBottom: "1px solid var(--line-2)",
                  alignItems: "center",
                }}
              >
                <span className="mono" style={{ fontSize: 11, color: "var(--gray)" }}>{l.date}</span>
                <span style={{ font: "700 12px 'Space Grotesk'" }}>{l.t}</span>
                <span className="mono" style={{ fontSize: 11, color: l.kindColor }}>{l.contract}</span>
                <span className="mono" style={{ fontSize: 11, color: l.actColor }}>{l.act}</span>
                <span className="mono" style={{ fontSize: 11, textAlign: "right", color: "var(--gray)" }}>{l.held}</span>
                <span className="mono" style={{ fontSize: 12, textAlign: "right", fontWeight: 600, color: l.premColor }}>{l.prem}</span>
                <span className="mono" style={{ fontSize: 11, textAlign: "right", color: "var(--sub)" }}>{l.ann}</span>
              </div>
            ))}
            {rows.length === 0 && (
              <div className="mono" style={{ padding: "16px 12px", fontSize: 11, color: "var(--mute)" }}>
                无匹配记录
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
