import type { Alert, EventItem, PremAccum } from "../types";

interface Props {
  premAccum: PremAccum;
  alerts: Alert[];
  alertCount: number;
  events: EventItem[];
}

export default function RightRail({ premAccum, alerts, alertCount, events }: Props) {
  return (
    <div style={{ display: "flex", flexDirection: "column" }}>
      {/* premium accumulation */}
      <div style={{ padding: "16px 18px", borderBottom: "1px solid var(--line)" }}>
        <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          权利金累计
        </span>
        {premAccum.bars.length === 0 ? (
          <div
            className="mono"
            style={{ marginTop: 12, fontSize: 10.5, color: "var(--mute)", lineHeight: 1.6 }}
          >
            已实现权利金随平仓成交累计。
            <br />
            接入成交流水后,这里显示本月 / YTD 收租与月度柱状图。
          </div>
        ) : (
          <>
            <div style={{ marginTop: 12, display: "flex", alignItems: "baseline", gap: 8 }}>
              <span className="mono" style={{ fontSize: 26, fontWeight: 600, color: "var(--green)" }}>
                {premAccum.ytd}
              </span>
              <span className="mono" style={{ fontSize: 11, color: "var(--mute)" }}>YTD</span>
            </div>
            <div style={{ marginTop: 10, display: "flex", gap: 2, height: 34, alignItems: "flex-end" }}>
              {premAccum.bars.map((b, i) => (
                <div key={i} style={{ flex: 1, borderRadius: "2px 2px 0 0", background: b.color, height: b.h }} />
              ))}
            </div>
            <div
              className="mono"
              style={{ marginTop: 8, display: "flex", justifyContent: "space-between", fontSize: 10, color: "var(--mute)" }}
            >
              <span>
                本月 <span style={{ color: "var(--green)" }}>{premAccum.monthDelta}</span>
              </span>
              <span>目标 {premAccum.target}</span>
            </div>
          </>
        )}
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

      {/* earnings / dividend events */}
      <div style={{ padding: "16px 18px", borderTop: "1px solid var(--line)" }}>
        <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          财报 / 除息提醒
        </span>
        {events.length === 0 && (
          <div className="mono" style={{ marginTop: 10, fontSize: 10, color: "var(--mute)" }}>
            接入财报 / 除息日历后显示
          </div>
        )}
        {events.map((e, i) => (
          <div key={`${e.t}-${i}`} style={{ marginTop: 10, display: "flex", gap: 10, alignItems: "flex-start" }}>
            <span
              className="mono"
              style={{ fontSize: 10, fontWeight: 600, color: e.accent, whiteSpace: "nowrap", paddingTop: 1 }}
            >
              {e.tag}
            </span>
            <div style={{ flex: 1 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                <span style={{ font: "700 11px 'Space Grotesk'" }}>
                  {e.t}{" "}
                  <span className="mono" style={{ fontSize: 9, fontWeight: 400, color: "var(--gray)" }}>
                    {e.icon} {e.type}
                  </span>
                </span>
              </div>
              <div className="mono" style={{ fontSize: 9, color: e.accent, marginTop: 2 }}>{e.note}</div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
