import type { IntradayDeck as IntradayData } from "../types";
import { KpiStrip } from "./Strips";

const LEDGER_COLS = "70px 74px 60px 128px 1fr";

export default function IntradayDeck({ data }: { data: IntradayData }) {
  return (
    <>
      <KpiStrip kpis={data.kpis} />

      {/* instruments tracked here */}
      <div
        className="mono"
        style={{
          padding: "8px 22px",
          fontSize: 10,
          color: "var(--mute)",
          borderBottom: "1px solid var(--line)",
          background: "#0b0f14",
        }}
      >
        日内 / 对冲标的:{data.meta.symbols.join(" · ")}
        <span style={{ color: "var(--dim)" }}> · 这些标的已从 Wheel Deck 排除</span>
      </div>

      <div className="deck-body">
        <div className="deck-main">
          {/* open intraday / hedge positions */}
          <div style={{ padding: "14px 20px 6px" }}>
            <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
              当前日内 / 对冲持仓{" "}
              <span className="mono" style={{ color: "var(--dim)", fontWeight: 400 }}>
                · {data.openPositions.length} 腿
              </span>
            </span>
          </div>
          <div className="xscroll">
            <div style={{ minWidth: 460 }}>
              <div
                className="mono"
                style={{
                  display: "grid",
                  gridTemplateColumns: "90px 1fr 110px 110px",
                  padding: "0 20px 8px",
                  fontSize: 9.5,
                  color: "var(--dim)",
                  letterSpacing: ".04em",
                  textTransform: "uppercase",
                  borderBottom: "1px solid var(--line)",
                }}
              >
                <span>标的</span>
                <span>腿</span>
                <span style={{ textAlign: "right" }}>市值</span>
                <span style={{ textAlign: "right" }}>浮动盈亏</span>
              </div>
              {data.openPositions.map((p, i) => (
                <div
                  key={`${p.t}-${i}`}
                  style={{
                    display: "grid",
                    gridTemplateColumns: "90px 1fr 110px 110px",
                    padding: "11px 20px",
                    borderBottom: "1px solid var(--line-2)",
                    alignItems: "center",
                  }}
                >
                  <span style={{ font: "700 13px 'Space Grotesk'" }}>{p.t}</span>
                  <span className="mono" style={{ fontSize: 11, color: "var(--gray)" }}>{p.detail}</span>
                  <span className="mono" style={{ fontSize: 11, textAlign: "right", color: "var(--sub)" }}>{p.mvText}</span>
                  <span className="mono" style={{ fontSize: 12, textAlign: "right", fontWeight: 600, color: p.upnlColor }}>
                    {p.upnlText}
                  </span>
                </div>
              ))}
              {data.openPositions.length === 0 && (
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
                    <span className="mono" style={{ fontSize: 11, textAlign: "right", fontWeight: 600, color: r.realizedColor }}>
                      {r.realizedText}
                    </span>
                  </div>
                ))}
                {data.ledger.length === 0 && (
                  <div className="mono" style={{ padding: "16px 20px", fontSize: 11, color: "var(--mute)" }}>
                    暂无日内成交
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* right rail: daily P&L + per-instrument */}
        <div style={{ display: "flex", flexDirection: "column" }}>
          <div style={{ padding: "16px 18px", borderBottom: "1px solid var(--line)" }}>
            <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
              每日已实现盈亏
            </span>
            {data.daily.length > 0 ? (
              <>
                <div style={{ marginTop: 14, display: "flex", gap: 3, height: 90, alignItems: "flex-end" }}>
                  {data.daily.map((d, i) => (
                    <div key={i} title={`${d.date} ${d.text}`} style={{ flex: 1, display: "flex", flexDirection: "column", justifyContent: "flex-end", height: "100%" }}>
                      <div style={{ height: d.h, background: d.color, borderRadius: "2px 2px 0 0" }} />
                    </div>
                  ))}
                </div>
                <div className="mono" style={{ marginTop: 6, fontSize: 8.5, color: "var(--dim)", display: "flex", justifyContent: "space-between" }}>
                  <span>{data.daily[0]?.date}</span>
                  <span>{data.daily[data.daily.length - 1]?.date}</span>
                </div>
              </>
            ) : (
              <div className="mono" style={{ marginTop: 12, fontSize: 10.5, color: "var(--mute)" }}>暂无平仓记录</div>
            )}
          </div>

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
              {data.bySymbol.length === 0 && (
                <div className="mono" style={{ fontSize: 10.5, color: "var(--mute)" }}>暂无数据</div>
              )}
            </div>
          </div>
        </div>
      </div>
    </>
  );
}
