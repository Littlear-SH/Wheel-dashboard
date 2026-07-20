import type { Equity } from "../types";

function MiniChart({
  title,
  label,
  color,
  line,
  area,
  grid,
  months,
}: {
  title: string;
  label: string;
  color: string;
  line: string;
  area?: string;
  grid: { y: number }[];
  months: string[];
}) {
  return (
    <div>
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", marginBottom: 8 }}>
        <span className="mono" style={{ fontSize: 10.5, color }}>■ {title}</span>
        <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: "var(--text)" }}>{label}</span>
      </div>
      <svg viewBox="0 0 1000 200" preserveAspectRatio="none" style={{ width: "100%", height: 96, display: "block" }}>
        <defs>
          <linearGradient id={`fill-${title}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor={color} stopOpacity="0.18" />
            <stop offset="1" stopColor={color} stopOpacity="0" />
          </linearGradient>
        </defs>
        {grid.map((g, i) => (
          <line key={i} x1="20" x2="980" y1={g.y} y2={g.y} stroke="#171e26" strokeWidth="1" />
        ))}
        {area && <path d={area} fill={`url(#fill-${title})`} stroke="none" />}
        <polyline points={line} fill="none" stroke={color} strokeWidth="2" vectorEffect="non-scaling-stroke" />
      </svg>
      <div style={{ display: "flex", justifyContent: "space-between", padding: "5px 4px 0" }}>
        {months.map((m, i) => (
          <span key={i} className="mono" style={{ fontSize: 8.5, color: "var(--dim)" }}>{m}</span>
        ))}
      </div>
    </div>
  );
}

export default function EquityCurve({ equity }: { equity: Equity }) {
  const empty = equity.months.length < 2;
  return (
    <div style={{ borderTop: "1px solid var(--line)", padding: "16px 20px" }}>
      <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
        权益曲线{" "}
        <span className="mono" style={{ fontSize: 10, color: "var(--dim)", fontWeight: 400 }}>
          {empty ? "· 待累积" : `· ${equity.months.length} 个数据点`}
        </span>
      </span>

      {empty ? (
        <div
          className="mono"
          style={{
            marginTop: 12,
            height: 120,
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
          曲线随每次快照累积 · 当前权益 {equity.eqLabel} · 记录 2 个数据点后开始绘制
        </div>
      ) : (
        <div style={{ marginTop: 14, display: "grid", gridTemplateColumns: "1fr 1fr", gap: 24 }}>
          <MiniChart
            title={equity.eqName}
            label={equity.eqLabel}
            color="#4a9eff"
            line={equity.eqLine}
            area={equity.eqArea}
            grid={equity.grid}
            months={equity.months}
          />
          <MiniChart
            title={equity.premName}
            label={equity.premLabel}
            color="#3fb950"
            line={equity.premLine}
            grid={equity.grid}
            months={equity.months}
          />
        </div>
      )}
    </div>
  );
}
