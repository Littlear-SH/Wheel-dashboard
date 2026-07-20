import type { IntradayDeck as IntradayData, IntradayBar, IntradayStat } from "../types";
import { KpiStrip } from "./Strips";

const LEDGER_COLS = "70px 74px 60px 128px 1fr";

function StatsGrid({ stats }: { stats: IntradayStat[] }) {
  return (
    <div
      style={{
        display: "grid",
        gridTemplateColumns: "repeat(4, 1fr)",
        gap: 1,
        background: "var(--line)",
        borderBottom: "1px solid var(--line)",
      }}
    >
      {stats.map((s) => (
        <div key={s.label} style={{ padding: "12px 16px", background: "var(--panel)", display: "flex", flexDirection: "column", gap: 4 }}>
          <span className="mono" style={{ fontSize: 9, color: "var(--mute)", letterSpacing: ".06em", textTransform: "uppercase" }}>
            {s.label}
          </span>
          <span className="mono" style={{ fontSize: 17, fontWeight: 600, color: s.color }}>{s.value}</span>
          <span className="mono" style={{ fontSize: 9, color: "var(--dim)" }}>{s.sub}</span>
        </div>
      ))}
    </div>
  );
}

function BarPanel({ title, bars, showLabels }: { title: string; bars: IntradayBar[]; showLabels?: boolean }) {
  return (
    <div style={{ padding: "16px 18px", borderBottom: "1px solid var(--line)" }}>
      <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>{title}</span>
      {bars.length > 0 ? (
        <>
          <div style={{ marginTop: 14, display: "flex", gap: 3, height: 88, alignItems: "flex-end" }}>
            {bars.map((b, i) => (
              <div
                key={i}
                title={`${b.label ?? b.date} ${b.text}`}
                style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "flex-end", height: "100%" }}
              >
                <div style={{ height: b.h, background: b.color, borderRadius: "2px 2px 0 0" }} />
              </div>
            ))}
          </div>
          {showLabels && (
            <div className="mono" style={{ marginTop: 6, fontSize: 8.5, color: "var(--dim)", display: "flex", justifyContent: "space-between" }}>
              <span>{bars[0]?.label ?? bars[0]?.date}</span>
              <span>{bars[bars.length - 1]?.label ?? bars[bars.length - 1]?.date}</span>
            </div>
          )}
        </>
      ) : (
        <div className="mono" style={{ marginTop: 12, fontSize: 10.5, color: "var(--mute)" }}>暂无平仓记录</div>
      )}
    </div>
  );
}

