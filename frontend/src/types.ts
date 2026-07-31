// View-model types mirroring the backend build_dashboard() response.

/** Per-account outcome of the last data refresh — "can I trust these numbers?" */
export interface DataHealthRow {
  account: string;
  statementDate: string;
  positions: number;
  at: string;
  lastOk: string;
  ok: boolean;
  error: string;
  status: string;
  color: string;
}

/** 财报/除息提醒 — one row per (held name, upcoming event), soonest first. */
export interface EventRow {
  t: string;
  icon: string;
  type: string;
  day: number;
  tag: string;
  note: string;
  accent: string;
}

/** 今日待处理 — one ranked to-do per leg that needs a decision. */
export interface ActionRow {
  t: string;
  contract: string;
  capText: string;
  dteText: string;
  deltaText: string;
  amountText: string;
  amount: number;
  prio: number;
  action: string;
  color: string;
  reason: string;
}

export interface AssignmentCashRow {
  label: string;
  value: string;
  color: string;
  hint: string;
}

/** 接货现金准备 — how much cash a near-term assignment needs vs what's on hand. */
export interface AssignmentCash {
  rows: AssignmentCashRow[];
  verdict: string;
  verdictColor: string;
  gap: number;
}

export interface Meta {
  source: string;
  accountId: string;
  status: string;
  tpPct: number; // fixed take-profit target (50)
  earlyFloorPct: number; // early-take-profit floor (40)
  greeksAvailable: boolean;
  asOf?: string; // snapshot capture date (freshness)
  warning?: string;
  dataHealth?: DataHealthRow[];
}

export interface Kpi {
  label: string;
  value: string;
  sub: string;
  subColor: string;
  color: string;
  bg: string;
}

export interface StratAlloc {
  name: string;
  sub: string;
  mainLabel: string;
  main: string;
  foot: string;
  color: string;
  pct: string;
  pctW: string;
  coverLabel: string;
  coverW: string;
  coverColor: string;
}

export interface Greek {
  label: string;
  value: string;
  sub: string;
  color: string;
}

export interface HealthItem {
  label: string;
  value: string;
  target: string;
  status: string;
  color: string;
}

export interface Position {
  t: string;
  strat: string;
  group: string;
  kind: string;
  hasEvent: boolean;
  evLabel: string;
  evColor: string;
  evBg: string;
  evBd: string;
  stratBadge: string;
  stratColor: string;
  stratBg: string;
  stratBd: string;
  kindColor: string;
  contractText: string;
  capW: string;
  capColor: string;
  capText: string;
  capTextColor: string;
  tpLineW: string;
  timeW: string | null;
  collectedText: string;
  collectedColor: string;
  entryText: string;
  timeText: string;
  dteLeftText: string;
  dteColor: string;
  sigLabel: string;
  sigBg: string;
  sigTxt: string;
  sigBd: string;
  annText: string;
  annColor: string;
  deltaText: string;
  thetaText: string;
  thetaColor: string;
  capNum: number;
  dteNum: number;
}

export interface Alert {
  t: string;
  contract: string;
  cap: string;
  accent: string;
  reason: string;
}

export interface EventItem {
  t: string;
  icon: string;
  type: string;
  day: number;
  tag: string;
  note: string;
  accent: string;
}

export interface Leap {
  t: string;
  contract: string;
  meta: string;
  cost: string;
  now: string;
  pl: string;
  plColor: string;
  plW: string;
  extrinsic: string;
  theta: string;
  roll: boolean;
  rollColor: string;
  dteColor: string;
  covered: boolean;
  uncovered: boolean;
  tag: string;
  tagBg: string;
  tagTx: string;
  tagBd: string;
  shText: string;
  shColor: string;
  sigL: string;
  sigBg: string;
  sigTx: string;
  sigBd: string;
  beText: string;
  safeL: string;
  safeBg: string;
  safeTx: string;
  safeBd: string;
}

export interface Holding {
  t: string;
  sh: string;
  origText: string;
  effText: string;
  perShText: string;
  collectedText: string;
  lastText: string;
  barW: string;
  barColor: string;
  barLabel: string;
  statusL: string;
  statusBg: string;
  statusTx: string;
  statusBd: string;
  beText: string;
}

