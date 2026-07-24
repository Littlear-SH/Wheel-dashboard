import { useState } from "react";
import type { Position } from "../types";
import { useIsMobile } from "../lib/useIsMobile";

const COLS = "104px 210px 92px 72px 100px 58px 72px";

function MobileCard({ p }: { p: Position }) {
  return (
    <div style={{ padding: "13px 16px", borderBottom: "1px solid var(--line-2)", display: "flex", flexDirection: "column", gap: 9 }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
        <div style={{ display: "flex", alignItems: "baseline", gap: 6, flexWrap: "wrap" }}>
          <span style={{ font: "700 15px 'Space Grotesk'" }}>{p.t}</span>
          <span className="mono" style={{ fontSize: 10.5, color: p.kindColor }}>{p.contractText}</span>
          <span className="mono" style={{ fontSize: 7.5, fontWeight: 600, padding: "1px 4px", borderRadius: 3, background: p.stratBg, color: p.stratColor, border: `1px solid ${p.stratBd}` }}>
            {p.stratBadge}
          </span>
        </div>
        <span className="mono" style={{ fontSize: 9.5, fontWeight: 600, padding: "4px 8px", borderRadius: 6, background: p.sigBg, color: p.sigTxt, border: `1px solid ${p.sigBd}`, whiteSpace: "nowrap" }}>
          {p.sigLabel}
        </span>
      </div>
      {/* progress bar */}
      <div style={{ position: "relative", height: 20, borderRadius: 6, background: "var(--line-2)", overflow: "hidden", border: "1px solid #1a222b" }}>
        <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: p.capW, background: p.capColor, borderRadius: "5px 0 0 5px" }} />
        <div style={{ position: "absolute", left: p.tpLineW, top: 0, bottom: 0, borderLeft: "1px dashed rgba(255,255,255,.45)" }} />
        <span className="mono" style={{ position: "absolute", left: 8, top: "50%", transform: "translateY(-50%)", fontSize: 11, fontWeight: 600, color: p.capTextColor }}>
          {p.capText}
        </span>
      </div>
      {/* stats row */}
      <div className="mono" style={{ display: "flex", justifyContent: "space-between", gap: 6, fontSize: 11, flexWrap: "wrap" }}>
        <span style={{ color: p.collectedColor, fontWeight: 600 }}>已收 {p.collectedText}</span>
        <span style={{ color: p.dteColor }}>{p.dteLeftText}</span>
        <span style={{ color: "var(--sub)" }}>Δ {p.deltaText}</span>
        <span style={{ color: p.thetaColor, fontWeight: 600 }}>Θ {p.thetaText}</span>
      </div>
    </div>
  );
}

interface Props {
  positions: Position[];
  counts: Record<string, number>;
  tpPct: number;
}

type SortKey = "标的" | "剩余DTE" | "收取%";

