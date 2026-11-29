import { dataOr, useData, type DataState } from "@/lib/data";
import { date, num, pct, plural, usd } from "@/lib/format";
import type { BacktestReport, BudgetReport, Case, ExportMeta, FunnelExport, PlaybookExport, Signal, SignalCard, TwinBuilding, TwinItem } from "@/types/backcast";

export type DeckData = {
  bt: BacktestReport;
  meta: ExportMeta | null;
  cases: Case[];
  funnel: FunnelExport[];
  budget: BudgetReport | null;
  cards: SignalCard[];
  playbooks: PlaybookExport[];
  building: TwinBuilding | null;
  items: TwinItem[];
  /** Signals of the default building, for the English text of a case quote. */
  signals: Signal[];
  vars: ReturnType<typeof vars>;
};

const done = (s: DataState<unknown>) => s.status !== "loading";

/** All export files for the deck and the cover. backtest.json is required, the rest only add slides' detail. */
export function useDeckData(): DataState<DeckData> {
  const bt = useData("backtest.json");
  const metaS = useData("meta.json");
  const casesS = useData("cases.json");
  const funnelS = useData("funnel.json");
  const budgetS = useData("budget.json");
  const cardsS = useData("cards.json");
  const pbS = useData("playbooks.json");
  const meta = dataOr(metaS, null);
  const bid = meta?.default_building;
  const buildingS = useData(bid ? (`buildings/${bid}/building.json` as const) : null);
  const itemsS = useData(bid ? (`buildings/${bid}/items.json` as const) : null);
  const signalsS = useData(bid ? (`buildings/${bid}/signals.json` as const) : null);

  const optional = [metaS, casesS, funnelS, budgetS, cardsS, pbS, ...(bid ? [buildingS, itemsS, signalsS] : [])];
  if (!done(bt) || !optional.every(done)) return { status: "loading" };
  if (bt.status !== "ready") return bt;
  const d = {
    bt: bt.data,
    meta,
    cases: dataOr(casesS, []),
    funnel: dataOr(funnelS, []),
    budget: dataOr(budgetS, null),
    cards: dataOr(cardsS, []),
    playbooks: dataOr(pbS, []),
    building: bid ? dataOr(buildingS, null) : null,
    items: bid ? dataOr(itemsS, []) : [],
    signals: bid ? dataOr(signalsS, []) : [],
  };
  return { status: "ready", data: { ...d, vars: vars(d) } };
}

// No rounding: a median of an even count can end in .5, and the slides show the value of backtest.json as it is.
export const days = (n: number | null | undefined) => num(n);

/** Placeholder values for the copy. Every number in the deck and the cover comes from here or from the files directly. */
export function vars(d: Omit<DeckData, "vars">) {
  const { bt, budget } = d;
  const o = bt.overall;
  const base = (code: string) => bt.baselines.find((b) => b.baseline === code);
  const [from, to] = bt.test_period;
  return {
    n_tenders: num(bt.n_tenders),
    n_tenders_test: num(bt.n_tenders_test),
    n_countries: num(bt.n_countries),
    n_addressable: num(bt.n_addressable),
    n_live: num(bt.n_live),
    n_live_playbooks: plural(bt.n_live, "live playbook"),
    n_proposed: num(bt.n_proposed_live),
    n_candidate: num(bt.n_candidate),
    n_retired: num(bt.n_retired),
    test_period: `${date(from)} to ${date(to)}`,
    hits: num(o.hits),
    false_alarms: num(o.false_alarms),
    pending: num(o.pending),
    precision: pct(o.precision),
    recall: pct(o.recall_addressable),
    median_lead_days: days(o.median_lead_days),
    share_over_365: pct(o.share_over_365),
    hits_missed_by_baselines: num(o.hits_missed_by_baselines),
    hit_tenders: num(base("Backcast")?.tenders_covered),
    hit_buyers: num(o.buyers),
    hit_countries: num(o.countries),
    b0_median_days: days(base("B0")?.median_lead_days),
    b1_median_days: days(base("B1")?.median_lead_days),
    b2_median_days: days(base("B2")?.median_lead_days),
    cost_per_hit: usd(bt.cost_per_hit_usd),
    cost_per_signal: usd(bt.cost_per_signal_usd),
    llm_cost_total: usd(bt.llm_cost_total_usd),
    spent_usd: usd(budget?.spent_usd),
    total_usd: usd(budget?.total_usd),
  };
}
