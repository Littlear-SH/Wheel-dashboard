export type DeckKey = "wheel" | "intraday";

interface Props {
  deck: DeckKey;
  onDeck: (d: DeckKey) => void;
  source: string;
  accountId: string;
  status: string;
  asOf?: string; // snapshot date (freshness)
  tpPct?: number; // wheel deck only — shows the take-profit badge
}

const DECKS: { key: DeckKey; name: string; accent: string; tag: string }[] = [
  { key: "wheel", name: "WHEEL", accent: "var(--green)", tag: "卖方权利金 · 止盈管理台" },
  { key: "intraday", name: "INTRADAY", accent: "var(--blue)", tag: "日内 / 对冲 · 交易记录台" },
];

export default function TopBar({ deck, onDeck, source, accountId, status, asOf, tpPct }: Props) {
  const active = DECKS.find((d) => d.key === deck) ?? DECKS[0];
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
      <div style={{ display: "flex", alignItems: "center", gap: 16, flexWrap: "wrap" }}>
        {/* deck switcher */}
        <div style={{ display: "flex", gap: 4, padding: 3, borderRadius: 9, background: "#0b0f14", border: "1px solid var(--border)" }}>
          {DECKS.map((d) => {
            const on = d.key === deck;
            return (
              <button
                key={d.key}
                onClick={() => onDeck(d.key)}
                style={{
                  font: "700 12px 'Space Grotesk'",
                  letterSpacing: ".1em",
                  padding: "6px 12px",
                  borderRadius: 6,
                  cursor: "pointer",
                  border: "none",
                  background: on ? "#1a2230" : "transparent",
                  color: on ? "var(--text)" : "var(--mute)",
                }}
              >
                {d.name}
                <span style={{ color: on ? d.accent : "var(--dim)" }}>DECK</span>
              </button>
            );
          })}
        </div>
        <span className="mono" style={{ fontSize: 11, color: "var(--dim)", letterSpacing: ".05em" }}>
          {active.tag}
        </span>
        <span
          className="mono"
          title={`数据源:${source}`}
          style={{
            fontSize: 9,
            padding: "2px 7px",
            borderRadius: 4,
            border: "1px solid var(--border)",
            color: source === "ibkr" ? "var(--teal)" : "var(--mute)",
            background: source === "ibkr" ? "#0f2320" : "#12181f",
          }}
        >
          {source === "ibkr" ? "IBKR 实盘" : "演示数据"}
          {accountId && accountId !== "DEMO" ? ` · ${accountId}` : ""}
        </span>
        {asOf && (
          <span className="mono" style={{ fontSize: 9, color: "var(--dim)" }}>数据截至 {asOf}</span>
        )}
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
        {deck === "wheel" && tpPct != null && (
          <div style={{ display: "flex", alignItems: "center", gap: 8 }} title={`固定 ${tpPct}% 止盈`}>
            <span style={{ font: "500 10px 'JetBrains Mono'", color: "var(--mute)" }}>止盈线</span>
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
              固定 {tpPct}%
            </span>
          </div>
        )}
        <div style={{ display: "flex", alignItems: "center", gap: 7, font: "500 11px 'JetBrains Mono'", color: "var(--green)" }}>
          <span style={{ width: 7, height: 7, borderRadius: "50%", background: "var(--green)", boxShadow: "0 0 8px var(--green)" }} />
          {status}
        </div>
      </div>
    </div>
  );
}