export default function PositionsTable({ positions, counts, tpPct }: Props) {
  const isMobile = useIsMobile();
  const [group, setGroup] = useState("全部");
  const [sortKey, setSortKey] = useState<SortKey>("收取%");
  const [asc, setAsc] = useState(false);
  const tabs = ["全部", "卖PUT", "备兑CALL"];
  const sortKeys: SortKey[] = ["标的", "剩余DTE", "收取%"];

  const rows = positions
    .filter((p) => group === "全部" || p.group === group)
    .sort((a, b) => {
      let d = 0;
      if (sortKey === "标的") d = a.t.localeCompare(b.t);
      else if (sortKey === "剩余DTE") d = a.dteNum - b.dteNum;
      else d = a.capNum - b.capNum;
      return asc ? d : -d;
    });

  const setSort = (k: SortKey) => {
    if (k === sortKey) setAsc((v) => !v);
    else {
      setSortKey(k);
      setAsc(k === "标的" || k === "剩余DTE"); // names/DTE default ascending
    }
  };

  return (
    <div>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          padding: "14px 20px 10px",
          flexWrap: "wrap",
          gap: 10,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
            权利金持仓{" "}
            <span className="mono" style={{ color: "var(--dim)", fontWeight: 400 }}>
              · {rows.length} 合约
            </span>
          </span>
          <div style={{ display: "flex", gap: 5 }}>
            {tabs.map((k) => {
              const active = group === k;
              return (
                <button
                  key={k}
                  onClick={() => setGroup(k)}
                  style={{
                    font: "600 10px 'JetBrains Mono'",
                    padding: "4px 10px",
                    borderRadius: 6,
                    cursor: "pointer",
                    background: active ? "#12233a" : "#12181f",
                    color: active ? "var(--blue)" : "var(--gray)",
                    border: `1px solid ${active ? "#1c3a5a" : "var(--border)"}`,
                  }}
                >
                  {k} {counts[k] ?? 0}
                </button>
              );
            })}
          </div>
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <span className="mono" style={{ fontSize: 9, color: "var(--dim)", letterSpacing: ".06em", textTransform: "uppercase" }}>
            排序
          </span>
          <div style={{ display: "flex", gap: 5 }}>
            {sortKeys.map((k) => {
              const active = sortKey === k;
              return (
                <button
                  key={k}
                  onClick={() => setSort(k)}
                  style={{
                    font: "600 10px 'JetBrains Mono'",
                    padding: "4px 9px",
                    borderRadius: 6,
                    cursor: "pointer",
                    background: active ? "#12233a" : "#12181f",
                    color: active ? "var(--blue)" : "var(--gray)",
                    border: `1px solid ${active ? "#1c3a5a" : "var(--border)"}`,
                  }}
                >
                  {k} {active ? (asc ? "↑" : "↓") : ""}
                </button>
              );
            })}
          </div>
          <span className="mono" style={{ fontSize: 9, color: "var(--mute)" }}>
            {tpPct}% 止盈线
          </span>
        </div>
      </div>

      {isMobile ? (
        <div>
          {rows.map((p, i) => (
            <MobileCard key={`${p.t}-${p.contractText}-${i}`} p={p} />
          ))}
        </div>
      ) : (
      <div className="xscroll">
        <div style={{ minWidth: 748 }}>
          <div
            className="mono"
            style={{
              display: "grid",
              gridTemplateColumns: COLS,
              padding: "0 20px 8px",
              fontSize: 9.5,
              color: "var(--dim)",
              letterSpacing: ".04em",
              textTransform: "uppercase",
              borderBottom: "1px solid var(--line)",
            }}
          >
            <span>标的 / 合约</span>
            <span>权利金收取进度</span>
            <span style={{ textAlign: "right" }}>已收 / 入场</span>
            <span style={{ textAlign: "right" }}>剩余 DTE</span>
            <span style={{ textAlign: "center" }}>信号</span>
            <span style={{ textAlign: "right" }} title="每腿 Delta(Black-Scholes)">Δ</span>
            <span style={{ textAlign: "right" }} title="每腿 Theta,$/日(卖方为正)">Θ/日</span>
          </div>

          {rows.map((p, i) => (
            <div
              key={`${p.t}-${p.contractText}-${i}`}
              style={{
                display: "grid",
                gridTemplateColumns: COLS,
                padding: "13px 20px",
                borderBottom: "1px solid var(--line-2)",
                alignItems: "center",
              }}
            >
              <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
                <span style={{ font: "700 14px 'Space Grotesk'" }}>{p.t}</span>
                <div style={{ display: "flex", alignItems: "center", gap: 5, flexWrap: "wrap" }}>
                  <span className="mono" style={{ fontSize: 10, color: p.kindColor }}>{p.contractText}</span>
                  <span
                    className="mono"
                    style={{
                      fontSize: 7.5,
                      fontWeight: 600,
                      letterSpacing: ".05em",
                      padding: "1px 4px",
                      borderRadius: 3,
                      background: p.stratBg,
                      color: p.stratColor,
                      border: `1px solid ${p.stratBd}`,
                    }}
                  >
                    {p.stratBadge}
                  </span>
                  {p.hasEvent && (
                    <span
                      className="mono"
                      style={{
                        fontSize: 7.5,
                        fontWeight: 600,
                        padding: "1px 4px",
                        borderRadius: 3,
                        background: p.evBg,
                        color: p.evColor,
                        border: `1px solid ${p.evBd}`,
                      }}
                    >
                      {p.evLabel}
                    </span>
                  )}
                </div>
              </div>

              <div style={{ paddingRight: 16 }}>
                <div
                  style={{
                    position: "relative",
                    height: 22,
                    borderRadius: 6,
                    background: "var(--line-2)",
                    overflow: "hidden",
                    border: "1px solid #1a222b",
                  }}
                >
                  <div
                    style={{
                      position: "absolute",
                      left: 0,
                      top: 0,
                      bottom: 0,
                      width: p.capW,
                      background: p.capColor,
                      borderRadius: "5px 0 0 5px",
                    }}
                  />
                  <div
                    style={{
                      position: "absolute",
                      left: p.tpLineW,
                      top: 0,
                      bottom: 0,
                      width: 0,
                      borderLeft: "1px dashed rgba(255,255,255,.45)",
                      zIndex: 2,
                    }}
                  />
                  <span
                    className="mono"
                    style={{
                      position: "absolute",
                      left: 8,
                      top: "50%",
                      transform: "translateY(-50%)",
                      fontSize: 11,
                      fontWeight: 600,
                      color: p.capTextColor,
                      zIndex: 4,
                    }}
                  >
                    {p.capText}
                  </span>
                </div>
              </div>

              <div style={{ display: "flex", flexDirection: "column", gap: 2, textAlign: "right" }}>
                <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: p.collectedColor }}>
                  {p.collectedText}
                </span>
                <span className="mono" style={{ fontSize: 9.5, color: "var(--mute)" }}>入场 {p.entryText}</span>
              </div>

              <div style={{ display: "flex", flexDirection: "column", gap: 2, textAlign: "right" }}>
                <span className="mono" style={{ fontSize: 12, fontWeight: 600, color: p.dteColor }}>{p.dteLeftText}</span>
              </div>

              <div style={{ display: "flex", justifyContent: "center" }}>
                <span
                  className="mono"
                  style={{
                    fontSize: 10,
                    fontWeight: 600,
                    padding: "5px 10px",
                    borderRadius: 6,
                    background: p.sigBg,
                    color: p.sigTxt,
                    border: `1px solid ${p.sigBd}`,
                    whiteSpace: "nowrap",
                  }}
                >
                  {p.sigLabel}
                </span>
              </div>

              <div style={{ textAlign: "right" }}>
                <span className="mono" style={{ fontSize: 11.5, fontWeight: 600, color: "var(--sub)" }}>{p.deltaText}</span>
              </div>
              <div style={{ textAlign: "right" }} title={p.annText !== "—" ? `年化 ${p.annText}` : undefined}>
                <span className="mono" style={{ fontSize: 11, fontWeight: 600, color: p.thetaColor }}>{p.thetaText}</span>
              </div>
            </div>
          ))}
        </div>
      </div>
      )}
    </div>
  );
}
