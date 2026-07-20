import type { LedgerRow } from "../types";

export default function Ledger({ ledger }: { ledger: LedgerRow[] }) {
  const total = ledger.reduce((sum, l) => {
    const n = Number(l.prem.replace(/[+$,]/g, "")) * (l.prem.startsWith("-") ? -1 : 1);
    return sum + (Number.isFinite(n) ? n : 0);
  }, 0);

  return (
    <div style={{ padding: "16px 18px", borderTop: "1px solid var(--line)" }}>
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: 8 }}>
        <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          已实现权利金 · 按标的
        </span>
        <span className="mono" style={{ fontSize: 11, fontWeight: 600, color: total >= 0 ? "var(--green)" : "var(--red)" }}>
          {total >= 0 ? "+" : "-"}${Math.abs(total).toLocaleString("en-US")}
        </span>
      </div>
      <div className="mono" style={{ fontSize: 9, color: "var(--mute)", marginTop: 3 }}>
        含卖 PUT + 卖 CALL 已实现
      </div>

      <div style={{ marginTop: 12, maxHeight: 300, overflowY: "auto", display: "flex", flexDirection: "column", gap: 8 }}>
        {ledger.map((l, i) => (
          <div
            key={`${l.t}-${i}`}
            style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: 8 }}
          >
            <span style={{ display: "flex", alignItems: "baseline", gap: 6 }}>
              <span style={{ font: "700 12px 'Space Grotesk'" }}>{l.t}</span>
              <span className="mono" style={{ fontSize: 9, color: "var(--mute)" }}>{l.contract}</span>
            </span>
            <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: l.premColor }}>{l.prem}</span>
          </div>
        ))}
        {ledger.length === 0 && (
          <div className="mono" style={{ fontSize: 10.5, color: "var(--mute)" }}>暂无已实现权利金</div>
        )}
      </div>
    </div>
  );
}
