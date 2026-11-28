"""Shared data contract for every workstream.

Only the lead changes this file. Table rows are flat: nested data that a table
must hold goes into a `*_json` string field. Export models (bottom of file) are
the JSON files that the UI reads from ui/public/data/.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

ValueTier = Literal["unknown", "<100k", "100k-1M", "1M-10M", ">10M"]
Family = Literal["papers_grants", "permits_construction", "minutes", "contract_clock", "remote_sensing"]
NoticeType = Literal["prior_info", "competition", "award", "modification", "cancellation", "unknown"]
BuyerType = Literal[
    "university", "research_institute", "hospital", "municipality", "region",
    "central_government", "utility", "school", "defence", "other",
]
Outcome = Literal["hit", "false_alarm", "pending"]
PlaybookStatus = Literal["candidate", "live", "retired"]
PlaybookOrigin = Literal["mined", "proposed", "human"]
DateConfidence = Literal["high", "medium", "low"]


# --------------------------------------------------------------------------- tables

class Notice(BaseModel):
    """Table `notices`. One row per notice, from the dataset or the TED API."""
    notice_ref: str                     # e.g. "ted:FI:340043-2026"
    tender_id: str                      # dataset tender_id, or "ted:<id>" for API-only notices
    notice_type: NoticeType
    published_at: date
    source: str                         # portal as in the dataset: "ted", "hilma", ...
    origin: Literal["dataset", "ted_api"]
    country: str
    language: str | None = None
    title: str
    description: str | None = None
    buyer_name: str | None = None
    buyer_raw_id: str | None = None     # buyer_id as published
    buyer_id: str | None = None         # resolved entity id (table `buyers`)
    procedure_type: str | None = None
    cpv_codes: list[str] = []
    nuts_codes: list[str] = []
    value_eur: float | None = None
    value_tier: ValueTier = "unknown"
    deadline: date | None = None
    url: str | None = None
    documents_url: str | None = None
    contract_start: date | None = None  # earliest lot start
    contract_end: date | None = None    # latest lot end
    contract_duration_days: int | None = None
    award_companies: list[str] = []
    bids_min: int | None = None         # lowest tenders_received over the awards
    eu_funds: bool | None = None
    is_framework: bool | None = None
    lots_json: str = "[]"
    awards_json: str = "[]"
    stub: bool = False                  # link-only dataset row with no own date or title


class Buyer(BaseModel):
    """Table `buyers`. One resolved buyer entity."""
    buyer_id: str
    name: str
    name_variants: list[str] = []
    reg_ids: list[str] = []
    country: str
    buyer_type: BuyerType = "other"
    n_notices: int = 0


class Procedure(BaseModel):
    """Table `procedures`. Linked notice history of one purchase."""
    procedure_id: str
    buyer_id: str | None
    country: str
    title: str
    cpv_codes: list[str] = []
    notice_refs: list[str] = []
    prior_info_ref: str | None = None
    prior_info_date: date | None = None
    call_ref: str | None = None
    call_date: date | None = None
    award_ref: str | None = None
    award_date: date | None = None
    cancellation_ref: str | None = None
    cancellation_date: date | None = None
    link_confidence: float = 1.0
    link_method: str = "tender_id"      # "tender_id" | "pin_match" | ...


class Signal(BaseModel):
    """Table `signals`. One public fact that may announce a purchase."""
    signal_id: str
    family: Family
    source: str                         # e.g. "research_fi", "openalex", "ted", "cordis"
    url: str
    public_date: date                   # date the information became public
    date_confidence: DateConfidence
    retrieved_at: datetime
    language: str
    title: str                          # short headline for the UI
    quote: str                          # exact text from the source, original language
    quote_en: str                       # English translation (same as quote if English)
    buyer_id: str | None = None
    buyer_name: str | None = None       # organisation name as written in the source
    org_unit: str | None = None
    location: str | None = None         # NUTS code or place
    country: str | None = None
    kind: str                           # e.g. "infrastructure_grant", "contract_end", "instrument_seen"
    expected_purchase: str | None = None
    cpv_guess: list[str] = []
    product_classes: list[str] = []
    value_tier: ValueTier = "unknown"
    extractor: str                      # module and prompt version
    details_json: str = "{}"            # kind-specific fields that playbook rules can read
    synthetic: bool = False


class ChainLink(BaseModel):
    signal_id: str
    lead_days: int
    score: float
    accepted: bool
    reason: str
    quote: str


class Chain(BaseModel):
    """Table `chains`. Signals found before one real tender (tender detective)."""
    chain_id: str
    tender_ref: str                     # notice_ref of the call (or prior info) that is the target
    tender_id: str
    tender_title: str
    tender_published: date
    buyer_id: str | None
    buyer_name: str | None
    country: str
    cpv_codes: list[str] = []
    purchase_kind: Literal["new", "renewal", "unknown"] = "unknown"
    links_json: str = "[]"              # list[ChainLink]
    earliest_lead_days: int | None = None
    families: list[str] = []
    explanation: str = ""
    detective_version: str = "v1"
    llm_cost_usd: float = 0.0


class Prediction(BaseModel):
    """Table `predictions`. One playbook firing as of a date."""
    prediction_id: str
    run_id: str
    playbook_id: str
    playbook_version: int
    as_of: date
    signal_ids: list[str]
    buyer_id: str | None
    buyer_name: str | None
    country: str | None
    org_unit: str | None = None
    expected_purchase: str
    cpv_prefixes: list[str]
    window_start: date
    window_end: date
    score: float
    value_tier: ValueTier = "unknown"
    outcome: Outcome | None = None
    matched_notice_ref: str | None = None
    lead_days: int | None = None


class BacktestResult(BaseModel):
    """Table `backtest_results`. Metrics for one slice of one run."""
    run_id: str
    fold: int
    period: Literal["train", "test"]
    slice_kind: Literal["overall", "playbook", "baseline", "field", "country", "supplier", "family"]
    slice_value: str
    hits: int = 0
    false_alarms: int = 0
    pending: int = 0
    precision: float | None = None
    recall_addressable: float | None = None
    median_lead_days: float | None = None
    share_over_365: float | None = None
    share_under_180: float | None = None
    buyers: int = 0
    countries: int = 0
    hits_missed_by_baselines: int = 0
    llm_cost_usd: float = 0.0
    cost_per_hit_usd: float | None = None


class BacktestRun(BaseModel):
    """Table `backtest_runs`."""
    run_id: str
    created_at: datetime
    config_json: str
    n_predictions: int
    n_tenders_test: int
    n_addressable: int
    notes: str = ""


class InstalledBase(BaseModel):
    """Table `installed_base`. An instrument seen at an organisation."""
    ib_id: str
    buyer_id: str | None
    org_name: str
    lab: str | None = None
    instrument_class: str
    brand: str | None = None
    model: str | None = None
    first_year: int
    last_year: int
    n_mentions: int = 1
    fleet_count: int = 1                # units of this brand and class at this org
    fleet_advantage: bool = False
    likely_age_years: int | None = None
    replacement_due_year: int | None = None
    evidence_json: str = "[]"           # list of {url, year, quote, source}


class PlaybookRow(BaseModel):
    """Table `playbooks`. Index of the YAML files."""
    playbook_id: str
    version: int
    status: PlaybookStatus
    origin: PlaybookOrigin
    name: str
    family: Family
    path: str
    test_hits: int = 0
    test_precision: float | None = None
    test_median_lead_days: float | None = None
    gate_passed: bool = False


class Building(BaseModel):
    """Table `buildings`."""
    building_id: str
    name: str
    buyer_id: str | None
    buyer_name: str
    country: str
    city: str | None = None
    plan_source_url: str
    plan_license: str
    project_events_json: str = "[]"


class Room(BaseModel):
    """Table `rooms`. Polygon in normalized plan coordinates (0..1, origin top left)."""
    room_id: str
    building_id: str
    floor: int
    label: str                          # as written on the plan
    room_type: str                      # taxonomy in docs/PLAYBOOK_SPEC.md
    department: str | None = None
    area_m2: float | None = None
    polygon_json: str                   # [[x, y], ...]
    source: Literal["vector", "vision", "manual_trace"]


class RoomItem(BaseModel):
    """Table `room_items`. A predicted purchase placed in a room."""
    item_id: str
    building_id: str
    room_id: str
    item_class: str                     # e.g. "biosafety_cabinet"
    label: str
    cpv_prefix: str | None = None
    playbook_id: str | None = None
    signal_ids: list[str] = []
    window_start: date | None = None
    window_end: date | None = None
    predicted_at: date | None = None
    signal_public: date | None = None
    tender_published: date | None = None
    tender_ref: str | None = None
    tender_url: str | None = None
    awarded_at: date | None = None
    winner: str | None = None
    evidence_count: int = 0             # room-to-purchase map support


class FunnelStage(BaseModel):
    stage: str
    count: int
    rule: str
    llm_cost_usd: float = 0.0


class FunnelRun(BaseModel):
    """Table `funnel_runs`."""
    run_id: str
    created_at: datetime
    kind: str                           # "backtest" | "desk" | "detective" | ...
    stages_json: str                    # list[FunnelStage]


# --------------------------------------------------------------------------- suppliers

class ProductLine(BaseModel):
    line_id: str
    name: str
    product_class: str                  # same vocabulary as Signal.product_classes
    models: list[str] = []
    key_specs: list[str] = []
    use_cases: list[str] = []
    departments: list[str] = []
    cpv_codes: list[str] = []
    keywords: dict[str, list[str]] = {}  # language code -> terms
    spec_heavy: bool = True             # K18: heavily specified product class


class KnownWin(BaseModel):
    notice_ref: str
    url: str
    buyer: str
    date: date
    title: str


class SupplierProfile(BaseModel):
    """suppliers/<supplier_id>.yaml"""
    supplier_id: str
    company: str
    website: str
    hq_country: str
    description: str
    product_lines: list[ProductLine]
    countries_served: list[str] = []
    known_wins: list[KnownWin] = []
    award_name_patterns: list[str] = []  # regexes over normalized award company names
    sources: list[str] = []
    synthetic: bool = False


# --------------------------------------------------------------------------- desk and brief

class Contact(BaseModel):
    role: str
    name: str | None = None
    source_url: str | None = None
    source_kind: str | None = None      # "paper" | "grant" | "minutes" | "notice"


class PastAward(BaseModel):
    buyer: str
    date: date
    title: str
    company: str | None
    value_eur: float | None
    value_tier: ValueTier
    url: str | None


class PriceIntel(BaseModel):
    incumbent: str | None = None
    past_awards: list[PastAward] = []
    p25_eur: float | None = None
    p50_eur: float | None = None
    p75_eur: float | None = None
    note: str = "Values are coarse: award values can be framework ceilings or placeholders."


class BidNotes(BaseModel):
    language: str
    portal: str
    local_rep_note: str | None = None


class Brief(BaseModel):
    signal_id: str
    supplier_id: str
    contacts: list[Contact] = []
    price_intel: PriceIntel = PriceIntel()
    installed_base: list[InstalledBase] = []
    talking_points: list[str] = []
    spec_gaps: list[str] = []
    questions: list[str] = []
    bid_notes: BidNotes | None = None
    llm_cost_usd: float = 0.0


class SignalCard(BaseModel):
    card_id: str
    supplier_id: str
    week: str                           # ISO week "2026-W48"
    title: str
    buyer_id: str | None
    buyer_name: str | None
    country: str | None
    org_unit: str | None = None
    expected_purchase: str
    product_line_id: str | None
    product_match_score: float
    window_start: date
    window_end: date
    value_tier: ValueTier
    playbook_id: str
    rule_text: str                      # the rule that fired, human readable
    score: float
    rank: int
    status: Literal["queued", "sent", "removed"]
    removed_reason: str | None = None
    signals: list[Signal] = []          # the chain, earliest first
    brief: Brief | None = None


# --------------------------------------------------------------------------- playbooks

class Condition(BaseModel):
    field: str
    op: Literal["in", "not_in", "eq", "neq", "gte", "lte", "contains_any", "keyword_list", "exists", "regex"]
    value: Any = None


class RuleGroup(BaseModel):
    all: list[Condition | RuleGroup] | None = None
    any: list[Condition | RuleGroup] | None = None


class Trigger(BaseModel):
    family: Family
    kinds: list[str] = []
    sources: list[str] = []
    rules: RuleGroup


class LinkSpec(BaseModel):
    buyer_from: str
    unit_from: str | None = None
    expected_purchase_from: str


class LlmStep(BaseModel):
    id: str
    tier: Literal["cheap", "strong", "vision"]
    prompt: str
    output_schema: str


class Window(BaseModel):
    min_days: int
    max_days: int
    typical_days: int


class ScoreAdd(BaseModel):
    when: str                           # expression language, see docs/PLAYBOOK_SPEC.md
    value: float


class Score(BaseModel):
    base: float
    add: list[ScoreAdd] = []


class PeriodStats(BaseModel):
    hits: int = 0
    false_alarms: int = 0
    pending: int = 0
    precision: float | None = None
    median_lead_days: float | None = None
    share_over_365: float | None = None
    share_under_180: float | None = None
    buyers: int = 0
    countries: int = 0
    hits_missed_by_baselines: int = 0
    cost_per_hit_usd: float | None = None


class GateCheck(BaseModel):
    name: str
    passed: bool
    value: Any = None
    threshold: Any = None


class PlaybookBacktest(BaseModel):
    run_id: str | None = None
    train: PeriodStats = PeriodStats()
    test: PeriodStats = PeriodStats()
    fold2_test: PeriodStats = PeriodStats()
    gate: list[GateCheck] = []
    gate_passed: bool = False
    consecutive_fails: int = 0


class Fields(BaseModel):
    cpv_prefixes: list[str] = []
    buyer_types: list[BuyerType] = []


class Playbook(BaseModel):
    """playbooks/<status>/<id>.yaml. JSON schema: docs/playbook.schema.json"""
    id: str
    version: int
    status: PlaybookStatus
    origin: PlaybookOrigin
    name: str
    fields: Fields
    countries: Literal["all"] | list[str] = "all"
    trigger: Trigger
    link: LinkSpec
    llm_steps: list[LlmStep] = []
    window: Window
    score: Score
    expected_cpv_prefixes: list[str] = []   # what the predicted tender looks like
    suppliers_served: list[str] = []
    backtest: PlaybookBacktest = PlaybookBacktest()
    retired_reason: str | None = None


# --------------------------------------------------------------------------- exports (ui/public/data)

class CaseEvent(BaseModel):
    date: date
    kind: Literal["signal", "tender", "award", "construction", "prior_info", "grant", "paper", "press"]
    title: str
    url: str
    source: str
    quote: str | None = None
    found_by: str | None = None          # playbook or detective step that found it
    signal_id: str | None = None
    notice_ref: str | None = None
    verified: bool = True


class Case(BaseModel):
    """cases/<case_id>.yaml and cases.json"""
    case_id: str
    title: str
    summary: str
    buyer_name: str
    country: str
    events: list[CaseEvent]
    lead_days: int | None = None
    playbook_ids: list[str] = []
    building_id: str | None = None
    corrections: list[str] = []          # facts from the spec that did not hold


class TwinFloor(BaseModel):
    floor: int
    name: str
    elevation_m: float
    plan_image: str                      # path relative to the building folder
    ink_image: str
    walls_image: str
    width_px: int
    height_px: int
    meters_per_unit: float | None = None  # plan width in meters, if known


class TwinRoom(BaseModel):
    room_id: str
    floor: int
    label: str
    room_type: str
    department: str | None = None
    area_m2: float | None = None
    height_m: float = 3.2
    polygon: list[list[float]]           # normalized [[x, y], ...]


class TwinBuilding(BaseModel):
    """buildings/<id>/building.json"""
    building_id: str
    name: str
    buyer_name: str
    country: str
    city: str | None = None
    plan_source_url: str
    plan_license: str
    floors: list[TwinFloor]
    rooms: list[TwinRoom]


class TwinItemTimeline(BaseModel):
    predicted_at: date | None = None
    signal_public: date | None = None
    tender_published: date | None = None
    tender_ref: str | None = None
    tender_url: str | None = None
    awarded_at: date | None = None
    winner: str | None = None


class TwinItem(BaseModel):
    """buildings/<id>/items.json is list[TwinItem]"""
    item_id: str
    room_id: str
    item_class: str
    label: str
    playbook_id: str | None = None
    signal_ids: list[str] = []
    window_start: date | None = None
    window_end: date | None = None
    supplier_id: str | None = None
    product_line_id: str | None = None
    timeline: TwinItemTimeline


class TwinEvent(BaseModel):
    """buildings/<id>/events.json is list[TwinEvent]"""
    date: date
    kind: Literal["signal", "tender", "award", "construction", "prior_info"]
    title: str
    url: str
    room_ids: list[str] = []
    item_ids: list[str] = []


class BudgetLine(BaseModel):
    workstream: str
    step: str
    model: str
    calls: int
    cost_usd: float


class BudgetReport(BaseModel):
    total_usd: float
    spent_usd: float
    remaining_usd: float
    stop_usd: float
    lines: list[BudgetLine] = []


class BaselineRow(BaseModel):
    baseline: Literal["B0", "B1", "B2", "Backcast"]
    name: str
    tenders_covered: int
    median_lead_days: float | None
    share_over_365: float | None
    share_under_180: float | None


class BacktestReport(BaseModel):
    """backtest.json. Every number in the deck, video, cover and description comes from here."""
    run_id: str
    generated_at: datetime
    train_period: list[date]
    test_period: list[date]
    n_tenders: int                       # tenders in the dataset
    n_tenders_test: int
    n_countries: int
    n_addressable: int
    n_live: int
    n_proposed_live: int
    n_candidate: int
    n_retired: int
    overall: BacktestResult
    baselines: list[BaselineRow]
    by_playbook: list[BacktestResult]
    by_field: list[BacktestResult] = []
    by_country: list[BacktestResult] = []
    by_supplier: list[BacktestResult] = []
    by_family: list[BacktestResult] = []
    lead_days_hist: list[int] = []       # lead time of each hit, for the distribution chart
    llm_cost_total_usd: float
    cost_per_signal_usd: float | None
    cost_per_hit_usd: float | None
    cost_per_playbook_usd: float | None
    known_limits: list[str] = []


class ExportMeta(BaseModel):
    """meta.json"""
    generated_at: datetime
    version: str
    pitch: str = "We did not find one signal. We built a machine that finds and proves signals."
    dataset: dict[str, Any] = {}
    links: dict[str, str] = {}
    default_building: str | None = None
    weeks: list[str] = []
    suppliers: list[str] = []


class PlaybookExport(BaseModel):
    """playbooks.json is list[PlaybookExport]"""
    playbook: Playbook
    note_md: str
    yaml_text: str
    example_chain_ids: list[str] = []


class FunnelExport(BaseModel):
    """funnel.json is list[FunnelExport]"""
    run_id: str
    created_at: datetime
    kind: str
    stages: list[FunnelStage]
    cost_per_signal_usd: float | None = None
    cost_per_hit_usd: float | None = None


class ChainExport(BaseModel):
    """chains.json is list[ChainExport]"""
    chain: Chain
    links: list[ChainLink]
    signals: list[Signal]


EXPORT_MODELS: dict[str, Any] = {
    "meta.json": ExportMeta,
    "backtest.json": BacktestReport,
    "playbooks.json": list[PlaybookExport],
    "cards.json": list[SignalCard],
    "chains.json": list[ChainExport],
    "funnel.json": list[FunnelExport],
    "cases.json": list[Case],
    "suppliers.json": list[SupplierProfile],
    "budget.json": BudgetReport,
    "buildings/<id>/building.json": TwinBuilding,
    "buildings/<id>/items.json": list[TwinItem],
    "buildings/<id>/events.json": list[TwinEvent],
}

RuleGroup.model_rebuild()
