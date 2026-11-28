"""Write UI dev fixtures to ui/dev-fixtures/data/ from the pydantic export models.

For local UI checks only. The app does not import these files and Vite does not serve them.
All text is placeholder text and every signal has synthetic=True.

Run: uv run python ui/dev-fixtures/make_fixtures.py
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "engine"))

from pydantic import TypeAdapter  # noqa: E402

from backcast import models as m  # noqa: E402

OUT = Path(__file__).resolve().parent / "data"
URL = "https://example.org/fixture"
D0 = date(2024, 1, 15)


def sig(i: int, lang: str = "fi") -> m.Signal:
    fams = ["papers_grants", "permits_construction", "minutes", "contract_clock"]
    q = f"Fixture quote {i} in the source language." if lang == "en" else f"Esimerkkilainaus {i} lähdekielellä."
    return m.Signal(
        signal_id=f"sig-{i}", family=fams[i % 4], source="fixture", url=f"{URL}/signal/{i}",
        public_date=D0 + timedelta(days=40 * i), date_confidence="high" if i % 3 else "medium",
        retrieved_at=datetime(2026, 11, 28, 12, 0), language=lang, title=f"Fixture signal {i}",
        quote=q, quote_en=f"Fixture quote {i} in English.", buyer_id="buyer-a", buyer_name="Fixture University A",
        kind="infrastructure_grant", extractor="fixture.v1", synthetic=True,
    )


def brief(i: int) -> m.Brief:
    return m.Brief(
        signal_id=f"sig-{i}", supplier_id="sup-a",
        contacts=[m.Contact(role="Lab manager", name="Fixture Person", source_url=f"{URL}/paper/1", source_kind="paper"),
                  m.Contact(role="Procurement office", source_url=f"{URL}/notice/1", source_kind="notice")],
        price_intel=m.PriceIntel(incumbent="Fixture Vendor Oy", p25_eur=120000, p50_eur=240000, p75_eur=410000,
                                 past_awards=[m.PastAward(buyer="Fixture University A", date=date(2022, 5, 3), title="Fixture award",
                                                          company="Fixture Vendor Oy", value_eur=250000, value_tier="100k-1M", url=f"{URL}/award/1")]),
        installed_base=[m.InstalledBase(ib_id="ib-1", buyer_id="buyer-a", org_name="Fixture University A", lab="Imaging core",
                                        instrument_class="confocal_microscope", brand="FixtureBrand", model="X1", first_year=2014,
                                        last_year=2023, fleet_count=2, fleet_advantage=True, replacement_due_year=2026)],
        talking_points=["Fixture talking point one.", "Fixture talking point two."],
        spec_gaps=["Fixture spec gap."], questions=["Fixture question?"],
        bid_notes=m.BidNotes(language="fi", portal="Hilma", local_rep_note="Fixture note."),
    )


def card(n: int, supplier: str, week: str, status: str = "queued") -> m.SignalCard:
    return m.SignalCard(
        card_id=f"card-{supplier}-{week}-{n}", supplier_id=supplier, week=week, title=f"Fixture card {n}: new microscope",
        buyer_id="buyer-a", buyer_name="Fixture University A", country="FI", org_unit="Faculty of Fixtures",
        expected_purchase="Confocal microscope", product_line_id="line-1", product_match_score=0.8,
        window_start=date(2027, 1, 1), window_end=date(2027, 9, 30), value_tier="100k-1M",
        playbook_id="pb-grant-instrument", rule_text="family == papers_grants and kind in [infrastructure_grant]",
        score=round(0.9 - n * 0.02, 3), rank=n, status=status,
        removed_reason="Fixture removal reason: consumables only." if status == "removed" else None,
        signals=[sig(1), sig(2, "en")], brief=brief(1) if n % 2 else None,
    )


def stats(h: int) -> m.PeriodStats:
    return m.PeriodStats(hits=h, false_alarms=h * 2, pending=1, precision=h / (3 * h), median_lead_days=260, share_over_365=0.3,
                         share_under_180=0.2, buyers=4, countries=2, hits_missed_by_baselines=2, cost_per_hit_usd=0.12)


def result(kind: str, value: str, h: int) -> m.BacktestResult:
    return m.BacktestResult(run_id="run-fixture", fold=1, period="test", slice_kind=kind, slice_value=value, hits=h, false_alarms=h * 2,
                            pending=1, precision=0.33, recall_addressable=0.21, median_lead_days=250 + h, share_over_365=0.3,
                            share_under_180=0.2, buyers=h, countries=2, hits_missed_by_baselines=1, llm_cost_usd=0.5, cost_per_hit_usd=0.1)


def playbook(pid: str, status: str, origin: str) -> m.PlaybookExport:
    pb = m.Playbook(
        id=pid, version=1, status=status, origin=origin, name=f"Fixture playbook {pid}",
        fields=m.Fields(cpv_prefixes=["386"], buyer_types=["university"]),
        trigger=m.Trigger(family="papers_grants", kinds=["infrastructure_grant"], sources=["fixture"],
                          rules=m.RuleGroup(all=[m.Condition(field="kind", op="eq", value="infrastructure_grant")])),
        link=m.LinkSpec(buyer_from="signal.buyer_id", expected_purchase_from="signal.expected_purchase"),
        window=m.Window(min_days=90, max_days=540, typical_days=270), score=m.Score(base=0.5),
        expected_cpv_prefixes=["386"], suppliers_served=["sup-a"],
        backtest=m.PlaybookBacktest(run_id="run-fixture", train=stats(8), test=stats(5),
                                    gate=[m.GateCheck(name="min_hits", passed=True, value=5, threshold=5),
                                          m.GateCheck(name="min_precision", passed=status == "live", value=0.33, threshold=0.1)],
                                    gate_passed=status == "live"),
        retired_reason="Fixture: failed the gate twice." if status == "retired" else None,
    )
    return m.PlaybookExport(playbook=pb, note_md="## Why\n\nFixture note with a **bold** word.\n\n- item one\n- item two\n",
                            yaml_text=f"id: {pid}\nversion: 1\nstatus: {status}\n", example_chain_ids=["chain-1"])


def main() -> None:
    weeks = ["2026-W47", "2026-W48"]
    cards = [card(n, "sup-a", "2026-W48", "removed" if n in (23, 24) else "sent" if n == 1 else "queued") for n in range(1, 26)]
    cards += [card(n, "sup-b", w) for w in weeks for n in range(1, 4)]
    chain = m.Chain(chain_id="chain-1", tender_ref="FIXTURE-2025-001", tender_id="t-1", tender_title="Fixture tender: confocal microscope",
                    tender_published=D0 + timedelta(days=400), buyer_id="buyer-a", buyer_name="Fixture University A", country="FI",
                    earliest_lead_days=400, families=["papers_grants"], explanation="Fixture explanation.")
    links = [m.ChainLink(signal_id="sig-1", lead_days=360, score=0.9, accepted=True, reason="fixture", quote="Fixture quote 1.")]
    ev = lambda d, k, t: m.CaseEvent(date=D0 + timedelta(days=d), kind=k, title=t, url=f"{URL}/case/{d}", source="fixture",  # noqa: E731
                                     quote=f"Fixture quote for {t}." if k != "tender" else None, found_by="pb-grant-instrument")
    cases = [
        m.Case(case_id="fintims", title="FINTIMS (fixture)", summary="Fixture case summary.", buyer_name="Fixture University B", country="FI",
               events=[ev(0, "grant", "Grant decision"), ev(300, "tender", "Tender published")], lead_days=300),
        m.Case(case_id="noodi", title="Noodi (fixture)", summary="Fixture case summary for the building cascade.", buyer_name="Fixture University A",
               country="FI", events=[ev(500, "tender", "Fixture tender"), ev(0, "signal", "Board minutes"), ev(120, "construction", "Permit"),
                                     ev(260, "prior_info", "Prior information notice"), ev(560, "award", "Award")],
               lead_days=500, playbook_ids=["pb-grant-instrument"], building_id="noodi", corrections=["Fixture correction."]),
    ]
    files = {
        "meta.json": m.ExportMeta(generated_at=datetime(2026, 11, 29, 6, 0), version="0.0.0-fixture", weeks=weeks, suppliers=["sup-a", "sup-b"],
                                  links={"repository": "https://example.org/repo", "video": "https://example.org/video"},
                                  dataset={"name": "fixture", "notices": 1000}, default_building="noodi"),
        "backtest.json": m.BacktestReport(
            run_id="run-fixture", generated_at=datetime(2026, 11, 29, 6, 0), train_period=[date(2023, 1, 1), date(2026, 5, 31)],
            test_period=[date(2026, 6, 1), date(2026, 11, 30)], n_tenders=1000, n_tenders_test=200, n_countries=5, n_addressable=80,
            n_live=3, n_proposed_live=1, n_candidate=4, n_retired=1, overall=result("overall", "all", 17),
            baselines=[m.BaselineRow(baseline=b, name=f"Fixture method {b}", tenders_covered=c, median_lead_days=l, share_over_365=0.1, share_under_180=0.6)
                       for b, c, l in [("B0", 10, 60), ("B1", 12, 120), ("B2", 9, 150), ("Backcast", 17, 260)]],
            by_playbook=[result("playbook", "pb-grant-instrument", 9), result("playbook", "pb-permit", 8)],
            by_field=[result("field", f, h) for f, h in [("laboratory", 9), ("medical", 5), ("construction", 3)]],
            by_country=[result("country", c, h) for c, h in [("FI", 10), ("SE", 4), ("DE", 3)]],
            by_supplier=[result("supplier", "sup-a", 12)], by_family=[result("family", "papers_grants", 11)],
            lead_days_hist=[40, 95, 150, 170, 200, 220, 250, 260, 290, 310, 330, 370, 400, 420, 480, 520, 610],
            llm_cost_total_usd=2.4, cost_per_signal_usd=0.004, cost_per_hit_usd=0.14, cost_per_playbook_usd=0.3,
            known_limits=["Fixture limit one."]),
        "playbooks.json": [playbook("pb-grant-instrument", "live", "mined"), playbook("pb-permit", "candidate", "proposed"),
                           playbook("pb-old", "retired", "human")],
        "cards.json": cards,
        "chains.json": [m.ChainExport(chain=chain, links=links, signals=[sig(1), sig(2, "en")])],
        "funnel.json": [m.FunnelExport(run_id=f"run-{k}", created_at=datetime(2026, 11, 28 - i, 6, 0), kind=k, cost_per_signal_usd=0.004, cost_per_hit_usd=0.14,
                                       stages=[m.FunnelStage(stage=s, count=c, rule=f"Fixture rule for {s}.", llm_cost_usd=cost)
                                               for s, c, cost in [("Sources scanned", 12, 0), ("Items fetched", 50000, 0), ("After prefilter", 4000, 0),
                                                                  ("Read by an LLM", 900, 1.8), ("Signals extracted", 300, 0.4), ("Predictions", 120, 0),
                                                                  ("After the cap", 20, 0.05)]])
                        for i, k in enumerate(["desk", "backtest"])],
        "cases.json": cases,
        "suppliers.json": [m.SupplierProfile(supplier_id=s, company=f"Fixture Supplier {s[-1].upper()}", website="https://example.org", hq_country="FI",
                                             description="Fixture supplier.", synthetic=s == "sup-b",
                                             product_lines=[m.ProductLine(line_id="line-1", name="Fixture confocal line", product_class="confocal_microscope")])
                           for s in ["sup-a", "sup-b"]],
        "budget.json": m.BudgetReport(total_usd=30, spent_usd=6.2, remaining_usd=23.8, stop_usd=27,
                                      lines=[m.BudgetLine(workstream="ws2", step="extract", model="claude-haiku-5.5", calls=900, cost_usd=4.1)]),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    for name, obj in files.items():
        model = m.EXPORT_MODELS[name]
        data = TypeAdapter(model).dump_python(obj, mode="json")
        TypeAdapter(model).validate_python(data)  # round trip against the contract
        (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=1))
    print(f"wrote {len(files)} files to {OUT}")


if __name__ == "__main__":
    main()
