import { useEffect, useState } from "react";
import { fetchDashboard } from "./lib/api";
import type { Dashboard } from "./types";
import TopBar from "./components/TopBar";
import { AllocationStrip, GreeksStrip, KpiStrip } from "./components/Strips";
import PositionsTable from "./components/PositionsTable";
import RightRail from "./components/RightRail";
import LeapTable from "./components/LeapTable";
import CostBasisTable from "./components/CostBasisTable";
import EquityCurve from "./components/EquityCurve";
import Ledger from "./components/Ledger";
import ApiMapping from "./components/ApiMapping";

export default function App() {
  const [tp, setTp] = useState(50);
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fetchDashboard(tp)
      .then((d) => {
        if (!cancelled) {
          setData(d);
          setError(null);
        }
      })
      .catch((e: Error) => {
        if (!cancelled) setError(e.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [tp]);

  if (error) {
    return (
      <div className="page">
        <div className="deck errbox">加载失败:{error}</div>
      </div>
    );
  }
  if (!data) {
    return (
      <div className="page">
        <div className="deck loading">加载中…</div>
      </div>
    );
  }

  return (
    <div className="page">
      <div className="deck">
        <TopBar meta={data.meta} onTpChange={setTp} />

        {data.meta.warning && (
          <div
            className="mono"
            style={{
              padding: "8px 22px",
              fontSize: 10.5,
              color: "var(--gold)",
              background: "#241d10",
              borderBottom: "1px solid var(--line)",
            }}
          >
            ⚠ {data.meta.warning}
          </div>
        )}

        <KpiStrip kpis={data.kpis} />
        <AllocationStrip alloc={data.stratAlloc} />
        <GreeksStrip greeks={data.greeks} />

        <div className="deck-body">
          <PositionsTable positions={data.positions} counts={data.stratCounts} tpPct={data.meta.tpPct} />
          <RightRail
            premAccum={data.premAccum}
            alerts={data.alerts}
            alertCount={data.alertCount}
            events={data.events}
          />
        </div>

        <LeapTable leaps={data.leaps} />
        <CostBasisTable holdings={data.holdings} />
        <EquityCurve equity={data.equity} />
        <Ledger ledger={data.ledger} />
        <ApiMapping rows={data.apiRows} />
      </div>

      {loading && (
        <div
          className="mono"
          style={{
            position: "fixed",
            bottom: 16,
            right: 16,
            fontSize: 10,
            color: "var(--mute)",
            background: "var(--panel-2)",
            border: "1px solid var(--border)",
            padding: "6px 12px",
            borderRadius: 6,
          }}
        >
          更新中…
        </div>
      )}
    </div>
  );
}
