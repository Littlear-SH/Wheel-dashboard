import { useMemo, useState } from "react";
import type { IntradayDay } from "../types";

const FILL_COLS = "52px 120px 44px 1fr 96px";
// Trading days only — weekends are dropped from the grid, but their P&L still
// counts toward the weekly subtotal so nothing is silently lost.
const WEEKDAYS = ["一", "二", "三", "四", "五"];
const COLS = `repeat(${WEEKDAYS.length}, 1fr) 84px`;

/** Monday-based weekday index (0=Mon … 6=Sun) for a YYYY-MM-DD string. */
function dowMon(iso: string): number {
  return (new Date(`${iso}T00:00:00`).getDay() + 6) % 7;
}

function ym(iso: string): string {
  return iso.slice(0, 7);
}

function shiftMonth(month: string, delta: number): string {
  const [y, m] = month.split("-").map(Number);
  const d = new Date(y, m - 1 + delta, 1);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`;
}

function money(n: number): string {
  return (n >= 0 ? "+$" : "-$") + Math.abs(Math.round(n)).toLocaleString("en-US");
}

/** Calendar view of the intraday trade log: one page per month, a day's P&L in
 *  each cell, a weekly subtotal column, and the day's fills on click. */
export default function TradeCalendar({ days }: { days: IntradayDay[] }) {
  const byIso = useMemo(() => {
    const m: Record<string, IntradayDay> = {};
    for (const d of days) m[d.iso] = d;
    return m;
  }, [days]);

  const months = useMemo(
    () => Array.from(new Set(days.map((d) => ym(d.iso)))).sort(),
    [days],
  );
  const [month, setMonth] = useState(() => months[months.length - 1] ?? ym(new Date().toISOString()));
  const [picked, setPicked] = useState<string | null>(null);

  // build the month grid: full weeks, Monday-first, padded with blanks
  const weeks = useMemo(() => {
    const [y, m] = month.split("-").map(Number);
    const first = `${month}-01`;
    const daysInMonth = new Date(y, m, 0).getDate();
    const cells: (string | null)[] = Array(dowMon(first)).fill(null);
    for (let i = 1; i <= daysInMonth; i++) {
      cells.push(`${month}-${String(i).padStart(2, "0")}`);
    }
    while (cells.length % 7) cells.push(null);
    const out: (string | null)[][] = [];
    for (let i = 0; i < cells.length; i += 7) out.push(cells.slice(i, i + 7));
    return out;
  }, [month]);

  const monthTotal = useMemo(
    () => days.filter((d) => ym(d.iso) === month).reduce((s, d) => s + d.realized, 0),
    [days, month],
  );

  const day = picked ? byIso[picked] : null;
  const hasPrev = months.length > 0 && month > months[0];
  const hasNext = months.length > 0 && month < months[months.length - 1];

  return (
    <div>
      {/* month switcher */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "10px 20px 12px",
          gap: 10,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <NavBtn label="‹" onClick={() => setMonth((m) => shiftMonth(m, -1))} dim={!hasPrev} />
          <span style={{ font: "700 14px 'Space Grotesk'", minWidth: 92, textAlign: "center" }}>{month}</span>
          <NavBtn label="›" onClick={() => setMonth((m) => shiftMonth(m, 1))} dim={!hasNext} />
        </div>
        <span className="mono" style={{ fontSize: 11, color: "var(--mute)" }}>
          本月合计{" "}
          <span style={{ fontWeight: 600, color: monthTotal >= 0 ? "var(--green)" : "var(--red)" }}>
            {money(monthTotal)}
          </span>
        </span>
      </div>

      <div className="xscroll">
        <div style={{ minWidth: 620, padding: "0 20px 16px" }}>
          {/* weekday header + weekly-total column */}
          <div
            className="mono"
            style={{
              display: "grid",
              gridTemplateColumns: COLS,
              gap: 4,
              fontSize: 9,
              color: "var(--dim)",
              letterSpacing: ".04em",
              paddingBottom: 6,
            }}
          >
            {WEEKDAYS.map((w) => (
              <span key={w} style={{ textAlign: "center" }}>
                {w}
              </span>
            ))}
            <span style={{ textAlign: "right" }}>本周</span>
          </div>

          {weeks.map((week, wi) => {
            // subtotal spans the FULL week (incl. weekends) even though only
            // Mon–Fri get a cell — weekend fills still belong to the week.
            const weekTotal = week.reduce((s, iso) => s + (iso ? byIso[iso]?.realized ?? 0 : 0), 0);
            const weekHas = week.some((iso) => iso && byIso[iso]);
            const weekend = week.slice(5).filter((iso) => iso && byIso[iso]) as string[];
            return (
              <div
                key={wi}
                style={{
                  display: "grid",
                  gridTemplateColumns: COLS,
                  gap: 4,
                  marginBottom: 4,
                }}
              >
                {week.slice(0, WEEKDAYS.length).map((iso, di) => (
                  <DayCell
                    key={di}
                    iso={iso}
                    day={iso ? byIso[iso] : undefined}
                    active={!!iso && iso === picked}
                    onPick={setPicked}
                  />
                ))}
                <div
                  className="mono"
                  title={weekend.length ? `含周末成交:${weekend.join("、")}` : undefined}
                  style={{
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "flex-end",
                    gap: 3,
                    padding: "0 8px",
                    borderRadius: 6,
                    background: weekHas ? "#0f151c" : "transparent",
                    fontSize: 11,
                    fontWeight: 600,
                    color: !weekHas ? "var(--dim)" : weekTotal >= 0 ? "var(--green)" : "var(--red)",
                  }}
                >
                  {weekend.length > 0 && (
                    <span style={{ fontSize: 8, color: "var(--gold)" }} aria-label="含周末成交">
                      ●
                    </span>
                  )}
                  {weekHas ? money(weekTotal) : "—"}
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* picked day's fills */}
      {day && <DayDetail day={day} onClose={() => setPicked(null)} />}
      {days.length === 0 && (
        <div className="mono" style={{ padding: "16px 20px", fontSize: 11, color: "var(--mute)" }}>
          暂无日内成交
        </div>
      )}
    </div>
  );
}

function NavBtn({ label, onClick, dim }: { label: string; onClick: () => void; dim: boolean }) {
  return (
    <button
      onClick={onClick}
      style={{
        font: "600 13px 'JetBrains Mono'",
        width: 26,
        height: 26,
        borderRadius: 6,
        cursor: "pointer",
        background: "#12181f",
        color: dim ? "var(--dim)" : "var(--blue)",
        border: "1px solid var(--border)",
      }}
    >
      {label}
    </button>
  );
}

function DayCell({
  iso,
  day,
  active,
  onPick,
}: {
  iso: string | null;
  day?: IntradayDay;
  active: boolean;
  onPick: (iso: string) => void;
}) {
  if (!iso) return <div />;
  const n = Number(iso.slice(8));
  const has = !!day;
  const pnl = day?.realized ?? 0;
  // tint the cell by outcome so a month reads at a glance
  const bg = !has ? "transparent" : pnl > 0 ? "#0e2018" : pnl < 0 ? "#241417" : "#12181f";
  const bd = active ? "var(--blue)" : has ? "#1a222b" : "var(--line-2)";
  return (
    <button
      onClick={() => has && onPick(iso)}
      disabled={!has}
      title={has ? `${iso} · ${day!.nRound} 回合` : iso}
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "flex-start",
        justifyContent: "space-between",
        minHeight: 54,
        padding: "5px 6px",
        borderRadius: 6,
        background: bg,
        border: `1px solid ${bd}`,
        cursor: has ? "pointer" : "default",
        textAlign: "left",
      }}
    >
      <span className="mono" style={{ fontSize: 9.5, color: has ? "var(--sub)" : "var(--dim)" }}>
        {n}
      </span>
      {has && (
        <>
          <span
            className="mono"
            style={{ fontSize: 11, fontWeight: 600, color: day!.realizedColor, lineHeight: 1.2 }}
          >
            {day!.realizedText}
          </span>
          <span className="mono" style={{ fontSize: 8, color: "var(--dim)" }}>
            {day!.nRound} 回合
          </span>
        </>
      )}
    </button>
  );
}

function DayDetail({ day, onClose }: { day: IntradayDay; onClose: () => void }) {
  return (
    <div style={{ borderTop: "1px solid var(--line)", background: "#0b0f14" }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "11px 20px 6px",
          gap: 10,
        }}
      >
        <span style={{ font: "700 13px 'Space Grotesk'" }}>
          {day.iso}{" "}
          <span className="mono" style={{ fontSize: 10, fontWeight: 400, color: "var(--mute)" }}>
            · {day.nRound} 回合 · 平仓 {day.nClose} · {day.winText}
          </span>
        </span>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <span className="mono" style={{ fontSize: 13, fontWeight: 600, color: day.realizedColor }}>
            {day.realizedText}
          </span>
          <button
            onClick={onClose}
            style={{
              font: "600 10px 'JetBrains Mono'",
              padding: "3px 8px",
              borderRadius: 6,
              cursor: "pointer",
              background: "#12181f",
              color: "var(--gray)",
              border: "1px solid var(--border)",
            }}
          >
            收起
          </button>
        </div>
      </div>

      <div className="xscroll">
        <div style={{ minWidth: 520 }}>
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
          {day.legs.map((f, i) => (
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
              <span
                className="mono"
                style={{ fontSize: 10.5, fontWeight: 600, textAlign: "right", color: f.realizedColor }}
              >
                {f.realizedText}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
