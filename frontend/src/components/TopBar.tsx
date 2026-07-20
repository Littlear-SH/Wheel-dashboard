import type { Meta } from "../types";

interface Props {
  meta: Meta;
}

export default function TopBar({ meta }: Props) {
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
        <div
          style={{ display: "flex", alignItems: "center", gap: 8 }}
          title={`固定 ${meta.tpPct}% 止盈;短时间已获高收益(≥${meta.earlyFloorPct}% 且效率跑赢时间)则提示提前止盈`}
        >
          <span style={{ font: "500 10px 'JetBrains Mono'", color: "var(--mute)" }}>
            止盈线
          </span>
          <span
            className="mono"
            style={{
              font: "600 10px 'JetBrains Mono'",
              padding: "5px 11px",
              borderRadius: 6,
              background: "#12261a",
              color: "var(--green)",
              border: "1px solid #1c5a30",
            }}
          >
            固定 {meta.tpPct}%
          </span>
          <span
            className="mono"
            style={{ fontSize: 9, color: "var(--dim)", letterSpacing: ".03em" }}
          >
            · ≥{meta.earlyFloorPct}% 高效则提前止盈 ★
          </span>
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
