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
import DailyBarChart from "./DailyBarChart";
import { confirmSweep, undoSweep } from "../lib/api";
import TradeCalendar from "./TradeCalendar";
import { useIsMobile } from "../lib/useIsMobile";

const FILL_COLS = "52px 120px 44px 1fr 96px";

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
                color: "var(--text)",
              }}
            >
              <span className="mono" style={{ fontSize: 10, color: "var(--dim)" }}>{isOpen ? "▾" : "▸"}</span>
              <span style={{ font: "700 13px 'Space Grotesk'", color: "var(--text)" }}>{d.date}</span>
              <span className="mono" style={{ fontSize: 10, color: "var(--mute)" }}>
                {d.nRound} 回合 · 平仓 {d.nClose} · {d.winText}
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
                  <span>标的 / 类型</span>
                  <span>开/平</span>
                  <span>腿 / 行权</span>
                  <span style={{ textAlign: "right" }}>已实现</span>
                </div>
                {d.legs.map((f, i) => (
                  <div
                    key={i}
                    style={{ display: "grid", gridTemplateColumns: FILL_COLS, padding: "7px 20px", alignItems: "center" }}
                  >
                    <span className="mono" style={{ fontSize: 10.5, color: "var(--gray)" }}>{f.time}</span>
                    <span className="mono" style={{ fontSize: 10, color: "var(--sub)" }}>
                      {f.t} <span style={{ color: "var(--blue)" }}>{f.tag}</span>
                    </span>
                    <span className="mono" style={{ fontSize: 10.5, fontWeight: 600, color: f.actionColor }}>{f.action}</span>
                    <span className="mono" style={{ fontSize: 10.5, color: "var(--gray)" }}>
                      {f.desc}
                      {f.extra ? <span style={{ color: "var(--dim)", marginLeft: 6 }}>· {f.extra}</span> : null}
                    </span>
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
  return (
    <div style={{ padding: "16px 18px", borderBottom: "1px solid var(--line)" }}>
      <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>每日已实现盈亏</span>
      <DailyBarChart daily={daily} />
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

/** Confirm a sweep from the UI. It RECORDS a transfer you already made in
 *  IBKR (moving no money itself), so it asks before writing to the ledger. */
function SweepConfirm({ sweep, onDone }: { sweep: Sweep; onDone: () => void }) {
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);

  const submit = async () => {
    setBusy(true);
    setErr(null);
    try {
      const n = amount.trim() === "" ? undefined : Number(amount);
      if (n !== undefined && (!isFinite(n) || n <= 0)) throw new Error("请输入正数金额");
      const r = await confirmSweep(n, "面板确认");
      setMsg(`已记录 $${Math.round(r.amount).toLocaleString("en-US")} · 新基线 $${Math.round(r.baselineAfter).toLocaleString("en-US")}`);
      setAmount("");
      setConfirming(false);
      onDone();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div style={{ marginTop: 12, paddingTop: 10, borderTop: "1px solid var(--line-2)" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
        <input
          value={amount}
          onChange={(e) => setAmount(e.target.value)}
          placeholder={sweep.suggestedText.replace(/^\+/, "")}
          inputMode="decimal"
          className="mono"
          style={{
            flex: 1,
            minWidth: 0,
            font: "600 11px 'JetBrains Mono'",
            padding: "6px 8px",
            borderRadius: 6,
            background: "#0b0f14",
            color: "var(--text)",
            border: "1px solid var(--border)",
          }}
        />
        <button
          onClick={() => (confirming ? submit() : setConfirming(true))}
          disabled={busy}
          style={{
            font: "600 10px 'JetBrains Mono'",
            padding: "6px 10px",
            borderRadius: 6,
            cursor: busy ? "default" : "pointer",
            whiteSpace: "nowrap",
            background: confirming ? "#2a1e10" : "#12233a",
            color: confirming ? "var(--gold)" : "var(--blue)",
            border: `1px solid ${confirming ? "#4a3a18" : "#1c3a5a"}`,
          }}
        >
          {busy ? "…" : confirming ? "确认记录?" : "记录归集"}
        </button>
        {confirming && !busy && (
          <button
            onClick={() => setConfirming(false)}
            style={{
              font: "600 10px 'JetBrains Mono'",
              padding: "6px 8px",
              borderRadius: 6,
              cursor: "pointer",
              background: "#12181f",
              color: "var(--gray)",
              border: "1px solid var(--border)",
            }}
          >
            取消
          </button>
        )}
      </div>
      <div className="mono" style={{ marginTop: 6, fontSize: 8.5, lineHeight: 1.6, color: err ? "var(--red)" : msg ? "var(--green)" : "var(--dim)" }}>
        {err ?? msg ?? "留空则按建议金额 · 仅记账并抬升基线,不会真的转账"}
      </div>
    </div>
  );
}

/** Undo the newest confirmed sweep — two-step, since it edits the ledger. */
function SweepUndo({ onDone }: { onDone: () => void }) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const run = async () => {
    setBusy(true);
    setErr(null);
    try {
      await undoSweep();
      setConfirming(false);
      onDone();
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 5 }}>
      {err && <span className="mono" style={{ fontSize: 8.5, color: "var(--red)" }}>{err}</span>}
      <button
        onClick={() => (confirming ? run() : setConfirming(true))}
        disabled={busy}
        style={{
          font: "600 9px 'JetBrains Mono'",
          padding: "3px 7px",
          borderRadius: 5,
          cursor: busy ? "default" : "pointer",
          background: confirming ? "#2a1416" : "#12181f",
          color: confirming ? "var(--red)" : "var(--gray)",
          border: `1px solid ${confirming ? "#4a1d20" : "var(--border)"}`,
        }}
      >
        {busy ? "…" : confirming ? "确认撤销最近一笔?" : "撤销最近一笔"}
      </button>
      {confirming && !busy && (
        <button
          onClick={() => setConfirming(false)}
          style={{
            font: "600 9px 'JetBrains Mono'",
            padding: "3px 6px",
            borderRadius: 5,
            cursor: "pointer",
            background: "#12181f",
            color: "var(--gray)",
            border: "1px solid var(--border)",
          }}
        >
          取消
        </button>
      )}
    </span>
  );
}

function SweepPanel({ sweep, onDone }: { sweep: Sweep; onDone: () => void }) {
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
            <SweepStat label="归集后新基线" value={sweep.nextBaselineText} color="var(--gold)" />
            <SweepStat label="累计已归集" value={sweep.totalWithdrawnText} color="var(--teal)" />
          </div>

          <div className="mono" style={{ marginTop: 12, fontSize: 8.5, color: "var(--dim)", lineHeight: 1.6 }}>
            {sweep.hint}
          </div>

          <SweepConfirm sweep={sweep} onDone={onDone} />

          {sweep.rows.length > 0 && (
            <div style={{ marginTop: 12, paddingTop: 10, borderTop: "1px solid var(--line-2)" }}>
              <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 7 }}>
                <span className="mono" style={{ fontSize: 8.5, color: "var(--mute)", textTransform: "uppercase", letterSpacing: ".04em" }}>
                  已确认归集
                </span>
                <SweepUndo onDone={onDone} />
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

export default function IntradayDeck({ data, onSweep }: { data: IntradayData; onSweep?: () => void }) {
  const isMobile = useIsMobile();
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

          {/* trade log — calendar on desktop, compact list on phones */}
          <div style={{ borderTop: "1px solid var(--line)", padding: "14px 20px 8px" }}>
            <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
              日内复盘 · {isMobile ? "按天" : "日历"}{" "}
              <span className="mono" style={{ color: "var(--dim)", fontWeight: 400 }}>
                · 点击某天查看流水
              </span>
            </span>
          </div>
          {isMobile ? <DayLog days={data.days} /> : <TradeCalendar days={data.days} />}
        </div>

        {/* right rail */}
        <div style={{ display: "flex", flexDirection: "column" }}>
          <CumulativePanel cum={data.cumulative} />
          <DailyPanel daily={data.daily} />
          <SweepPanel sweep={data.sweep} onDone={onSweep ?? (() => {})} />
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
