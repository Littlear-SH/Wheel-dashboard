import type { Distribution, Equity, LedgerRow, PremAccum } from "../types";
import EquityCurve from "./EquityCurve";
import Ledger from "./Ledger";

interface Props {
  premAccum: PremAccum;
  distributions: Distribution[];
  equity: Equity;
  ledger: LedgerRow[];
}

export default function RightRail({ premAccum, distributions, equity, ledger }: Props) {
  return (
    <div style={{ display: "flex", flexDirection: "column" }}>
      {/* premium accumulation */}
      <div style={{ padding: "16px 18px", borderBottom: "1px solid var(--line)" }}>
        <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          权利金累计
        </span>
        <div style={{ marginTop: 12, display: "flex", alignItems: "baseline", gap: 8 }}>
          <span className="mono" style={{ fontSize: 24, fontWeight: 600, color: "var(--green)" }}>
            {premAccum.headline}
          </span>
          <span className="mono" style={{ fontSize: 10, color: "var(--mute)" }}>
            {premAccum.headlineLabel}
          </span>
        </div>
        {premAccum.bars.length > 0 && (
          <div style={{ marginTop: 10, display: "flex", gap: 2, height: 34, alignItems: "flex-end" }}>
            {premAccum.bars.map((b, i) => (
              <div key={i} style={{ flex: 1, borderRadius: "2px 2px 0 0", background: b.color, height: b.h }} />
            ))}
          </div>
        )}
        <div className="mono" style={{ marginTop: 8, fontSize: 10, color: "var(--mute)" }}>
          {premAccum.note}
        </div>
      </div>

      {/* equity curves (net value + premium) — under 权利金累计 */}
      <EquityCurve equity={equity} />

      {/* position distribution charts */}
      {distributions.map((d) => (
        <div key={d.title} style={{ padding: "16px 18px", borderTop: "1px solid var(--line)" }}>
          <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
            {d.title}
          </span>
          <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 9 }}>
            {d.bars.map((b) => (
              <div key={b.label}>
                <div
                  className="mono"
                  style={{ display: "flex", justifyContent: "space-between", fontSize: 9.5, color: "var(--gray)", marginBottom: 3 }}
                >
                  <span style={{ color: "var(--sub)" }}>{b.label}</span>
                  <span>
                    {b.value} <span style={{ color: "var(--mute)" }}>· {b.pct}</span>
                  </span>
                </div>
                <div style={{ height: 5, borderRadius: 3, background: "var(--line-2)", overflow: "hidden" }}>
                  <div style={{ height: "100%", width: b.w, background: b.color, borderRadius: 3 }} />
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}

      {/* realized premium by symbol — moved under the distribution charts */}
      <Ledger ledger={ledger} />
    </div>
  );
}
