import type { Holding } from "../types";

const COLS = "86px 78px 214px 96px 1fr 96px";

export default function CostBasisTable({ holdings }: { holdings: Holding[] }) {
  return (
    <div style={{ borderTop: "1px solid var(--line)", padding: "16px 20px 18px" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12, flexWrap: "wrap", gap: 8 }}>
        <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          成本基础追踪{" "}
          <span className="mono" style={{ fontSize: 10, color: "var(--dim)", fontWeight: 400 }}>
            · 被指派持股 · CC 收租下移成本
          </span>
        </span>
        <span className="mono" style={{ fontSize: 10, color: "var(--mute)" }}>
          有效成本 = 原始成本 − 累计收租/股
        </span>
      </div>

      <div className="xscroll">
        <div style={{ minWidth: 670 }}>
          <div
            className="mono"
            style={{
              display: "grid",
              gridTemplateColumns: COLS,
              padding: "0 12px 8px",
              fontSize: 9,
              color: "var(--dim)",
              textTransform: "uppercase",
              borderBottom: "1px solid var(--line)",
            }}
          >
            <span>标的</span>
            <span>持股</span>
            <span>原始 → 有效成本</span>
            <span>累计收租</span>
            <span>回本进度</span>
            <span style={{ textAlign: "center" }}>状态</span>
          </div>

          {holdings.map((h) => (
            <div
              key={h.t}
              style={{
                display: "grid",
                gridTemplateColumns: COLS,
                padding: "13px 12px",
                borderBottom: "1px solid var(--line-2)",
                alignItems: "center",
              }}
            >
              <span style={{ font: "700 14px 'Space Grotesk'" }}>{h.t}</span>
              <span className="mono" style={{ fontSize: 11, color: "var(--gray)" }}>{h.sh}</span>
              <div className="mono" style={{ fontSize: 11, color: "var(--gray)" }}>
                {h.origText} <span style={{ color: "var(--dim)" }}>→</span>{" "}
                <span style={{ color: "var(--green)", fontWeight: 600 }}>{h.effText}</span>{" "}
                <span style={{ color: "var(--mute)", fontSize: 9.5 }}>{h.perShText}</span>
              </div>
              <span className="mono" style={{ fontSize: 11, color: "var(--green)" }}>{h.collectedText}</span>
              <div style={{ paddingRight: 24 }}>
                <div style={{ height: 8, borderRadius: 4, background: "var(--line-2)", overflow: "hidden" }}>
                  <div style={{ height: "100%", width: h.barW, background: h.barColor, borderRadius: 4 }} />
                </div>
                <div className="mono" style={{ fontSize: 9, color: "var(--mute)", marginTop: 4 }}>
                  {h.barLabel} · 现价 {h.lastText} · {h.beText}
                </div>
              </div>
              <div style={{ display: "flex", justifyContent: "center" }}>
                <span
                  className="mono"
                  style={{
                    fontSize: 9.5,
                    fontWeight: 600,
                    padding: "5px 10px",
                    borderRadius: 6,
                    background: h.statusBg,
                    color: h.statusTx,
                    border: `1px solid ${h.statusBd}`,
                  }}
                >
                  {h.statusL}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
