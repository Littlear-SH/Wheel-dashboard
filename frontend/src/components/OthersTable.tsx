import type { Other } from "../types";

const COLS = "76px 96px 1fr 120px 110px";

// Non-wheel structures — verticals, index hedges, boxes, speculative longs.
// Shown so the account view is complete without pretending these are wheel trades.
export default function OthersTable({ others }: { others: Other[] }) {
  if (others.length === 0) return null;
  return (
    <div style={{ borderTop: "1px solid var(--line)", padding: "16px 20px 18px" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 12, flexWrap: "wrap" }}>
        <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          其他 / 对冲
        </span>
        <span className="mono" style={{ fontSize: 9.5, color: "var(--mute)", background: "#12181f", border: "1px solid var(--border)", padding: "2px 7px", borderRadius: 4 }}>
          价差 · 指数对冲 · 箱体 · 投机多头 · 非 Wheel 结构
        </span>
      </div>

      <div className="xscroll">
        <div style={{ minWidth: 500 }}>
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
            <span>标的</span>
            <span>类型</span>
            <span>腿</span>
            <span style={{ textAlign: "right" }}>市值</span>
            <span style={{ textAlign: "right" }}>未实现盈亏</span>
          </div>
          {others.map((o, i) => (
            <div
              key={`${o.t}-${i}`}
              style={{
                display: "grid",
                gridTemplateColumns: COLS,
                padding: "11px 12px",
                borderBottom: "1px solid var(--line-2)",
                alignItems: "center",
              }}
            >
              <span style={{ font: "700 13px 'Space Grotesk'" }}>{o.t}</span>
              <span
                className="mono"
                style={{
                  fontSize: 9,
                  fontWeight: 600,
                  color: "var(--gray)",
                  justifySelf: "start",
                  padding: "2px 7px",
                  borderRadius: 4,
                  background: "#12181f",
                  border: "1px solid var(--border)",
                }}
              >
                {o.label}
              </span>
              <span className="mono" style={{ fontSize: 10.5, color: "var(--gray)" }}>{o.detail}</span>
              <span className="mono" style={{ fontSize: 11, textAlign: "right", color: "var(--sub)" }}>{o.mv}</span>
              <span className="mono" style={{ fontSize: 11.5, fontWeight: 600, textAlign: "right", color: o.pnlColor }}>{o.pnl}</span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