export default function IntradayDeck({ data }: { data: IntradayData }) {
  return (
    <>
      <KpiStrip kpis={data.kpis} />
      <StatsGrid stats={data.stats} />

      <div
        className="mono"
        style={{ padding: "8px 22px", fontSize: 10, color: "var(--mute)", borderBottom: "1px solid var(--line)", background: "#0b0f14" }}
      >
        日内 / 对冲标的:{data.meta.symbols.join(" · ")}
        <span style={{ color: "var(--dim)" }}> · 这些标的已从 Wheel Deck 排除</span>
      </div>

      <div className="deck-body">
        <div className="deck-main">
          {/* open spreads / legs */}
          <div style={{ padding: "14px 20px 6px" }}>
            <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
              当前持仓 · 价差 / 期货{" "}
              <span className="mono" style={{ color: "var(--dim)", fontWeight: 400 }}>· {data.openSpreads.length} 组</span>
            </span>
          </div>
          <div className="xscroll">
            <div style={{ minWidth: 500 }}>
              <div
                className="mono"
                style={{
                  display: "grid",
                  gridTemplateColumns: "84px 84px 1fr 96px 100px",
                  padding: "0 20px 8px",
                  fontSize: 9.5,
                  color: "var(--dim)",
                  letterSpacing: ".04em",
                  textTransform: "uppercase",
                  borderBottom: "1px solid var(--line)",
                }}
              >
                <span>标的</span>
                <span>类型</span>
                <span>腿 / 行权</span>
                <span style={{ textAlign: "right" }}>市值</span>
                <span style={{ textAlign: "right" }}>浮动盈亏</span>
              </div>
              {data.openSpreads.map((s, i) => (
                <div
                  key={`${s.t}-${i}`}
                  style={{
                    display: "grid",
                    gridTemplateColumns: "84px 84px 1fr 96px 100px",
                    padding: "11px 20px",
                    borderBottom: "1px solid var(--line-2)",
                    alignItems: "center",
                  }}
                >
                  <span style={{ display: "flex", alignItems: "baseline", gap: 5 }}>
                    <span style={{ font: "700 13px 'Space Grotesk'" }}>{s.t}</span>
                    {s.dteText && <span className="mono" style={{ fontSize: 8.5, color: "var(--gold)" }}>{s.dteText}</span>}
                  </span>
                  <span className="mono" style={{ fontSize: 10, color: "var(--blue)" }}>{s.label}</span>
                  <span className="mono" style={{ fontSize: 11, color: "var(--gray)" }}>{s.legs}</span>
                  <span className="mono" style={{ fontSize: 11, textAlign: "right", color: "var(--sub)" }}>{s.mvText}</span>
                  <span className="mono" style={{ fontSize: 12, textAlign: "right", fontWeight: 600, color: s.upnlColor }}>{s.upnlText}</span>
                </div>
              ))}
              {data.openSpreads.length === 0 && (
                <div className="mono" style={{ padding: "16px 20px", fontSize: 11, color: "var(--mute)" }}>
                  当前无日内 / 对冲持仓(已全部平仓)
                </div>
              )}
            </div>
          </div>

          {/* recent intraday trade log */}
          <div style={{ borderTop: "1px solid var(--line)", padding: "14px 20px 6px" }}>
            <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
              日内成交流水{" "}
              <span className="mono" style={{ color: "var(--dim)", fontWeight: 400 }}>· 最近 {data.ledger.length} 笔</span>
            </span>
          </div>
          <div className="xscroll">
            <div style={{ minWidth: 460 }}>
              <div
                className="mono"
                style={{
                  display: "grid",
                  gridTemplateColumns: LEDGER_COLS,
                  padding: "0 20px 8px",
                  fontSize: 9,
                  color: "var(--dim)",
                  letterSpacing: ".04em",
                  textTransform: "uppercase",
                  borderBottom: "1px solid var(--line)",
                }}
              >
                <span>日期</span>
                <span>标的</span>
                <span>方向</span>
                <span>数量 @ 价格</span>
                <span style={{ textAlign: "right" }}>已实现</span>
              </div>
              <div style={{ maxHeight: 420, overflowY: "auto" }}>
                {data.ledger.map((r, i) => (
                  <div
                    key={`${r.date}-${r.t}-${i}`}
                    style={{
                      display: "grid",
                      gridTemplateColumns: LEDGER_COLS,
                      padding: "9px 20px",
                      borderBottom: "1px solid var(--line-2)",
                      alignItems: "center",
                    }}
                  >
                    <span className="mono" style={{ fontSize: 10.5, color: "var(--gray)" }}>{r.date}</span>
                    <span style={{ font: "700 11px 'Space Grotesk'" }}>
                      {r.t}
                      {r.right ? <span className="mono" style={{ fontSize: 8.5, color: "var(--dim)", marginLeft: 4 }}>{r.right}</span> : null}
                    </span>
                    <span className="mono" style={{ fontSize: 10.5, fontWeight: 600, color: r.sideColor }}>{r.side}</span>
                    <span className="mono" style={{ fontSize: 10.5, color: "var(--sub)" }}>{r.sizePrice}</span>
                    <span className="mono" style={{ fontSize: 11, textAlign: "right", fontWeight: 600, color: r.realizedColor }}>{r.realizedText}</span>
                  </div>
                ))}
                {data.ledger.length === 0 && (
                  <div className="mono" style={{ padding: "16px 20px", fontSize: 11, color: "var(--mute)" }}>暂无日内成交</div>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* right rail */}
        <div style={{ display: "flex", flexDirection: "column" }}>
          <BarPanel title="每日已实现盈亏" bars={data.daily} showLabels />
          <BarPanel title="时段分布(按小时)" bars={data.hourly} showLabels />
          <div style={{ padding: "16px 18px" }}>
            <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
              按标的已实现盈亏
            </span>
            <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 10 }}>
              {data.bySymbol.map((s) => (
                <div key={s.t} style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: 8 }}>
                  <span style={{ display: "flex", alignItems: "baseline", gap: 6 }}>
                    <span style={{ font: "700 13px 'Space Grotesk'" }}>{s.t}</span>
                    <span className="mono" style={{ fontSize: 9, color: "var(--mute)" }}>{s.trades}</span>
                  </span>
                  <span className="mono" style={{ fontSize: 13, fontWeight: 600, color: s.realizedColor }}>{s.realizedText}</span>
                </div>
              ))}
              {data.bySymbol.length === 0 && <div className="mono" style={{ fontSize: 10.5, color: "var(--mute)" }}>暂无数据</div>}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
