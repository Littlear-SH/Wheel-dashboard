import type { DailyChart } from "../types";

// Zero-baseline daily bar chart: green up / red down, with y-axis value labels
// (top / $0 / bottom) and first/last date labels. Shared by the Wheel premium
// panel and the Intraday deck.
export default function DailyBarChart({
  daily,
  height = 96,
  empty = "暂无平仓记录",
}: {
  daily: DailyChart;
  height?: number;
  empty?: string;
}) {
  if (!daily.bars.length) {
    return <div className="mono" style={{ marginTop: 12, fontSize: 10.5, color: "var(--mute)" }}>{empty}</div>;
  }
  const H = height;
  const first = daily.bars[0]?.date;
  const last = daily.bars[daily.bars.length - 1]?.date;
  return (
    <div style={{ marginTop: 12 }}>
      <div style={{ display: "flex", gap: 10 }}>
        {/* y-axis: top / $0 / bottom */}
        <div
          className="mono"
          style={{
            display: "flex",
            flexDirection: "column",
            justifyContent: "space-between",
            fontSize: 8.5,
            color: "var(--dim)",
            height: H,
            textAlign: "right",
            minWidth: 46,
          }}
        >
          <span style={{ color: "var(--green)" }}>{daily.top}</span>
          <span>$0</span>
          <span style={{ color: "var(--red)" }}>{daily.bottom}</span>
        </div>
        {/* bars around the zero baseline */}
        <div style={{ position: "relative", flex: 1, height: H }}>
          <div style={{ position: "absolute", left: 0, right: 0, top: daily.baseline * H, borderTop: "1px dashed var(--line)" }} />
          <div style={{ position: "absolute", inset: 0, display: "flex", gap: 2, alignItems: "stretch" }}>
            {daily.bars.map((b, i) => (
              <div key={i} title={`${b.date} ${b.text}`} style={{ flex: 1, position: "relative" }}>
                <div
                  style={{
                    position: "absolute",
                    left: 0,
                    right: 0,
                    top: b.up ? `${daily.baseline * H - b.hFrac * H}px` : `${daily.baseline * H}px`,
                    height: `${Math.max(b.hFrac * H, 1)}px`,
                    background: b.color,
                    borderRadius: b.up ? "2px 2px 0 0" : "0 0 2px 2px",
                  }}
                />
              </div>
            ))}
          </div>
        </div>
      </div>
      <div className="mono" style={{ marginTop: 5, marginLeft: 56, fontSize: 8.5, color: "var(--dim)", display: "flex", justifyContent: "space-between" }}>
        <span>{first}</span>
        <span>{last}</span>
      </div>
    </div>
  );
}
