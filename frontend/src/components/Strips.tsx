import type { Greek, HealthItem, Kpi, StratAlloc } from "../types";

export function HealthStrip({ items }: { items: HealthItem[] }) {
  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(160px, 1fr))",
        gap: 1,
        background: "var(--line)",
        borderBottom: "1px solid var(--line)",
      }}
    >
      {items.map((h) => (
        <div
          key={h.label}
          title={h.target}
          style={{
            padding: "11px 18px",
            background: "var(--panel)",
            display: "flex",
            flexDirection: "column",
            gap: 7,
            cursor: "help",
          }}
        >
          {/* line 1: label + value */}
          <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: 8 }}>
            <span
              className="mono"
              style={{ fontSize: 9.5, color: "var(--sub)", letterSpacing: ".05em", textTransform: "uppercase" }}
            >
              {h.label}
            </span>
            <span className="mono" style={{ fontSize: 16, fontWeight: 600, color: h.color }}>{h.value}</span>
          </div>
          {/* line 2: status */}
          <span
            className="mono"
            style={{
              fontSize: 9,
              fontWeight: 600,
              padding: "2px 8px",
              borderRadius: 5,
              color: h.color,
              border: `1px solid ${h.color}`,
              alignSelf: "flex-start",
            }}
          >
            {h.status}
          </span>
        </div>
      ))}
    </div>
  );
}

export function KpiStrip({ kpis }: { kpis: Kpi[] }) {
  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
        gap: 1,
        background: "var(--line)",
        borderBottom: "1px solid var(--line)",
      }}
    >
      {kpis.map((k) => (
        <div
          key={k.label}
          style={{
            padding: "15px 18px",
            background: k.bg,
            display: "flex",
            flexDirection: "column",
            gap: 6,
          }}
        >
          <span
            style={{
              font: "500 10px 'JetBrains Mono'",
              color: "var(--mute)",
              letterSpacing: ".08em",
              textTransform: "uppercase",
            }}
          >
            {k.label}
          </span>
          <span
            className="mono"
            style={{ fontSize: 22, fontWeight: 600, color: k.color }}
          >
            {k.value}
          </span>
          <span className="mono" style={{ fontSize: 11, color: k.subColor }}>
            {k.sub}
          </span>
        </div>
      ))}
    </div>
  );
}

export function AllocationStrip({ alloc }: { alloc: StratAlloc[] }) {
  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))",
        gap: 1,
        background: "var(--line)",
        borderBottom: "1px solid var(--line)",
      }}
    >
      {alloc.map((s) => (
        <div key={s.name} style={{ padding: "16px 20px", background: "var(--panel)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
            <span style={{ font: "600 12px 'Space Grotesk'", color: s.color }}>{s.name}</span>
            <span className="mono" style={{ fontSize: 11, color: "var(--mute)" }}>{s.pct}</span>
          </div>
          <div className="mono" style={{ fontSize: 9.5, color: "var(--dim)", marginTop: 3 }}>
            {s.sub}
          </div>
          <div style={{ marginTop: 12, display: "flex", alignItems: "baseline", gap: 8 }}>
            <span className="mono" style={{ fontSize: 20, fontWeight: 600, color: "var(--text)" }}>
              {s.main}
            </span>
            <span className="mono" style={{ fontSize: 10, color: "var(--mute)" }}>{s.mainLabel}</span>
          </div>
          <div style={{ marginTop: 10, height: 5, borderRadius: 3, background: "var(--line)", overflow: "hidden" }}>
            <div style={{ height: "100%", width: s.pctW, background: s.color, borderRadius: 3 }} />
          </div>
          <div className="mono" style={{ marginTop: 8, fontSize: 10.5, color: "var(--green)" }}>{s.foot}</div>
          {s.coverLabel && (
            <div style={{ marginTop: 10, paddingTop: 10, borderTop: "1px solid var(--line)" }}>
              <div style={{ height: 4, borderRadius: 2, background: "var(--line)", overflow: "hidden" }}>
                <div style={{ height: "100%", width: s.coverW, background: s.coverColor, borderRadius: 2 }} />
              </div>
              <div className="mono" style={{ fontSize: 9, color: "var(--mute)", marginTop: 5 }}>
                {s.coverLabel}
              </div>
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

export function GreeksStrip({ greeks }: { greeks: Greek[] }) {
  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(150px, 1fr))",
        gap: 1,
        background: "var(--line)",
        borderBottom: "1px solid var(--line)",
      }}
    >
      {greeks.map((g) => (
        <div
          key={g.label}
          style={{ padding: "12px 18px", background: "var(--panel)", display: "flex", flexDirection: "column", gap: 3 }}
        >
          <span
            style={{
              font: "500 9px 'JetBrains Mono'",
              color: "var(--mute)",
              letterSpacing: ".06em",
              textTransform: "uppercase",
            }}
          >
            {g.label}
          </span>
          <span className="mono" style={{ fontSize: 16, fontWeight: 600, color: g.color }}>{g.value}</span>
          <span className="mono" style={{ fontSize: 9, color: "var(--dim)" }}>{g.sub}</span>
        </div>
      ))}
    </div>
  );
}
