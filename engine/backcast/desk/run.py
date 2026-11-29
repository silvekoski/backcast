"""Signal desk (spec 7.9) and its funnel (spec 7.10). The functions for ws7: desk_run, get_signals, get_brief,
write_cards_export.

Steps: run playbooks on the signals public by the end of the week, plus the contract clock (ContractEndSource) and
the FIRI roadmap forward rule. Match each prediction to supplier product lines (R7). Rank for recall (R5):
score = playbook precision x product match x lead time fit x value tier weight x specification factor (K18).
Dedupe one card per buyer, unit and product line. Review: a rule removes cards whose tender is already published,
then the cheap tier removes clear noise with a reason. Cap 20 cards per supplier per week (R6). Briefs (7.11).

Run: uv run python -m backcast.desk.run [--week 2026-W48] [--supplier sup-instruments] [--dry-run]
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import date, datetime, timedelta

from pydantic import BaseModel

from backcast.adapters.contract_end import AwardNoticeContractEnds
from backcast.adapters.grants import SignalTableGrants
from backcast.adapters.org_mapper import PublicSourceOrgMapper
from backcast.adapters.price_advisor import AwardPercentiles
from backcast.adapters.supplier_store import YamlSupplierProfileStore
from backcast.config import config, path
from backcast.db.store import connect, ops, read_rows, write_table
from backcast.desk import engine, roadmap
from backcast.desk.profiles import product_match, real_match
from backcast.linker.buyers import fold
from backcast.linker.hit_matcher import SUPPRESS
from backcast.models import FunnelRun, FunnelStage, Prediction, Signal, SignalCard

MIN_MATCH = 0.15        # below this only the CPV category matches, and category alone is not enough (R7)
REVIEW_MAX = 40         # cards per supplier that the review pass reads, in rank order
EXPORT_QUEUED = 100     # queued cards per supplier and week in the UI export (the full list stays in data/desk)
LIGHT_CLASSES = {"payroll_service", "consumables", "cleaning_service"}
CONTRACT_CLOCK_RULES = {
    "B2_contract_end": "Contract clock: an award notice gives the contract end date. Window 12 to 3 months before it.",
    "B2_cancellation": "Contract clock: a cancelled procedure. Window 0 to 6 months after the cancellation.",
    "B1_prior_info": "Prior information notice or market consultation. Window 0 to 12 months after it.",
}
REVIEW_PROMPT = "desk_review.v2"
CATEGORY_ONLY_WEIGHT = 0.1  # R7: a category-only match stays in the queue with a low score and is never sent
PURCHASE_MAX = 300          # factory/runtime.py and the roadmap cut expected_purchase at 300 characters
_LABEL = re.compile(r"^(?:Prior information notice|Awarded contract ends|Single-bid award|Tender cancelled):\s*")


def store_file():
    return path("data") / "desk" / "cards.json"


# --------------------------------------------------------------------------- helpers

def week_of(d: date) -> str:
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def week_end(week: str) -> date:
    y, w = week.split("-W")
    return date.fromisocalendar(int(y), int(w), 7)


def latest_week(con=None) -> str:
    d = (con or connect()).execute("SELECT max(public_date) FROM signals").fetchone()[0]
    return week_of(d)


def lead_fit(lead_days: int) -> float:
    """R4: 12 months ahead is the target, under 6 months is late, over 3 years is not yet actionable this week.
    Never zero, so nothing drops early (R5)."""
    if lead_days >= 1095:
        return 0.6
    return 1.0 if lead_days >= 365 else 0.85 if lead_days >= 180 else 0.7 if lead_days >= 90 else 0.5


def _one_copy(words: list[str]) -> list[str] | None:
    """The words without a repeated title, or None. The first copy's last word can be cut ('serviz ... servizi'),
    and a second copy that the text cuts short is dropped instead of the first."""
    for n in range(len(words) - 1, 1, -1):  # the first copy is words[:n]
        a, b = " ".join(words[:n - 1]), " ".join(words[n:])
        if len(a) < 10:
            break
        if b.startswith(a) and (len(b) == len(a) or b[len(a)] == " "):
            nxt = b[len(a):].split()
            if not nxt or nxt[0].startswith(words[n - 1]):
                return words[n:]
        if len(b) >= 40 and " ".join(words[:n]).startswith(b):  # 40: a short end phrase can repeat the start by chance. b can end in a cut word
            return words[:n]
    return None


def purchase_text(text: str, limit: int = PURCHASE_MAX, cut: bool | None = None) -> str:
    """Expected purchase for a card: one copy of the notice title (contract clock signals repeat it in the quote),
    cut at a word boundary with an ellipsis only when needed. cut=None: text of `limit` characters or more was
    already cut upstream, so its last word can be partial."""
    was_cut = len(text or "") >= limit if cut is None else cut
    words = _LABEL.sub("", " ".join((text or "").split())).split(" ")
    while (one := _one_copy(words)) is not None:
        if one == words[:len(one)]:
            was_cut = False  # the cut second copy is gone, so the first copy is whole
        words = one
    t = " ".join(words)
    if len(t) > limit:
        t, was_cut = t[:limit + 1], True  # one more character shows whether the cut falls on a space
    if was_cut and " " in t.strip():
        t = t.rsplit(" ", 1)[0].rstrip(" ,;:.–-") + "…"
    return t


def rank_score(precision: float, match: float, lead_days: int, value_tier: str, spec_heavy: bool,
               product_class: str) -> float:
    d = config()["desk"]
    spec = d["spec_heavy_boost"] if spec_heavy and product_class not in LIGHT_CLASSES else d["spec_light_weight"]
    return round(precision * match * lead_fit(lead_days) * d["value_tier_weight"].get(value_tier, 0.6) * spec, 6)


def dedupe_key(supplier_id: str, buyer_id: str | None, buyer_name: str | None, org_unit: str | None,
               line_id: str, fallback: str) -> str:
    buyer = buyer_id or fold(buyer_name or "") or fallback
    return f"{supplier_id}|{buyer}|{fold(org_unit or '')}|{line_id}"


def dedupe(cards: list[dict]) -> list[dict]:
    """One card per supplier, buyer, unit and product line. The best real match wins (then the best category-only
    match), and the chains merge."""
    best: dict[str, dict] = {}
    for c in sorted(cards, key=lambda c: (c.get("held", False), -c["score"])):
        k = c["key"]
        if k not in best:
            best[k] = c
            continue
        b = best[k]
        b["signal_ids"] = list(dict.fromkeys(b["signal_ids"] + c["signal_ids"]))
        if c["playbook_id"] not in b["also"] and c["playbook_id"] != b["playbook_id"]:
            b["also"].append(c["playbook_id"])
    return list(best.values())


def apply_cap(cards: list[SignalCard], cap: int, held: frozenset[str] | set[str] = frozenset()) -> list[SignalCard]:
    """Rank by score. The top `cap` cards that are not removed are 'sent' (to the supplier desk), the rest queued.
    Held cards (category-only match, R7) rank after the others and are never sent."""
    cards.sort(key=lambda c: (c.card_id in held, -c.score, c.window_start, c.card_id))
    kept = 0
    for i, c in enumerate(cards, 1):
        c.rank = i
        if c.status != "removed":
            c.status = "sent" if kept < cap and c.card_id not in held else "queued"
            kept += c.status == "sent"
    return cards


def _ledger_mark() -> int:
    return ops().execute("SELECT COALESCE(MAX(id), 0) FROM budget_ledger").fetchone()[0]


def _step_cost(step: str, n_calls: int) -> float:
    """Cost of n calls of one desk step at the mean uncached price, so a rerun from the cache reports the same cost."""
    n, usd = ops().execute("SELECT count(*), COALESCE(SUM(cost_usd), 0) FROM budget_ledger WHERE workstream = 'desk' "
                           "AND step = ? AND cached = 0", [step]).fetchone()
    return usd / n * n_calls if n else 0.0


def _ledger_cost(since: int) -> float:
    return float(ops().execute("SELECT COALESCE(SUM(cost_usd), 0) FROM budget_ledger WHERE id > ? AND "
                               "workstream = 'desk'", [since]).fetchone()[0])


# --------------------------------------------------------------------------- stages

def _rows(con, sql: str, params=None) -> list[dict]:
    rel = con.execute(sql, params or [])
    cols = [c[0] for c in rel.description]
    return [dict(zip(cols, r)) for r in rel.fetchall()]


def predictions(as_of: date, run_id: str, con=None) -> tuple[list[Prediction], dict[str, dict], dict]:
    """All forward predictions as of the date: playbooks, contract clock and the roadmap. Returns
    (predictions, signals by id, info) with info = playbook source, precision and rule text per playbook."""
    from backcast.backtest.harness import data
    sigs = {s["signal_id"]: s for s in data().signals if s["public_date"] <= as_of}
    pbs, pb_source = engine.load_playbooks()
    prior = config()["gate"]["min_precision"]
    info = {"source": pb_source, "precision": {}, "rule": {}, "served": {}}
    for pb, raw in pbs:
        info["served"][pb.id] = pb.suppliers_served
        info["precision"][pb.id] = pb.backtest.test.precision or prior
        info["rule"][pb.id] = engine.rule_text(pb, raw)
    out = [Prediction.model_validate({**d, "run_id": run_id}) for d in engine.fire_all(pbs, as_of)]
    for d in AwardNoticeContractEnds().predictions(as_of):
        out.append(Prediction.model_validate({**d, "run_id": run_id}))
    for pid, rule in CONTRACT_CLOCK_RULES.items():
        info["precision"][pid], info["rule"][pid] = prior, rule
    name_ids = {s["buyer_name"]: s["buyer_id"] for s in sigs.values() if s["buyer_id"] and s["buyer_name"]}
    rsigs, rpreds = roadmap.roadmap_signals_and_predictions(SignalTableGrants().grants(as_of, "research_fi"),
                                                            as_of, run_id, name_ids)
    sigs.update({s.signal_id: s.model_dump() for s in rsigs})
    out += rpreds
    info["precision"][roadmap.PLAYBOOK_ID], info["rule"][roadmap.PLAYBOOK_ID] = prior, roadmap.RULE
    return out, sigs, info


def match_cards(preds: list[Prediction], sigs: dict[str, dict], suppliers: list, info: dict, as_of: date,
                week: str) -> tuple[list[dict], int]:
    """Candidate cards (dicts) for every prediction and supplier line with a match >= MIN_MATCH. A category-only
    match (profiles.real_match is false, R7) is held: low score, never sent. A playbook scoped to some suppliers
    (suppliers_served) gives cards to other suppliers only on a product class match."""
    cands, matched = [], 0
    lines = {(p.supplier_id, ln.line_id): ln for p in suppliers for ln in p.product_lines}
    for p in preds:
        chain = [sigs[i] for i in p.signal_ids if i in sigs]
        text = " ".join([p.expected_purchase] + [f"{s['title']} {(s['quote_en'] or '')[:400]}" for s in chain])
        found = {c for s in chain for c in s.get("product_classes") or []}
        # hit matcher rule over the whole chain: X-ray next to a diffractometer is not X-ray imaging
        classes = sorted(c for c in found if not SUPPRESS.get(c, set()) & found)
        served = info.get("served", {}).get(p.playbook_id) or []
        cpvs = p.cpv_prefixes + [c for s in chain for c in s.get("cpv_guess") or []]
        lead = (p.window_start + (p.window_end - p.window_start) / 2 - as_of).days  # to the window midpoint
        hit = False
        for sup in suppliers:
            line_id, m, reasons = product_match(sup, text, cpvs, classes, p.org_unit)
            if not line_id or m < MIN_MATCH:
                continue
            if served and sup.supplier_id not in served and not any(r.startswith("product class ") for r in reasons):
                continue
            hit = True
            ln = lines[(sup.supplier_id, line_id)]
            held = not real_match(reasons)
            cands.append(dict(
                key=dedupe_key(sup.supplier_id, p.buyer_id, p.buyer_name, p.org_unit, line_id, p.prediction_id),
                supplier_id=sup.supplier_id, line=ln, match=m, reasons=reasons, pred=p, lead=lead,
                playbook_id=p.playbook_id, also=[], signal_ids=list(p.signal_ids), held=held,
                score=round(rank_score(info["precision"].get(p.playbook_id, 0.1), m, lead, p.value_tier,
                                       ln.spec_heavy, ln.product_class) * (CATEGORY_ONLY_WEIGHT if held else 1), 6)))
        matched += hit
    return cands, matched


def to_card(c: dict, sigs: dict[str, dict], info: dict, week: str) -> SignalCard:
    p: Prediction = c["pred"]
    ln = c["line"]
    chain = sorted((Signal.model_validate(sigs[i]) for i in c["signal_ids"] if i in sigs), key=lambda s: s.public_date)
    rule = info["rule"].get(p.playbook_id, p.playbook_id)
    if c["also"]:
        rule += " Also fired: " + ", ".join(c["also"]) + "."
    rule += f" Product match {c['match']:.2f}: " + "; ".join(c["reasons"]) + "."
    if c.get("held"):
        rule += " Category-only match (R7): held in the queue, never sent."
    return SignalCard(
        card_id=f"{week}:{c['supplier_id']}:" + hashlib.sha1(c["key"].encode()).hexdigest()[:10],
        supplier_id=c["supplier_id"], week=week, title=f"{ln.name} at {p.buyer_name or 'unknown buyer'}",
        buyer_id=p.buyer_id, buyer_name=p.buyer_name, country=p.country, org_unit=p.org_unit,
        expected_purchase=purchase_text(p.expected_purchase), product_line_id=ln.line_id, product_match_score=c["match"],
        window_start=p.window_start, window_end=p.window_end, value_tier=p.value_tier, playbook_id=p.playbook_id,
        rule_text=rule, score=c["score"], rank=0, status="queued", signals=chain)


def chain_tenders(con, as_of: date) -> dict[str, list[tuple[str, date, str]]]:
    """signal_id -> [(tender_ref, published, title)] of detective chains that accepted the signal, tenders out by as_of."""
    out: dict[str, list[tuple[str, date, str]]] = {}
    for ref, pub, title, links in con.execute("SELECT tender_ref, tender_published, tender_title, links_json FROM "
                                              "chains WHERE tender_published <= ?", [as_of]).fetchall():
        for link in json.loads(links or "[]"):
            if link.get("accepted"):
                out.setdefault(link["signal_id"], []).append((ref, pub, title or ""))
    return out


def already_published(card: SignalCard, line, matcher, own_ids: list[str], as_of: date,
                      chains: dict[str, list[tuple[str, date, str]]] | None = None) -> str | None:
    """Review rule: the tender is out, so the card is not forward. Two checks: a detective chain accepted one of the
    card's signals and its tender is published by as_of, or the hit matcher finds a matching call for tenders between
    the prediction's own newest signal and as_of. This holds when the window opens later too: the rank 1 card of
    2026-W48 (CONSIP PIN, window from 2026-12-01) had its tender out on 2026-09-29. Notices after as_of are never read."""
    own = [s for s in card.signals if s.signal_id in own_ids] or card.signals
    details = [json.loads(s.details_json or "{}") for s in card.signals]
    refs = {d.get("notice_ref") for d in details} | {d.get("tender_id") for d in details}
    for s in own:
        for ref, pub, title in (chains or {}).get(s.signal_id, []):
            if pub <= as_of and ref not in refs:
                return f"Tender already published: {ref} on {pub} ({title[:80]}), linked to {s.signal_id} by a chain."
    start = max(s.public_date for s in own) + timedelta(days=1)
    if card.playbook_id == roadmap.PLAYBOOK_ID:
        start = max(start, roadmap.WINDOW[0])
    end = max(start, as_of)
    for m in matcher.match(card.buyer_id, card.buyer_name, card.country, [c[:3] for c in line.cpv_codes],
                           f"{card.expected_purchase} {line.name}", start, end):
        if m["verdict"] == "hit" and m["notice_type"] != "prior_info" and not {m["notice_ref"], m["tender_id"]} & refs:
            return f"Tender already published: {m['notice_ref']} on {m['published_at']} ({m['title'][:80]})."
    return None


class Review(BaseModel):
    remove: bool
    reason: str


def review_job(card: SignalCard, supplier, line) -> dict:
    from backcast.llm.client import load_prompt, render
    template, version = load_prompt(REVIEW_PROMPT)
    evidence = "\n".join(f"- {s.public_date} {s.source}: {s.quote_en[:400]}" for s in card.signals[:4])
    reasons = card.rule_text.split("Product match", 1)[-1]
    prompt = render(template, company=supplier.company, line=f"{line.name} ({line.product_class})",
                    reasons=reasons, buyer=card.buyer_name, country=card.country, expected=card.expected_purchase,
                    window=f"{card.window_start} to {card.window_end}", rule=card.rule_text.split(" Product match")[0],
                    evidence=evidence)
    return dict(tier="cheap", prompt=prompt, prompt_version=version, workstream="desk", step="desk_review",
                schema=Review, max_tokens=150)


# --------------------------------------------------------------------------- run

def desk_run(week: str | None = None, supplier_id: str | None = None, dry_run: bool = False) -> dict:
    """Run the desk for one ISO week (default: the latest week of the data). Writes predictions/desk,
    funnel_runs/desk and data/desk/cards.json unless dry_run. dry_run makes no LLM call and returns the estimate."""
    from backcast.brief.build import apply_pitch, build_brief
    from backcast.llm.client import complete_many, estimate_usd

    con = connect()
    week = week or latest_week(con)
    as_of = week_end(week)
    run_id = f"desk-{week}" + (f"-{supplier_id}" if supplier_id else "")
    mark = _ledger_mark()
    store = YamlSupplierProfileStore()
    suppliers = [s for s in store.list() if not supplier_id or s.supplier_id == supplier_id]
    cap = config()["desk"]["cap_per_supplier_week"]

    preds, sigs, info = predictions(as_of, run_id, con)
    cands, n_matched = match_cards(preds, sigs, suppliers, info, as_of, week)
    deduped = dedupe(cands)
    by_sup: dict[str, list[tuple[SignalCard, dict]]] = {}
    for c in deduped:
        by_sup.setdefault(c["supplier_id"], []).append((to_card(c, sigs, info, week), c))
    for v in by_sup.values():
        v.sort(key=lambda x: -x[0].score)
    assert all(s.public_date <= as_of for v in by_sup.values() for card, _ in v for s in card.signals), "leakage"

    # review pass: rule first, then the cheap tier, in rank order until the cap is full
    from backcast.linker.hit_matcher import default_matcher
    matcher, tenders = default_matcher(), chain_tenders(con, as_of)
    n_rule_removed, est, reviewed = 0, 0.0, 0
    sup_by_id = {s.supplier_id: s for s in suppliers}
    for sid, items in by_sup.items():
        kept, i = 0, 0
        while kept < cap and i < len(items) and i < REVIEW_MAX:
            batch = []
            while len(batch) < (cap - kept) and i < len(items) and i < REVIEW_MAX:
                card, c = items[i]
                i += 1
                why = already_published(card, c["line"], matcher, c["pred"].signal_ids, as_of, tenders)
                if why:
                    card.status, card.removed_reason = "removed", "Rule: " + why
                    n_rule_removed += 1
                elif not c["held"]:  # held cards are never sent, so the LLM does not read them
                    batch.append((card, review_job(card, sup_by_id[sid], c["line"])))
            reviewed += len(batch)
            if dry_run:
                est += sum(estimate_usd("cheap", len(j["prompt"]), 80) for _, j in batch)
                kept += len(batch)
                continue
            for (card, _), res in zip(batch, complete_many([j for _, j in batch])):
                if res is not None and res.remove:
                    card.status, card.removed_reason = "removed", "Review (cheap tier): " + res.reason
                else:
                    kept += 1
    review_cost = _step_cost("desk_review", reviewed)

    # cap and briefs
    cards: list[SignalCard] = []
    org, price = PublicSourceOrgMapper(), AwardPercentiles()
    for sid, items in by_sup.items():
        capped = apply_cap([c for c, _ in items], cap, {c.card_id for c, x in items if x["held"]})
        line_of = {c.card_id: x["line"] for c, x in items}
        jobs = []
        for card in capped:
            if card.status == "removed" or card.rank > cap + EXPORT_QUEUED:
                continue
            chain = [sigs[s.signal_id] for s in card.signals]
            card.brief, job = build_brief(card, sup_by_id[sid], line_of[card.card_id], chain, org, price)
            if card.status == "sent":
                jobs.append((card, job))
        if dry_run:
            est += sum(estimate_usd("cheap", len(j["prompt"]), 400) for _, j in jobs)
        else:
            for (card, _), res in zip(jobs, complete_many([j for _, j in jobs])):
                apply_pitch(card.brief, res)
        cards += capped
    n_pitch = sum(1 for c in cards if c.brief and c.brief.talking_points)
    brief_cost = _step_cost("brief_pitch", n_pitch)
    for c in cards:
        if c.brief and c.brief.talking_points and n_pitch:
            c.brief.llm_cost_usd = round(brief_cost / n_pitch, 6)

    stages = funnel_stages(con, as_of, sigs, preds, n_matched, cands, deduped, cards, review_cost, brief_cost,
                           n_rule_removed, info["source"])
    summary = dict(run_id=run_id, week=week, as_of=str(as_of), playbook_source=info["source"],
                   predictions=len(preds), cards=len(cards), reviewed=reviewed,
                   sent=sum(c.status == "sent" for c in cards), removed=sum(c.status == "removed" for c in cards),
                   llm_cost_usd=round(_ledger_cost(mark), 4),
                   stages=[(s.stage, s.count) for s in stages])
    if dry_run:
        summary["estimate_usd"] = round(est, 4)
        return summary

    write_table("predictions", preds, part="desk")
    old = [r for r in read_rows("funnel_runs", "WHERE kind = 'desk'") if r.run_id != run_id]
    write_table("funnel_runs", old + [FunnelRun(run_id=run_id, created_at=datetime.now(), kind="desk",
                stages_json=json.dumps([s.model_dump() for s in stages]))], part="desk")
    data = _load_store()
    keep = [c for c in data.get(week, []) if supplier_id and c["supplier_id"] != supplier_id]
    data[week] = keep + [json.loads(c.model_dump_json()) for c in cards]
    store_file().parent.mkdir(parents=True, exist_ok=True)
    store_file().write_text(json.dumps(data))
    summary["exported_cards"] = len(write_cards_export())
    return summary


def funnel_stages(con, as_of, sigs, preds, n_matched, cands, deduped, cards, review_cost, brief_cost,
                  n_rule_removed, pb_source) -> list[FunnelStage]:
    """Spec 7.10. Upstream stages come from funnel.upstream_stages (one definition for every run). The desk stages
    are exact."""
    from backcast.funnel import upstream_stages
    removed = sum(c.status == "removed" for c in cards)
    up = upstream_stages(con, list(sigs.values()), f"signals public on or before {as_of}, plus roadmap signals")
    st = [
        ("predictions", len(preds), f"{pb_source} playbooks, contract clock and roadmap rule with an open window", 0.0),
        ("predictions matched to a supplier", n_matched, f"product match >= {MIN_MATCH} for at least one line", 0.0),
        ("ranked", len(deduped), "score = precision x match x lead fit x value weight x spec factor, one card per "
                                 "buyer, unit and product line", 0.0),
        ("after the review pass", len(cards) - removed,
         f"{n_rule_removed} removed by the rule 'tender already published', {removed - n_rule_removed} by the "
         f"cheap tier, top {REVIEW_MAX} per supplier read", review_cost),
        ("after the cap", sum(c.status == "sent" for c in cards),
         f"at most {config()['desk']['cap_per_supplier_week']} cards per supplier per week, briefs for these",
         brief_cost),
    ]
    return up + [FunnelStage(stage=a, count=int(b), rule=c, llm_cost_usd=round(float(d), 6)) for a, b, c, d in st]


# --------------------------------------------------------------------------- read side for ws7

def _load_store() -> dict[str, list[dict]]:
    f = store_file()
    return json.loads(f.read_text()) if f.exists() else {}


def get_signals(supplier_id: str | None = None, week: str | None = None) -> list[SignalCard]:
    """Cards of one supplier (all when None) for one week (the latest stored week when None), by rank."""
    data = _load_store()
    if not data:
        return []
    week = week or max(data)
    cards = [SignalCard.model_validate(c) for c in data.get(week, [])
             if not supplier_id or c["supplier_id"] == supplier_id]
    return sorted(cards, key=lambda c: (c.supplier_id, c.rank))


def get_brief(signal_id: str):
    """Brief of a card (by card_id), or of the best card whose chain holds this signal id."""
    for cards in _load_store().values():
        for c in sorted(cards, key=lambda c: c["rank"]):
            if c["card_id"] == signal_id or any(s["signal_id"] == signal_id for s in c["signals"]):
                if c.get("brief"):
                    return SignalCard.model_validate(c).brief
    return None


def write_cards_export() -> list[SignalCard]:
    """Write ui/public/data/cards.json (sent, removed and the top queued cards per supplier and week) and
    suppliers.json. Returns the exported cards, so `backcast export ui` can also write them to another folder."""
    out = []
    for week, cards in sorted(_load_store().items()):
        for c in cards:
            if c["status"] != "queued" or c["rank"] <= config()["desk"]["cap_per_supplier_week"] + EXPORT_QUEUED:
                out.append(SignalCard.model_validate(c))
    ui = path("ui_data")
    ui.mkdir(parents=True, exist_ok=True)
    (ui / "cards.json").write_text(json.dumps([json.loads(c.model_dump_json()) for c in out], ensure_ascii=False))
    sups = YamlSupplierProfileStore().list()
    (ui / "suppliers.json").write_text(json.dumps([json.loads(s.model_dump_json()) for s in sups], ensure_ascii=False))
    return out


if __name__ == "__main__":
    args = sys.argv[1:]
    opt = lambda k: args[args.index(k) + 1] if k in args else None
    res = desk_run(week=opt("--week"), supplier_id=opt("--supplier"), dry_run="--dry-run" in args)
    print(json.dumps(res, indent=1, default=str))
