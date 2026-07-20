import type { Alert, Distribution, PremAccum } from "../types";

interface Props {
  premAccum: PremAccum;
  alerts: Alert[];
  alertCount: number;
  distributions: Distribution[];
}

export default function RightRail({ premAccum, alerts, alertCount, distributions }: Props) {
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

      {/* take-profit alerts */}
      <div style={{ padding: "16px 18px", flex: 1 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
            止盈提醒
          </span>
          <span
            className="mono"
            style={{
              fontSize: 9,
              color: "var(--green)",
              background: "#12261a",
              border: "1px solid #1c3a26",
              padding: "2px 6px",
              borderRadius: 4,
            }}
          >
            {alertCount} 待处理
          </span>
        </div>
        {alerts.length === 0 && (
          <div className="mono" style={{ marginTop: 11, fontSize: 10, color: "var(--mute)" }}>
            暂无达到 50% 止盈线的合约
          </div>
        )}
        {alerts.map((a, i) => (
          <div
            key={`${a.t}-${i}`}
            style={{
              marginTop: 11,
              padding: "11px 12px",
              background: "var(--panel-2)",
              border: "1px solid var(--line)",
              borderLeft: `2px solid ${a.accent}`,
              borderRadius: 7,
            }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <span style={{ font: "700 12px 'Space Grotesk'" }}>
                {a.t}{" "}
                <span className="mono" style={{ fontSize: 9.5, fontWeight: 400, color: "var(--mute)" }}>
                  {a.contract}
                </span>
              </span>
              <span className="mono" style={{ fontSize: 11, fontWeight: 600, color: a.accent }}>{a.cap}</span>
            </div>
            <div className="mono" style={{ marginTop: 5, fontSize: 10, color: "var(--gray)" }}>{a.reason}</div>
          </div>
        ))}
      </div>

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
    </div>
  );
}
