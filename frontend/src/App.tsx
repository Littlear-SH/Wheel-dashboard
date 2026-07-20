import { useEffect, useState } from "react";
import { fetchDashboard } from "./lib/api";
import type { Dashboard } from "./types";
import TopBar from "./components/TopBar";
import { AllocationStrip, GreeksStrip, KpiStrip } from "./components/Strips";
import PositionsTable from "./components/PositionsTable";
import RightRail from "./components/RightRail";
import LeapTable from "./components/LeapTable";
import OthersTable from "./components/OthersTable";
import CostBasisTable from "./components/CostBasisTable";
import EquityCurve from "./components/EquityCurve";
import Ledger from "./components/Ledger";
import ApiMapping from "./components/ApiMapping";

export default function App() {
  const [data, setData] = useState<Dashboard | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchDashboard()
      .then((d) => {
        if (!cancelled) {
          setData(d);
          setError(null);
        }
      })
      .catch((e: Error) => {
        if (!cancelled) setError(e.message);
      });
    return () => {
      cancelled = true;
    };
  }, []);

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
        <TopBar meta={data.meta} />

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
        <OthersTable others={data.others} />
        <CostBasisTable holdings={data.holdings} />
        <EquityCurve equity={data.equity} />
        <Ledger ledger={data.ledger} />
        <ApiMapping rows={data.apiRows} />
      </div>
    </div>
  );
}
