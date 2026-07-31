import { useEffect, useState } from "react";
import { fetchDashboard, fetchIntraday } from "./lib/api";
import type { Dashboard, IntradayDeck as IntradayData } from "./types";
import TopBar, { type DeckKey } from "./components/TopBar";
import { AllocationStrip, GreeksStrip, HealthStrip, KpiStrip } from "./components/Strips";
import PositionsTable from "./components/PositionsTable";
import RightRail from "./components/RightRail";
import LeapTable from "./components/LeapTable";
import CostBasisTable from "./components/CostBasisTable";
import ApiMapping from "./components/ApiMapping";
import IntradayDeck from "./components/IntradayDeck";
import { useIsMobile } from "./lib/useIsMobile";
import DataHealth from "./components/DataHealth";
import ActionList from "./components/ActionList";

export default function App() {
  const [deck, setDeck] = useState<DeckKey>("wheel");
  const [wheel, setWheel] = useState<Dashboard | null>(null);
  const [intra, setIntra] = useState<IntradayData | null>(null);
  const [wheelErr, setWheelErr] = useState<string | null>(null);
  const [intraErr, setIntraErr] = useState<string | null>(null);

  useEffect(() => {
    fetchDashboard().then(setWheel).catch((e: Error) => setWheelErr(e.message));
  }, []);

  useEffect(() => {
    if (deck === "intraday" && !intra && !intraErr) {
      fetchIntraday().then(setIntra).catch((e: Error) => setIntraErr(e.message));
    }
  }, [deck, intra, intraErr]);

  const m = deck === "wheel" ? wheel?.meta : intra?.meta;
  const activeErr = deck === "wheel" ? wheelErr : intraErr;
  const activeData = deck === "wheel" ? wheel : intra;
  const warning = deck === "wheel" ? wheel?.meta.warning : intra?.meta.warning;

  return (
    <div className="page">
      <div className="deck">
        <TopBar
          deck={deck}
          onDeck={setDeck}
          source={m?.source ?? "…"}
          accountId={m?.accountId ?? ""}
          status={m?.status ?? "加载中"}
          asOf={(m as { asOf?: string } | undefined)?.asOf}
          tpPct={wheel?.meta.tpPct}
        />

        {m?.dataHealth && <DataHealth rows={m.dataHealth} />}

        {warning && (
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
            ⚠ {warning}
          </div>
        )}

        {activeErr && !activeData && <div className="errbox">加载失败:{activeErr}</div>}
        {!activeErr && !activeData && <div className="loading">加载中…</div>}

        {deck === "wheel" && wheel && <WheelBody data={wheel} />}
        {deck === "intraday" && intra && (
          <IntradayDeck
            data={intra}
            onSweep={() => fetchIntraday().then(setIntra).catch(() => {})}
          />
        )}
      </div>
    </div>
  );
}

function WheelBody({ data }: { data: Dashboard }) {
  const isMobile = useIsMobile();
  return (
    <>
      <KpiStrip kpis={data.kpis} />
      <AllocationStrip alloc={data.stratAlloc} />
      <GreeksStrip greeks={data.greeks} />
      <HealthStrip items={data.health} />

      <ActionList actions={data.actions} />

      <div className="deck-body">
        <div className="deck-main">
          <PositionsTable positions={data.positions} counts={data.stratCounts} tpPct={data.meta.tpPct} />
          <LeapTable leaps={data.leaps} />
          <CostBasisTable holdings={data.holdings} />
        </div>
        <RightRail
          premAccum={data.premAccum}
          distributions={data.distributions}
          equity={data.equity}
          ledger={data.ledger}
          stress={data.stress}
          assignmentCash={data.assignmentCash}
          events={data.events}
        />
      </div>

      {!isMobile && <ApiMapping rows={data.apiRows} />}
    </>
  );
}
