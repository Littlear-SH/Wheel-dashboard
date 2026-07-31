import type { DataHealthRow } from "../types";

/** Per-account refresh status. Deliberately always visible: a failed pull leaves
 *  the previous snapshot in place, so the deck can look perfectly current while
 *  actually being days behind. This is the one place that tells the truth. */
export default function DataHealth({ rows }: { rows: DataHealthRow[] }) {
  if (!rows.length) return null;
  const bad = rows.filter((r) => !r.ok);
  return (
    <div
      style={{
        display: "flex",
        alignItems: "center",
        flexWrap: "wrap",
        gap: "6px 18px",
        padding: "7px 22px",
        borderBottom: "1px solid var(--line)",
        background: bad.length ? "#1c1416" : "transparent",
      }}
    >
      <span
        className="mono"
        style={{ fontSize: 8.5, color: "var(--dim)", letterSpacing: ".06em", textTransform: "uppercase" }}
      >
        数据状态
      </span>

      {rows.map((r) => (
        <span
          key={r.account}
          className="mono"
          title={
            r.ok
              ? `最后成功拉取 ${r.at}`
              : `${r.error}\n上次成功:${r.lastOk || "—"}`
          }
          style={{ display: "inline-flex", alignItems: "baseline", gap: 6, fontSize: 10, cursor: "help" }}
        >
          <span style={{ color: r.color }}>●</span>
          <span style={{ color: "var(--gray)" }}>{r.account}</span>
          <span style={{ color: "var(--sub)" }}>{r.statementDate}</span>
          <span style={{ color: r.color, fontWeight: 600 }}>{r.status}</span>
          {r.ok && <span style={{ color: "var(--dim)" }}>· {r.positions} 持仓</span>}
        </span>
      ))}

      {bad.length > 0 && (
        <span className="mono" style={{ fontSize: 9.5, color: "var(--gold)" }}>
          ⚠ {bad[0].error}
        </span>
      )}
    </div>
  );
}
