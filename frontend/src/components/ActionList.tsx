import { useState } from "react";
import type { ActionRow } from "../types";

const PRIO_LABEL: Record<number, string> = {
  1: "接货风险",
  2: "管理窗口",
  3: "可止盈",
  4: "观察",
};

/** 今日待处理 — the deck shows state; this says what to do about it.
 *  Ranked: assignment risk → roll window → take profit → watch. */
export default function ActionList({ actions }: { actions: ActionRow[] }) {
  const [all, setAll] = useState(false);
  if (!actions.length) return null;

  const urgent = actions.filter((a) => a.prio <= 2);
  const shown = all ? actions : actions.slice(0, 6);
  const totalAtRisk = urgent.reduce((s, a) => s + a.amount, 0);

  return (
    <div style={{ borderBottom: "1px solid var(--line)" }}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          flexWrap: "wrap",
          gap: 10,
          padding: "14px 20px 10px",
        }}
      >
        <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          今日待处理{" "}
          <span className="mono" style={{ color: "var(--dim)", fontWeight: 400 }}>
            · {actions.length} 条
            {urgent.length > 0 && (
              <>
                {" · 紧急 "}
                <span style={{ color: "var(--gold)" }}>
                  {urgent.length} 条 / ${Math.round(totalAtRisk).toLocaleString("en-US")}
                </span>
              </>
            )}
          </span>
        </span>
        {actions.length > 6 && (
          <button
            onClick={() => setAll((v) => !v)}
            style={{
              font: "600 10px 'JetBrains Mono'",
              padding: "4px 9px",
              borderRadius: 6,
              cursor: "pointer",
              background: "#12181f",
              color: "var(--gray)",
              border: "1px solid var(--border)",
            }}
          >
            {all ? "收起" : `全部 ${actions.length}`}
          </button>
        )}
      </div>

      <div className="xscroll">
        <div style={{ minWidth: 660 }}>
          {shown.map((a, i) => (
            <div
              key={`${a.t}-${a.contract}-${i}`}
              style={{
                display: "grid",
                gridTemplateColumns: "96px 118px 108px 1fr 92px",
                alignItems: "center",
                gap: 10,
                padding: "10px 20px",
                borderTop: "1px solid var(--line-2)",
              }}
            >
              <span style={{ display: "flex", alignItems: "baseline", gap: 5 }}>
                <span style={{ color: a.color, fontSize: 9 }}>●</span>
                <span style={{ font: "700 13px 'Space Grotesk'" }}>{a.t}</span>
              </span>
              <span className="mono" style={{ fontSize: 10, color: "var(--gray)" }}>{a.contract}</span>
              <span
                className="mono"
                title={PRIO_LABEL[a.prio]}
                style={{
                  fontSize: 10,
                  fontWeight: 600,
                  padding: "3px 7px",
                  borderRadius: 5,
                  textAlign: "center",
                  color: a.color,
                  border: `1px solid ${a.color}44`,
                  background: `${a.color}14`,
                }}
              >
                {a.action}
              </span>
              <span className="mono" style={{ fontSize: 10, color: "var(--mute)" }}>{a.reason}</span>
              <span
                className="mono"
                style={{ fontSize: 11, fontWeight: 600, textAlign: "right", color: "var(--sub)" }}
              >
                {a.amountText}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
