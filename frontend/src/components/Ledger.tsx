import type { LedgerRow } from "../types";

const COLS = "1fr 90px 130px";

export default function Ledger({ ledger }: { ledger: LedgerRow[] }) {
  const total = ledger.reduce((sum, l) => {
    const n = Number(l.prem.replace(/[+$,]/g, "")) * (l.prem.startsWith("-") ? -1 : 1);
    return sum + (Number.isFinite(n) ? n : 0);
  }, 0);

  return (
    <div style={{ borderTop: "1px solid var(--line)", padding: "16px 20px 20px" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12, flexWrap: "wrap", gap: 8 }}>
        <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          已实现权利金 · 按标的
        </span>
        <span className="mono" style={{ fontSize: 11, color: "var(--mute)" }}>
          合计{" "}
          <span style={{ color: total >= 0 ? "var(--green)" : "var(--red)", fontWeight: 600 }}>
            {total >= 0 ? "+" : "-"}${Math.abs(total).toLocaleString("en-US")}
          </span>
        </span>
      </div>

      <div className="xscroll">
        <div style={{ minWidth: 320 }}>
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
            <span style={{ textAlign: "right" }}>笔数</span>
            <span style={{ textAlign: "right" }}>权利金收取</span>
          </div>

          <div style={{ maxHeight: 340, overflowY: "auto" }}>
            {ledger.map((l, i) => (
              <div
                key={`${l.t}-${i}`}
                style={{
                  display: "grid",
                  gridTemplateColumns: COLS,
                  padding: "11px 12px",
                  borderBottom: "1px solid var(--line-2)",
                  alignItems: "center",
                }}
              >
                <span style={{ font: "700 13px 'Space Grotesk'" }}>{l.t}</span>
                <span className="mono" style={{ fontSize: 11, textAlign: "right", color: "var(--gray)" }}>{l.contract}</span>
                <span className="mono" style={{ fontSize: 13, textAlign: "right", fontWeight: 600, color: l.premColor }}>{l.prem}</span>
              </div>
            ))}
            {ledger.length === 0 && (
              <div className="mono" style={{ padding: "16px 12px", fontSize: 11, color: "var(--mute)" }}>
                暂无已实现权利金
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
