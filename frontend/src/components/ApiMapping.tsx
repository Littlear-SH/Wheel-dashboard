import { useState } from "react";
import type { ApiRow } from "../types";

const COLS = "150px 1.1fr 1.3fr 1.3fr 92px";

export default function ApiMapping({ rows }: { rows: ApiRow[] }) {
  const [open, setOpen] = useState(false);

  return (
    <div style={{ borderTop: "1px solid var(--line)" }}>
      <div
        onClick={() => setOpen((o) => !o)}
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "15px 20px",
          cursor: "pointer",
        }}
      >
        <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          {open ? "▾" : "▸"} 券商 API 字段映射
        </span>
        <span className="mono" style={{ fontSize: 10, color: "var(--mute)" }}>
          面板字段 ↔ Tradier / IBKR · 点击展开
        </span>
      </div>

      {open && (
        <div style={{ padding: "0 20px 20px" }} className="xscroll">
          <div style={{ minWidth: 720 }}>
            <div
              className="mono"
              style={{
                display: "grid",
                gridTemplateColumns: COLS,
                padding: "0 12px 8px",
                fontSize: 9,
                color: "var(--dim)",
                letterSpacing: ".04em",
                textTransform: "uppercase",
                borderBottom: "1px solid var(--line)",
              }}
            >
              <span>面板字段</span>
              <span>含义</span>
              <span>Tradier</span>
              <span>IBKR (TWS API)</span>
              <span style={{ textAlign: "right" }}>来源</span>
            </div>
            {rows.map((a) => (
              <div
                key={a.f}
                style={{
                  display: "grid",
                  gridTemplateColumns: COLS,
                  padding: "9px 12px",
                  borderBottom: "1px solid var(--line-2)",
                  alignItems: "center",
                }}
              >
                <span className="mono" style={{ fontSize: 11, color: "var(--text)" }}>{a.f}</span>
                <span className="mono" style={{ fontSize: 10.5, color: "var(--gray)" }}>{a.d}</span>
                <span className="mono" style={{ fontSize: 10.5, color: "var(--blue)" }}>{a.tradier}</span>
                <span className="mono" style={{ fontSize: 10.5, color: "var(--teal)" }}>{a.ib}</span>
                <span className="mono" style={{ fontSize: 10, textAlign: "right", color: "var(--mute)" }}>{a.src}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
