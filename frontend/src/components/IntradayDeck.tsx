import { useState } from "react";
import type {
  IntradayDeck as IntradayData,
  IntradayDay,
  IntradayStat,
  DailyChart,
  CumulativeCurve,
  Sweep,
} from "../types";
import { KpiStrip } from "./Strips";

const FILL_COLS = "58px 80px 52px 60px 120px 1fr";

function DayLog({ days }: { days: IntradayDay[] }) {
  const [open, setOpen] = useState<Record<string, boolean>>({});
  return (
    <div style={{ maxHeight: 480, overflowY: "auto" }}>
      {days.map((d) => {
        const isOpen = open[d.date];
        return (
          <div key={d.date} style={{ borderBottom: "1px solid var(--line-2)" }}>
            <button
              onClick={() => setOpen((o) => ({ ...o, [d.date]: !o[d.date] }))}
              style={{
                width: "100%",
                display: "grid",
                gridTemplateColumns: "18px 76px 1fr 90px 96px",
                alignItems: "center",
                gap: 8,
                padding: "11px 20px",
                background: isOpen ? "#0f151c" : "transparent",
                border: "none",
                cursor: "pointer",
                textAlign: "left",
              }}
            >
              <span className="mono" style={{ fontSize: 10, color: "var(--dim)" }}>{isOpen ? "▾" : "▸"}</span>
              <span style={{ font: "700 13px 'Space Grotesk'" }}>{d.date}</span>
              <span className="mono" style={{ fontSize: 10, color: "var(--mute)" }}>
                {d.nFills} 笔 · 平仓 {d.nClose} · {d.winText}
              </span>
              <span className="mono" style={{ fontSize: 9, color: "var(--dim)", textAlign: "right" }}>当日已实现</span>
              <span className="mono" style={{ fontSize: 13, fontWeight: 600, textAlign: "right", color: d.realizedColor }}>
                {d.realizedText}
              </span>
            </button>

            {isOpen && (
              <div style={{ background: "#0b0f14", padding: "4px 0 8px" }}>
                <div
                  className="mono"
                  style={{
                    display: "grid",
                    gridTemplateColumns: FILL_COLS,
                    padding: "6px 20px",
                    fontSize: 8.5,
                    color: "var(--dim)",
                    textTransform: "uppercase",
                    letterSpacing: ".04em",
                  }}
                >
                  <span>时间</span>
                  <span>标的</span>
                  <span>开/平</span>
                  <span>方向</span>
                  <span>数量 @ 价格</span>
                  <span style={{ textAlign: "right" }}>已实现</span>
                </div>
                {d.legs.map((f, i) => (
                  <div
                    key={i}
                    style={{ display: "grid", gridTemplateColumns: FILL_COLS, padding: "6px 20px", alignItems: "center" }}
                  >
                    <span className="mono" style={{ fontSize: 10.5, color: "var(--gray)" }}>{f.time}</span>
                    <span className="mono" style={{ fontSize: 10.5, color: "var(--sub)" }}>
                      {f.t}
                      {f.right ? <span style={{ color: "var(--dim)", marginLeft: 3 }}>{f.right}</span> : null}
                    </span>
                    <span className="mono" style={{ fontSize: 10.5, fontWeight: 600, color: f.actionColor }}>{f.action}</span>
                    <span className="mono" style={{ fontSize: 10, color: f.side === "BUY" ? "var(--green)" : "var(--red)" }}>{f.side}</span>
                    <span className="mono" style={{ fontSize: 10.5, color: "var(--gray)" }}>{f.sizePrice}</span>
                    <span className="mono" style={{ fontSize: 10.5, fontWeight: 600, textAlign: "right", color: f.realizedColor }}>
                      {f.realizedText}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        );
      })}
      {days.length === 0 && <div className="mono" style={{ padding: "16px 20px", fontSize: 11, color: "var(--mute)" }}>暂无日内成交</div>}
    </div>
  );
}

function CumulativePanel({ cum }: { cum: CumulativeCurve }) {
  return (
    <div style={{ padding: "16px 18px", borderBottom: "1px solid var(--line)" }}>
      <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between" }}>
        <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          累计已实现曲线
        </span>
        <span className="mono" style={{ fontSize: 13, fontWeight: 600, color: "var(--green)" }}>{cum.last}</span>
      </div>
      {cum.line ? (
        <div style={{ marginTop: 12, position: "relative" }}>
          <svg viewBox="0 0 1000 190" preserveAspectRatio="none" style={{ width: "100%", height: 110, display: "block" }}>
            {cum.zeroFrac != null && (
              <line x1="20" x2="980" y1={cum.zeroFrac * 190} y2={cum.zeroFrac * 190} stroke="var(--line)" strokeWidth="1" strokeDasharray="4 4" />
            )}
            <path d={cum.area} fill="rgba(63,185,80,.10)" />
            <polyline points={cum.line} fill="none" stroke="var(--green)" strokeWidth="2" vectorEffect="non-scaling-stroke" />
          </svg>
          <div className="mono" style={{ fontSize: 8.5, color: "var(--dim)", position: "absolute", top: 0, right: 2 }}>{cum.yTop}</div>
          <div className="mono" style={{ fontSize: 8.5, color: "var(--dim)", position: "absolute", bottom: 14, right: 2 }}>{cum.yBot}</div>
          <div className="mono" style={{ marginTop: 4, fontSize: 8.5, color: "var(--dim)", display: "flex", justifyContent: "space-between" }}>
            <span>{cum.xFirst}</span>
            <span>{cum.xLast}</span>
          </div>
        </div>
      ) : (
        <div className="mono" style={{ marginTop: 12, fontSize: 10.5, color: "var(--mute)" }}>多记录几天后开始绘制</div>
      )}
    </div>
  );
}

function DailyPanel({ daily }: { daily: DailyChart }) {
  const H = 96;
  return (
    <div style={{ padding: "16px 18px", borderBottom: "1px solid var(--line)" }}>
      <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>每日已实现盈亏</span>
      {daily.bars.length > 0 ? (
        <div style={{ marginTop: 12, display: "flex", gap: 10 }}>
          {/* y-axis labels */}
          <div className="mono" style={{ display: "flex", flexDirection: "column", justifyContent: "space-between", fontSize: 8.5, color: "var(--dim)", height: H, textAlign: "right", minWidth: 40 }}>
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
      ) : (
        <div className="mono" style={{ marginTop: 12, fontSize: 10.5, color: "var(--mute)" }}>暂无平仓记录</div>
      )}
    </div>
  );
}

function SweepStat({ label, value, color }: { label: string; value: string; color?: string }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
      <span className="mono" style={{ fontSize: 8.5, color: "var(--mute)", letterSpacing: ".04em", textTransform: "uppercase" }}>{label}</span>
      <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: color ?? "var(--sub)" }}>{value}</span>
    </div>
  );
}

function SweepPanel({ sweep }: { sweep: Sweep }) {
  return (
    <div style={{ padding: "16px 18px", borderBottom: "1px solid var(--line)" }}>
      <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
        盈利归集 · 高水位 {sweep.ratioPct}%→Wheel
      </span>

      {!sweep.configured ? (
        <div className="mono" style={{ marginTop: 10, fontSize: 10, color: "var(--mute)", lineHeight: 1.6 }}>{sweep.hint}</div>
      ) : (
        <>
          {/* headline: suggested transfer now */}
          <div style={{ marginTop: 12, display: "flex", alignItems: "baseline", justifyContent: "space-between" }}>
            <span className="mono" style={{ fontSize: 10, color: "var(--mute)" }}>建议转入 Wheel</span>
            <span className="mono" style={{ fontSize: 20, fontWeight: 600, color: sweep.suggestedColor }}>{sweep.suggestedText}</span>
          </div>

          <div style={{ marginTop: 12, display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px 12px" }}>
            <SweepStat label="当前账户" value={sweep.accountText} color="var(--text)" />
            <SweepStat label="高水位基线" value={sweep.baselineText} />
            <SweepStat label="可提盈利" value={sweep.eligibleText} color={sweep.suggestedColor} />
            <SweepStat label="累计已归集" value={sweep.totalWithdrawnText} color="var(--teal)" />
          </div>

          <div className="mono" style={{ marginTop: 12, fontSize: 8.5, color: "var(--dim)", lineHeight: 1.6 }}>
            {sweep.hint}
          </div>

          {sweep.rows.length > 0 && (
            <div style={{ marginTop: 12, paddingTop: 10, borderTop: "1px solid var(--line-2)" }}>
              <div className="mono" style={{ fontSize: 8.5, color: "var(--mute)", textTransform: "uppercase", letterSpacing: ".04em", marginBottom: 7 }}>
                已确认归集
              </div>
              <div style={{ display: "flex", flexDirection: "column", gap: 6, maxHeight: 150, overflowY: "auto" }}>
                {sweep.rows.map((r, i) => (
                  <div key={i} style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: 8 }}>
                    <span className="mono" style={{ fontSize: 10, color: "var(--gray)" }}>
                      {r.date}
                      {r.note ? <span style={{ color: "var(--dim)", marginLeft: 5 }}>{r.note}</span> : null}
                    </span>
                    <span className="mono" style={{ fontSize: 11, fontWeight: 600, color: "var(--teal)" }}>{r.amountText}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}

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

          {/* trade log — per-day summary, click a day to review its fills */}
          <div style={{ borderTop: "1px solid var(--line)", padding: "14px 20px 8px" }}>
            <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
              日内复盘 · 按天{" "}
              <span className="mono" style={{ color: "var(--dim)", fontWeight: 400 }}>· 点击展开当日明细</span>
            </span>
          </div>
          <DayLog days={data.days} />
        </div>

        {/* right rail */}
        <div style={{ display: "flex", flexDirection: "column" }}>
          <CumulativePanel cum={data.cumulative} />
          <DailyPanel daily={data.daily} />
          <SweepPanel sweep={data.sweep} />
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
