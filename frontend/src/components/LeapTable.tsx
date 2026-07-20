import type { Leap } from "../types";

const COLS = "76px 152px 128px 1fr 184px 156px 92px";

export default function LeapTable({ leaps }: { leaps: Leap[] }) {
  return (
    <div style={{ borderTop: "1px solid var(--line)", paddingBottom: 6 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10, padding: "14px 20px 4px", flexWrap: "wrap" }}>
        <span style={{ font: "600 12px 'Space Grotesk'", letterSpacing: ".05em", color: "var(--sub)" }}>
          LEAP 多头(含 PMCC)
        </span>
        <span
          className="mono"
          style={{
            fontSize: 9.5,
            color: "var(--green)",
            background: "#12261a",
            border: "1px solid #1c3a26",
            padding: "2px 7px",
            borderRadius: 4,
          }}
        >
          已备兑 = PMCC · 未备兑 = 纯多头 · DTE&lt;90 或 Δ&lt;0.70 提示展期
        </span>
      </div>

      <div className="xscroll">
        <div style={{ minWidth: 888 }}>
          <div
            className="mono"
            style={{
              display: "grid",
              gridTemplateColumns: COLS,
              padding: "8px 20px",
              fontSize: 9,
              color: "var(--dim)",
              letterSpacing: ".04em",
              textTransform: "uppercase",
              borderBottom: "1px solid var(--line)",
            }}
          >
            <span>标的</span>
            <span>LEAP 合约</span>
            <span>成本 → 现值</span>
            <span>浮盈</span>
            <span>备兑短腿</span>
            <span style={{ textAlign: "right" }}>盈亏平衡 · 安全</span>
            <span style={{ textAlign: "right" }}>外在 · Θ</span>
          </div>

          {leaps.map((l, i) => (
            <div
              key={`${l.t}-${i}`}
              style={{
                display: "grid",
                gridTemplateColumns: COLS,
                padding: "13px 20px",
                borderBottom: "1px solid var(--line-2)",
                alignItems: "center",
              }}
            >
              <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
                <span style={{ font: "700 14px 'Space Grotesk'" }}>{l.t}</span>
                <span
                  className="mono"
                  style={{
                    fontSize: 7.5,
                    fontWeight: 600,
                    letterSpacing: ".05em",
                    padding: "1px 4px",
                    borderRadius: 3,
                    background: l.tagBg,
                    color: l.tagTx,
                    border: `1px solid ${l.tagBd}`,
                    alignSelf: "flex-start",
                  }}
                >
                  {l.tag}
                </span>
              </div>

              <div style={{ display: "flex", flexDirection: "column", gap: 2 }}>
                <span className="mono" style={{ fontSize: 12, color: "var(--green)" }}>{l.contract}</span>
                <span className="mono" style={{ fontSize: 9.5, color: l.dteColor }}>{l.meta}</span>
              </div>

              <span className="mono" style={{ fontSize: 11, color: "var(--gray)" }}>
                {l.cost} → <span style={{ color: "var(--sub)" }}>{l.now}</span>
              </span>

              <div style={{ paddingRight: 20, display: "flex", alignItems: "center", gap: 10 }}>
                <div style={{ flex: 1, height: 8, borderRadius: 4, background: "var(--line-2)", overflow: "hidden" }}>
                  <div style={{ height: "100%", width: l.plW, background: l.plColor, borderRadius: 4 }} />
                </div>
                <span className="mono" style={{ fontSize: 10.5, fontWeight: 600, color: l.plColor, whiteSpace: "nowrap" }}>
                  {l.pl}
                </span>
              </div>

              <div style={{ paddingRight: 12, display: "flex", alignItems: "center", gap: 8 }}>
                <span className="mono" style={{ fontSize: 11, color: l.shColor }}>{l.shText}</span>
                {l.covered && (
                  <span
                    className="mono"
                    style={{
                      fontSize: 8.5,
                      fontWeight: 600,
                      padding: "2px 7px",
                      borderRadius: 5,
                      background: l.sigBg,
                      color: l.sigTx,
                      border: `1px solid ${l.sigBd}`,
                      whiteSpace: "nowrap",
                    }}
                  >
                    {l.sigL}
                  </span>
                )}
              </div>

              <div style={{ textAlign: "right" }}>
                {l.covered ? (
                  <>
                    <span className="mono" style={{ fontSize: 10.5, color: "var(--sub)" }}>{l.beText}</span>
                    <span
                      className="mono"
                      style={{
                        fontSize: 8.5,
                        fontWeight: 600,
                        padding: "2px 7px",
                        borderRadius: 5,
                        background: l.safeBg,
                        color: l.safeTx,
                        border: `1px solid ${l.safeBd}`,
                        marginLeft: 6,
                        whiteSpace: "nowrap",
                      }}
                    >
                      {l.safeL}
                    </span>
                  </>
                ) : (
                  <span className="mono" style={{ fontSize: 10, color: "var(--dim)" }}>未备兑 · 可写短腿</span>
                )}
              </div>

              <div style={{ textAlign: "right" }}>
                <div className="mono" style={{ fontSize: 10.5, color: "var(--sub)" }}>
                  {l.extrinsic} <span style={{ color: l.rollColor }}>{l.theta}</span>
                </div>
                {l.roll && <span className="mono" style={{ fontSize: 9, color: "var(--gold)" }}>展期提醒</span>}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
