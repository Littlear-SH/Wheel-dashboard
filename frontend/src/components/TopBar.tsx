import type { Meta } from "../types";

interface Props {
  meta: Meta;
  onTpChange: (v: number) => void;
}

export default function TopBar({ meta, onTpChange }: Props) {
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "16px 22px",
        borderBottom: "1px solid var(--line)",
        background: "linear-gradient(180deg,#0e141b,#0b0f14)",
        flexWrap: "wrap",
        gap: 12,
      }}
    >
      <div style={{ display: "flex", alignItems: "baseline", gap: 14 }}>
        <span style={{ font: "700 17px 'Space Grotesk'", letterSpacing: ".16em" }}>
          WHEEL<span style={{ color: "var(--green)" }}>DECK</span>
        </span>
        <span
          className="mono"
          style={{ fontSize: 11, color: "var(--dim)", letterSpacing: ".05em" }}
        >
          卖方权利金 · 止盈管理台
        </span>
        <span
          className="mono"
          title={`数据源:${meta.source}`}
          style={{
            fontSize: 9,
            padding: "2px 7px",
            borderRadius: 4,
            border: "1px solid var(--border)",
            color: meta.source === "ibkr" ? "var(--teal)" : "var(--mute)",
            background: meta.source === "ibkr" ? "#0f2320" : "#12181f",
          }}
        >
          {meta.source === "ibkr" ? "IBKR 实盘" : "演示数据"}
          {meta.accountId && meta.accountId !== "DEMO" ? ` · ${meta.accountId}` : ""}
        </span>
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span
            style={{ font: "500 10px 'JetBrains Mono'", color: "var(--mute)" }}
          >
            止盈线
          </span>
          <div style={{ display: "flex", gap: 4 }}>
            {meta.tpPresets.map((v) => {
              const active = meta.tpPct === v;
              return (
                <button
                  key={v}
                  onClick={() => onTpChange(v)}
                  style={{
                    font: "600 10px 'JetBrains Mono'",
                    padding: "5px 11px",
                    borderRadius: 6,
                    cursor: "pointer",
                    background: active ? "#12261a" : "#12181f",
                    color: active ? "var(--green)" : "var(--gray)",
                    border: `1px solid ${active ? "#1c5a30" : "var(--border)"}`,
                  }}
                >
                  {v}%
                </button>
              );
            })}
          </div>
        </div>
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 7,
            font: "500 11px 'JetBrains Mono'",
            color: "var(--green)",
          }}
        >
          <span
            style={{
              width: 7,
              height: 7,
              borderRadius: "50%",
              background: "var(--green)",
              boxShadow: "0 0 8px var(--green)",
            }}
          />
          {meta.status}
        </div>
      </div>
    </div>
  );
}