export interface Equity {
  eqLine: string;
  premLine: string;
  eqArea: string;
  months: string[];
  grid: { y: number }[];
  eqLabel: string;
  premLabel: string;
  eqName: string;
  premName: string;
  eqTop: string;
  eqBot: string;
  premTop: string;
  premBot: string;
  xFirst: string;
  xLast: string;
}

export interface LedgerRow {
  date: string;
  t: string;
  contract: string;
  act: string;
  type: string;
  held: string;
  kindColor: string;
  actColor: string;
  prem: string;
  premColor: string;
  ann: string;
}

export interface ApiRow {
  f: string;
  d: string;
  tradier: string;
  ib: string;
  src: string;
}

export interface PremAccum {
  headline: string;
  headlineLabel: string;
  daily: DailyChart;
  note: string;
}

export interface DistBar {
  label: string;
  value: string;
  pct: string;
  w: string;
  color: string;
}

export interface Distribution {
  title: string;
  bars: DistBar[];
}

export interface IntradaySpread {
  t: string;
  label: string;
  legs: string;
  dteText: string;
  mvText: string;
  upnlText: string;
  upnlColor: string;
}

export interface IntradayStat {
  label: string;
  value: string;
  sub: string;
  color: string;
}

export interface DailyBar {
  date: string;
  text: string;
  hFrac: number;
  up: boolean;
  color: string;
}

export interface DailyChart {
  bars: DailyBar[];
  baseline: number; // 0..1 from top where the zero line sits
  top: string;
  bottom: string;
}

export interface CumulativeCurve {
  line: string;
  area: string;
  yTop: string;
  yBot: string;
  last: string;
  xFirst: string;
  xLast: string;
  zeroFrac: number | null;
}

export interface SweepRow {
  date: string;
  amountText: string;
  accountText: string;
  note: string;
}

export interface Sweep {
  configured: boolean;
  ratioPct: number;
  principalText: string;
  accountText: string;
  baselineText: string;
  eligibleText: string;
  suggestedText: string;
  suggestedColor: string;
  totalWithdrawnText: string;
  nextBaselineText: string;
  rows: SweepRow[];
  hint: string;
}

export interface IntradayBySymbol {
  t: string;
  realizedText: string;
  realizedColor: string;
  trades: string;
}

export interface IntradayFill {
  time: string;
  t: string;
  tag: string;
  action: string;
  actionColor: string;
  desc: string;
  extra: string;
  realizedText: string;
  realizedColor: string;
}

export interface IntradayDay {
  date: string;
  /** full YYYY-MM-DD — calendar layout keys off this */
  iso: string;
  /** numeric realized P&L, for weekly subtotals */
  realized: number;
  nFills: number;
  nRound: number;
  nClose: number;
  winText: string;
  realizedText: string;
  realizedColor: string;
  legs: IntradayFill[];
}

export interface IntradayDeck {
  meta: {
    source: string;
    accountId: string;
    status: string;
    symbols: string[];
    warning?: string;
    dataHealth?: DataHealthRow[];
  };
  kpis: Kpi[];
  stats: IntradayStat[];
  openSpreads: IntradaySpread[];
  bySymbol: IntradayBySymbol[];
  daily: DailyChart;
  cumulative: CumulativeCurve;
  sweep: Sweep;
  days: IntradayDay[];
  hasData: boolean;
}

export interface StressRow {
  label: string;
  pnl: string;
  pct: string;
  color: string;
}

export interface Stress {
  available: boolean;
  note: string;
  rows: StressRow[];
}

export interface Dashboard {
  meta: Meta;
  kpis: Kpi[];
  stratAlloc: StratAlloc[];
  greeks: Greek[];
  health: HealthItem[];
  positions: Position[];
  posCount: number;
  stratCounts: Record<string, number>;
  premAccum: PremAccum;
  distributions: Distribution[];
  stress: Stress;
  assignmentCash: AssignmentCash;
  actions: ActionRow[];
  events: EventRow[];
  alerts: Alert[];
  alertCount: number;
  leaps: Leap[];
  holdings: Holding[];
  equity: Equity;
  ledger: LedgerRow[];
  apiRows: ApiRow[];
}
