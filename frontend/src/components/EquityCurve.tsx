import type { Equity } from "../types";

function MiniChart({
  title,
  label,
  color,
  line,
  area,
  grid,
  yTop,
  yBot,
  xFirst,
  xLast,
}: {
  title: string;
  label: string;
  color: string;
  line: string;
  area?: string;
  grid: { y: number }[];
  yTop?: string;
  yBot?: string;
  xFirst?: string;
  xLast?: string;
}) {
  return (
    <div>
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", marginBottom: 6 }}>
        <span className="mono" style={{ fontSize: 10, color }}>■ {title}</span>
        <span className="mono" style={{ fontSize: 11.5, fontWeight: 600, color: "var(--text)" }}>{label}</span>
      </div>
      <div style={{ position: "relative" }}>
        <svg viewBox="0 0 1000 200" preserveAspectRatio="none" style={{ width: "100%", height: 74, display: "block" }}>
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
        {/* y-axis value labels */}
        {yTop && <span className="mono" style={{ position: "absolute", top: 0, right: 2, fontSize: 8, color: "var(--dim)" }}>{yTop}</span>}
        {yBot && <span className="mono" style={{ position: "absolute", bottom: 0, right: 2, fontSize: 8, color: "var(--dim)" }}>{yBot}</span>}
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", padding: "4px 2px 0" }}>
        <span className="mono" style={{ fontSize: 8, color: "var(--dim)" }}>{xFirst}</span>
        <span className="mono" style={{ fontSize: 8, color: "var(--dim)" }}>{xLast}</span>
      </div>
    </div>
  );
}

// Rail-friendly: header + two stacked mini charts (净值 / 权利金).
export default function EquityCurve({ equity }: { equity: Equity }) {
  const empty = equity.months.length < 2;
  return (
    <div style={{ padding: "16px 18px", borderTop: "1px solid var(--line)" }}>
      <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
        权益曲线{" "}
        <span className="mono" style={{ fontSize: 9, color: "var(--dim)", fontWeight: 400 }}>
          {empty ? "· 待累积" : `· ${equity.months.length} 点`}
        </span>
      </span>

      {empty ? (
        <div
          className="mono"
          style={{
            marginTop: 10,
            fontSize: 10,
            color: "var(--mute)",
            lineHeight: 1.6,
          }}
        >
          曲线随每次快照累积 · 当前权益 {equity.eqLabel}
          <br />
          记录 2 个数据点后开始绘制。
        </div>
      ) : (
        <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 16 }}>
          <MiniChart
            title={equity.eqName}
            label={equity.eqLabel}
            color="#4a9eff"
            line={equity.eqLine}
            area={equity.eqArea}
            grid={equity.grid}
            yTop={equity.eqTop}
            yBot={equity.eqBot}
            xFirst={equity.xFirst}
            xLast={equity.xLast}
          />
          <MiniChart
            title={equity.premName}
            label={equity.premLabel}
            color="#3fb950"
            line={equity.premLine}
            grid={equity.grid}
            yTop={equity.premTop}
            yBot={equity.premBot}
            xFirst={equity.xFirst}
            xLast={equity.xLast}
          />
        </div>
      )}
    </div>
  );
}
