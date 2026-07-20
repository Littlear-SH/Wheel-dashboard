import type { Equity } from "../types";

export default function EquityCurve({ equity }: { equity: Equity }) {
  const empty = equity.months.length < 2;
  return (
    <div style={{ borderTop: "1px solid var(--line)", padding: "16px 20px" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 12, flexWrap: "wrap", gap: 8 }}>
        <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          权益曲线{" "}
          <span className="mono" style={{ fontSize: 10, color: "var(--dim)", fontWeight: 400 }}>
            {empty ? "· 待累积" : `· ${equity.months.length} 个数据点`}
          </span>
        </span>
        <div style={{ display: "flex", gap: 18, flexWrap: "wrap" }}>
          <span className="mono" style={{ fontSize: 10, color: "var(--blue)" }}>
            ■ {equity.eqName} <span style={{ color: "var(--text)" }}>{equity.eqLabel}</span>
          </span>
          <span className="mono" style={{ fontSize: 10, color: "var(--green)" }}>
            ■ {equity.premName} <span style={{ color: "var(--text)" }}>{equity.premLabel}</span>
          </span>
        </div>
      </div>

      {empty ? (
        <div
          className="mono"
          style={{
            height: 148,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            color: "var(--mute)",
            fontSize: 11,
            border: "1px dashed var(--border)",
            borderRadius: 8,
            textAlign: "center",
            padding: 12,
          }}
        >
          曲线随每次快照累积 · 当前权益 {equity.eqLabel} · 记录一个数据点后开始绘制
        </div>
      ) : (
      <svg viewBox="0 0 1000 200" preserveAspectRatio="none" style={{ width: "100%", height: 148, display: "block" }}>
        <defs>
          <linearGradient id="eqfill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#4a9eff" stopOpacity="0.2" />
            <stop offset="1" stopColor="#4a9eff" stopOpacity="0" />
          </linearGradient>
        </defs>
        {equity.grid.map((g, i) => (
          <line key={i} x1="20" x2="980" y1={g.y} y2={g.y} stroke="#171e26" strokeWidth="1" />
        ))}
        <path d={equity.eqArea} fill="url(#eqfill)" stroke="none" />
        <polyline points={equity.eqLine} fill="none" stroke="#4a9eff" strokeWidth="2" vectorEffect="non-scaling-stroke" />
        <polyline points={equity.premLine} fill="none" stroke="#3fb950" strokeWidth="2" vectorEffect="non-scaling-stroke" />
      </svg>
      )}

      {!empty && (
        <div style={{ display: "flex", justifyContent: "space-between", padding: "6px 4px 0" }}>
          {equity.months.map((m, i) => (
            <span key={i} className="mono" style={{ fontSize: 9, color: "var(--dim)" }}>{m}</span>
          ))}
        </div>
      )}
    </div>
  );
}
