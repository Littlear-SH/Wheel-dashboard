import type { AssignmentCash, Distribution, Equity, EventRow, LedgerRow, PremAccum, Stress } from "../types";
import EquityCurve from "./EquityCurve";
import Ledger from "./Ledger";
import DailyBarChart from "./DailyBarChart";

interface Props {
  premAccum: PremAccum;
  distributions: Distribution[];
  equity: Equity;
  ledger: LedgerRow[];
  stress: Stress;
  assignmentCash: AssignmentCash;
  events: EventRow[];
}

/** 财报/除息日历 — the gap risk a short seller cares about most. */
function EventsPanel({ events }: { events: EventRow[] }) {
  if (!events.length) return null;
  return (
    <div style={{ padding: "16px 18px", borderBottom: "1px solid var(--line)" }}>
      <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
        财报 / 除息日历
      </span>
      <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 8 }}>
        {events.map((e, i) => (
          <div
            key={`${e.t}-${e.type}-${i}`}
            title={e.note}
            style={{ display: "flex", alignItems: "baseline", gap: 8, cursor: "help" }}
          >
            <span style={{ fontSize: 10 }}>{e.icon}</span>
            <span style={{ font: "700 12px 'Space Grotesk'", minWidth: 46 }}>{e.t}</span>
            <span className="mono" style={{ fontSize: 10, color: "var(--gray)", flex: 1 }}>{e.type}</span>
            <span
              className="mono"
              style={{
                fontSize: 10,
                fontWeight: 600,
                padding: "2px 6px",
                borderRadius: 4,
                color: e.accent,
                border: `1px solid ${e.accent}44`,
                background: `${e.accent}14`,
              }}
            >
              {e.tag}
            </span>
          </div>
        ))}
      </div>
      <div className="mono" style={{ marginTop: 10, fontSize: 8.5, color: "var(--dim)", lineHeight: 1.6 }}>
        红=财报在到期前(跳空风险) · 金=短CALL除息前(早指派风险) · 悬停看说明
      </div>
    </div>
  );
}

/** 接货现金准备 — 缺口是"要不要现在动手"的那个数,所以给它独立面板。 */
function AssignmentCashPanel({ ac }: { ac: AssignmentCash }) {
  return (
    <div style={{ padding: "16px 18px", borderBottom: "1px solid var(--line)" }}>
      <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
        接货现金准备
      </span>
      <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 8 }}>
        {ac.rows.map((r) => (
          <div
            key={r.label}
            title={r.hint}
            style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: 8, cursor: "help" }}
          >
            <span className="mono" style={{ fontSize: 11, color: "var(--sub)" }}>{r.label}</span>
            <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: r.color }}>{r.value}</span>
          </div>
        ))}
      </div>
      <div
        className="mono"
        style={{
          marginTop: 12,
          padding: "7px 9px",
          borderRadius: 6,
          background: "#0f151c",
          fontSize: 10.5,
          fontWeight: 600,
          color: ac.verdictColor,
        }}
      >
        {ac.verdict}
      </div>
    </div>
  );
}

function StressPanel({ stress }: { stress: Stress }) {
  return (
    <div style={{ padding: "16px 18px", borderBottom: "1px solid var(--line)" }}>
      <span style={{ font: "600 11px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
        下跌情景压力测试
      </span>
      {stress.available ? (
        <>
          <div style={{ marginTop: 12, display: "flex", flexDirection: "column", gap: 8 }}>
            {stress.rows.map((r) => (
              <div key={r.label} style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: 8 }}>
                <span className="mono" style={{ fontSize: 11, color: "var(--sub)" }}>{r.label}</span>
                <span style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
                  <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: r.color }}>{r.pnl}</span>
                  <span className="mono" style={{ fontSize: 10, color: r.color, minWidth: 46, textAlign: "right" }}>{r.pct}</span>
                </span>
              </div>
            ))}
          </div>
          <div className="mono" style={{ marginTop: 10, fontSize: 8.5, color: "var(--dim)", lineHeight: 1.6 }}>
            {stress.note}
          </div>
        </>
      ) : (
        <div className="mono" style={{ marginTop: 10, fontSize: 10.5, color: "var(--mute)" }}>{stress.note}</div>
      )}
    </div>
  );
}

export default function RightRail({ premAccum, distributions, equity, ledger, stress, assignmentCash, events }: Props) {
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
        <div className="mono" style={{ marginTop: 10, fontSize: 9.5, color: "var(--dim)" }}>每日已实现</div>
        <DailyBarChart daily={premAccum.daily} height={80} empty="多记录几天后开始绘制" />
        <div className="mono" style={{ marginTop: 8, fontSize: 10, color: "var(--mute)" }}>
          {premAccum.note}
        </div>
      </div>

      {/* equity curves (net value + premium) — under 权利金累计 */}
      <EquityCurve equity={equity} />

      {/* downside scenario stress test */}
      <EventsPanel events={events} />
      <AssignmentCashPanel ac={assignmentCash} />
      <StressPanel stress={stress} />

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

      {/* realized premium by symbol — moved under the distribution charts */}
      <Ledger ledger={ledger} />
    </div>
  );
}
