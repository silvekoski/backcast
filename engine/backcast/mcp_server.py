"""Backcast MCP server (spec 10.2, R11): Viran's Claude runs Backcast through these 12 tools over stdio.

Read tools use the tables and the exported JSON. run_playbook, backtest_playbook and propose_playbooks compute
and return results: they never publish a playbook and never send a signal.
Playbooks are also resources: playbook://<id> (the YAML and the markdown note).

Run: uv run --directory <repo> python -m backcast.mcp_server
"""
from __future__ import annotations

import importlib.metadata
import json
from datetime import date
from pathlib import Path
from typing import Any

import yaml
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.server.mcpserver.resources import FunctionResource

from backcast import funnel
from backcast.config import path
from backcast.db.store import connect, read_rows
from backcast.export import NotReady, brief_for, budget_report, call, chain_exports, hook, iso_week, read_export, supplier_ids
from backcast.models import Playbook, Signal

STATUSES = ("live", "candidate", "retired")
CAP = 20  # R6: at most about 20 signals per supplier per week

# functions that ws4 and ws6 build in parallel: the first candidate that exists wins
HOOKS: dict[str, tuple[str, ...]] = {
    "run_playbook": ("backcast.factory.runner:run_playbook", "backcast.backtest.harness:run_playbook",
                     "backcast.factory.compile:run_playbook", "backcast.factory:run_playbook"),
    "backtest_playbook": ("backcast.backtest.report:backtest_run", "backcast.backtest.harness:backtest_playbook"),
    "get_signals": ("backcast.desk.run:get_signals",),
    "propose_playbooks": ("backcast.factory.propose:propose", "backcast.factory.loop:propose_playbooks"),
}
FOLDS = (None, 0, 1, 2)
RULE_NAMES = {  # desk rules that have no playbook file
    "B1_prior_info": "Baseline B1: prior information notice",
    "B2_contract_end": "Baseline B2: contract end date",
    "B2_cancellation": "Baseline B2: cancelled procedure",
    "roadmap-firi-2025": "FIRI roadmap 2025 to 2028: candidate forward rule",
}

mcp = MCPServer(
    "backcast",
    version=importlib.metadata.version("backcast"),
    instructions=(
        "Backcast finds public signals (grants, papers, construction projects, minutes, contract end dates) that come "
        "months before a public tender, and proves each playbook on a historical backtest. Start with list_playbooks "
        "or get_signals, then explain_signal to see the source, the exact quote and the rule. Nothing here publishes "
        "or sends anything. propose_playbooks, run_playbook and backtest_playbook can spend LLM budget: check "
        "budget_status first."
    ),
)


def _ws(name: str, **kwargs: Any) -> Any:
    try:
        return _plain(call(hook(*HOOKS[name]), **kwargs))
    except NotReady as e:
        raise ToolError(f"{name}: {e}. The workstream that owns this step has not shipped it yet.") from None


def _plain(obj: Any) -> Any:
    """JSON-ready data: models, lists, dicts, dates."""
    return json.loads(json.dumps(obj, default=lambda o: o.model_dump(mode="json") if hasattr(o, "model_dump") else str(o)))


# --------------------------------------------------------------------------- playbook files

def playbook_files() -> dict[str, tuple[str, Path]]:
    """playbook id -> (status, yaml path)."""
    out = {}
    for st in STATUSES:
        for p in sorted((path("playbooks") / st).glob("*.yaml")):
            out[p.stem] = (st, p)
    return out


def load_playbook(pid: str) -> tuple[Playbook, str, str]:
    """(playbook, yaml text, markdown note)."""
    f = playbook_files().get(pid)
    if not f:
        raise ToolError(f"No playbook {pid}. Call list_playbooks.")
    text = f[1].read_text()
    md = f[1].with_suffix(".md")
    try:  # ws4 loader: also accepts the short condition form of the spec
        pb = hook("backcast.factory.runtime:load")(f[1])
    except NotReady:
        pb = Playbook.model_validate(yaml.safe_load(text))
    return pb, text, md.read_text() if md.exists() else ""


def _summary(pb: Playbook) -> dict:
    t = pb.backtest.test
    return {"id": pb.id, "version": pb.version, "status": pb.status, "origin": pb.origin, "name": pb.name,
            "family": pb.trigger.family, "countries": pb.countries, "window_days": [pb.window.min_days, pb.window.max_days],
            "test_hits": t.hits, "test_false_alarms": t.false_alarms, "test_precision": t.precision,
            "test_median_lead_days": t.median_lead_days, "cost_per_hit_usd": t.cost_per_hit_usd,
            "gate_passed": pb.backtest.gate_passed}


def _cards() -> list[dict]:
    return read_export("cards.json") or []


# --------------------------------------------------------------------------- tools

@mcp.tool()
def list_playbooks(status: str = "live") -> list[dict]:
    """List playbooks with their latest backtest numbers. status: live, candidate, retired or all."""
    if status not in (*STATUSES, "all"):
        raise ToolError("status must be live, candidate, retired or all")
    out = []
    for pid, (st, _) in playbook_files().items():
        if status in ("all", st):
            try:
                out.append(_summary(load_playbook(pid)[0]))
            except ValueError as e:  # one bad file must not hide the others
                out.append({"id": pid, "status": st, "error": str(e)[:300]})
    return out


@mcp.tool()
def get_playbook(id: str) -> dict:
    """Return one playbook: the YAML text, the markdown note and the parsed fields."""
    pb, text, md = load_playbook(id)
    return {"id": id, "yaml": text, "note_md": md, "summary": _summary(pb)}


def _run_local(playbook_id: str, as_of: date, countries: list[str] | None, use_llm: bool) -> list[dict]:
    """Fire one playbook on every signal public on or before as_of, with the ws4 runtime and harness.
    shortcut: uses harness._resolve_buyer and harness._key; switch to a ws4 run_playbook when it exists."""
    from backcast.backtest import harness as H
    from backcast.factory import runtime as R
    f = R.find(playbook_id)
    raw, pb, d = R.load_raw(f), R.load(f), H.data()
    preds: dict[tuple, dict] = {}
    for ctx in H.triggered(pb, d, as_of):
        if countries and ctx["signal"].get("country") not in countries:
            continue
        p = R.fire(pb, ctx, as_of, raw, H._resolve_buyer, use_llm)
        if p is not None:
            k = H._key(p)
            if k in preds:  # same buyer and purchase: one prediction with all its signals
                preds[k]["signal_ids"] += p["signal_ids"]
            else:
                preds[k] = p
    return sorted(preds.values(), key=lambda p: (-p["score"], str(p["window_start"]), p["signal_ids"][0]))


@mcp.tool()
def run_playbook(id: str, as_of: str | None = None, countries: list[str] | None = None, use_llm: bool = True) -> Any:
    """Run one playbook as of a date (YYYY-MM-DD, default today) and return its open predictions (top 50 by score).
    countries: ISO codes such as ["FI", "SE"], default all. Publishes nothing and writes no table."""
    load_playbook(id)
    try:
        d = date.fromisoformat(as_of) if as_of else date.today()
    except ValueError:
        raise ToolError(f"as_of must be a date such as 2026-06-01, not {as_of!r}.") from None
    try:
        preds = _ws("run_playbook", playbook_id=id, as_of=d, countries=countries, use_llm=use_llm, write=False, publish=False)
    except ToolError:
        preds = _plain(_run_local(id, d, countries, use_llm))
    preds = sorted(preds, key=lambda p: p.get("score") or 0, reverse=True)
    return {"playbook_id": id, "as_of": str(d), "n": len(preds), "predictions": preds[:50]}


@mcp.tool()
def backtest_playbook(id: str, fold: int | None = None) -> Any:
    """Backtest one playbook. fold: none for all folds, 0 for train and test, 1 or 2 for the stability folds.
    Returns hits, false alarms, precision, lead days and the gate checks. Writes no table and no playbook file."""
    load_playbook(id)
    if fold not in FOLDS:
        raise ToolError("fold must be empty (all folds), 0 (train and test), 1 or 2.")
    res = _ws("backtest_playbook", playbook=id, playbook_id=id, fold=fold, write=False, refresh_yaml=False, publish=False)
    if isinstance(res, dict) and id in res.get("playbooks", {}):
        return {"run_id": res["run_id"], "folds": res["folds"], "periods": res["periods"], **res["playbooks"][id]}
    return res


def _propose_local(n: int, dry_run: bool) -> dict:
    """The ws4 propose step without the write: one strong-tier call for n new angles, then compile and train numbers.
    shortcut: uses factory.loop._parse; switch to a ws4 propose function when it exists."""
    from backcast.backtest import harness as H
    from backcast.factory import loop as L
    from backcast.factory import runtime as R
    from backcast.llm.client import complete_many
    jobs = L.jobs_for([], 0, n)
    if dry_run:
        return {"dry_run": True, "llm_calls": len(jobs), "estimate_usd": L.estimate(jobs)}
    cat, out = R.catalog(), []
    for res in complete_many([j["job"] for j in jobs]):
        for item in (res.playbooks if res else []):
            raw, errs = L._parse(item.yaml, cat)
            row = {"yaml": item.yaml, "note_md": item.note_md, "compile_errors": errs}
            if raw is not None and not errs:
                pb = Playbook.model_validate({**raw, "origin": "proposed"})
                row["train"] = H.evaluate(pb, raw, "propose", H.data(), folds=("train",))["results"]["train"].model_dump()
            out.append(row)
    return {"dry_run": False, "candidates": out, "note": "Not saved. The factory run gates and writes playbooks."}


@mcp.tool()
def propose_playbooks(n: int = 3, dry_run: bool = False) -> Any:
    """Run the factory propose step: n new candidate playbooks with compile errors and train numbers. Saves nothing.
    Uses the strong LLM tier (one call). dry_run returns the cost estimate only."""
    try:
        return _ws("propose_playbooks", n=n, dry_run=dry_run, write=False, publish=False)
    except ToolError:
        return _propose_local(n, dry_run)


@mcp.tool()
def get_signals(supplier_id: str, week: str | None = None) -> dict:
    """Return the capped signal cards (at most 20) for a supplier and an ISO week such as 2026-W48 (default: latest)."""
    if supplier_id not in (known := supplier_ids()):
        raise ToolError(f"No supplier {supplier_id}. Suppliers: {', '.join(known)}.")
    try:
        week = iso_week(week)
    except ValueError as e:
        raise ToolError(str(e)) from None
    exported = [c for c in _cards() if c["supplier_id"] == supplier_id]
    try:  # ws6 desk store: every card of the week, not only the exported ones
        cards = _ws("get_signals", supplier_id=supplier_id, week=week) or exported
    except ToolError:
        cards = exported
    weeks = sorted({c["week"] for c in exported + cards})
    week = week or (max(c["week"] for c in cards) if cards else None)
    sent = sorted((c for c in cards if c["week"] == week and c["status"] != "removed"), key=lambda c: c["rank"])[:CAP]
    return {"supplier_id": supplier_id, "week": week, "weeks": weeks, "n": len(sent),
            "cards": [{k: v for k, v in c.items() if k != "brief"} for c in sent],
            "note": None if cards else "No cards for this supplier. Run `backcast desk` and `backcast export ui`."}


@mcp.tool()
def get_chain(tender_id: str) -> list[dict]:
    """Return the signal chain(s) found before a tender: tender id, notice ref (e.g. ted:FI:340043-2026) or chain id."""
    found = chain_exports("WHERE tender_id = ? OR tender_ref = ? OR chain_id = ?", [tender_id] * 3)
    if not found:
        raise ToolError(f"No chain for {tender_id}. The tender detective has not linked signals to it.")
    return _plain(found)


@mcp.tool()
def explain_signal(signal_id: str) -> dict:
    """Return the full path of one signal: source, quote, rule, playbook, score and funnel stage."""
    rows = read_rows("signals", "WHERE signal_id = ?", [signal_id]) or [  # roadmap signals live only on the cards
        Signal.model_validate(x) for c in _cards() for x in c["signals"] if x["signal_id"] == signal_id][:1]
    if not rows:
        raise ToolError(f"No signal {signal_id}.")
    s = rows[0]
    con = connect()
    preds = [dict(zip(("prediction_id", "playbook_id", "as_of", "score", "outcome", "matched_notice_ref", "lead_days"), r))
             for r in con.execute("SELECT prediction_id, playbook_id, as_of, score, outcome, matched_notice_ref, lead_days "
                                  "FROM predictions WHERE list_contains(signal_ids, ?) ORDER BY as_of, prediction_id",
                                  [signal_id]).fetchall()]
    chains = [{"chain_id": c.chain.chain_id, "tender_ref": c.chain.tender_ref, "tender_title": c.chain.tender_title,
               "tender_published": c.chain.tender_published, **next(lk.model_dump() for lk in c.links if lk.signal_id == signal_id)}
              for c in chain_exports("WHERE links_json LIKE ?", [f"%{signal_id}%"])
              if any(lk.signal_id == signal_id for lk in c.links)]
    cards = [c for c in _cards() if any(x["signal_id"] == signal_id for x in c["signals"])]
    card = min(cards, key=lambda c: (c["status"] == "removed", c["rank"]), default=None)
    pid = card["playbook_id"] if card else (preds[0]["playbook_id"] if preds else None)
    playbook = None
    if pid and pid in playbook_files():
        pb, _, md = load_playbook(pid)
        playbook = {"kind": "playbook", **_summary(pb), "trigger": pb.trigger.model_dump(mode="json"), "note_md": md[:1500]}
    elif pid:
        playbook = _rule(pid, card)

    if card and card["status"] != "removed":
        stage = "after the cap" if card["status"] in ("queued", "sent") else "ranked"
    elif card:
        stage = f"removed at the review pass: {card.get('removed_reason')}"
    elif preds:
        stage = "predictions"
    elif s.buyer_id:
        stage = "signals linked to a buyer"
    else:
        stage = "signals extracted"
    return _plain({
        "signal_id": s.signal_id, "title": s.title, "kind": s.kind, "family": s.family,
        "source": {"name": s.source, "url": s.url, "public_date": s.public_date, "date_confidence": s.date_confidence,
                   "retrieved_at": s.retrieved_at, "language": s.language},
        "quote": s.quote, "quote_en": s.quote_en,
        "buyer": {"buyer_id": s.buyer_id, "name": s.buyer_name, "unit": s.org_unit, "country": s.country},
        "expected_purchase": s.expected_purchase, "product_classes": s.product_classes, "value_tier": s.value_tier,
        "rule": {"extractor": s.extractor, "playbook_rule": card["rule_text"] if card else None,
                 "details": json.loads(s.details_json or "{}")},
        "playbook": playbook,
        "score": card["score"] if card else (preds[0]["score"] if preds else None),
        "funnel_stage": stage,
        "predictions": preds, "chains": chains,
        "cards": [{k: c[k] for k in ("card_id", "supplier_id", "week", "rank", "status", "score")} for c in cards],
        "synthetic": s.synthetic,
    })


def _rule(pid: str, card: dict | None) -> dict:
    """A desk rule with no playbook file: the B1 and B2 baselines of the backtest, and the FIRI roadmap rule."""
    try:
        from backcast.desk.roadmap import PLAYBOOK_ID, RULE
        from backcast.desk.run import CONTRACT_CLOCK_RULES
        texts = {**CONTRACT_CLOCK_RULES, PLAYBOOK_ID: RULE}
    except ImportError:
        texts = {}
    kind = "roadmap" if pid.startswith("roadmap") else "baseline"
    return {"kind": kind, "id": pid, "name": RULE_NAMES.get(pid, pid),
            "rule_text": texts.get(pid) or (card["rule_text"] if card else None),
            "note": "A fixed desk rule, not a playbook file." +
                    (" The backtest reports this baseline next to the playbooks." if kind == "baseline" else "")}


@mcp.tool()
def get_brief(signal_id: str, supplier_id: str | None = None) -> Any:
    """Return the supplier brief for a signal or card id: contacts, price range, installed base, talking points."""
    try:
        return brief_for(signal_id, supplier_id)
    except LookupError as e:
        raise ToolError(str(e)) from None


@mcp.tool()
def get_funnel(run_id: str | None = None) -> Any:
    """Return the stage counts, rules and LLM cost of one funnel run. Without run_id: the list of runs."""
    if not run_id:
        return [{"run_id": r.run_id, "kind": r.kind, "created_at": str(r.created_at)} for r in funnel.runs()]
    r = funnel.get(run_id)
    if r is None:
        raise ToolError(f"No funnel run {run_id}. Call get_funnel() for the list.")
    return r.model_dump(mode="json")


@mcp.tool()
def get_building(building_id: str) -> dict:
    """Return the 3D twin data of a building: floors, rooms, predicted items and events."""
    data = {f: read_export(f"buildings/{building_id}/{f}.json") for f in ("building", "items", "events")}
    if data["building"] is None:
        raise ToolError(f"No twin for {building_id}. Known: {read_export('buildings/index.json') or []}")
    return data


@mcp.tool()
def budget_status() -> dict:
    """Return the LLM spend by workstream, step and model, and the remaining budget in USD."""
    return budget_report().model_dump(mode="json")


# --------------------------------------------------------------------------- resources

def _playbook_text(pid: str) -> str:
    _, text, md = load_playbook(pid)
    return f"{text}\n---\n{md}" if md else text


@mcp.resource("playbook://{playbook_id}", mime_type="text/yaml", description="A playbook: YAML, then its markdown note.")
def playbook_resource(playbook_id: str) -> str:
    return _playbook_text(playbook_id)


def register_playbook_resources() -> int:
    """List every playbook file as a concrete resource, so clients see them in resources/list."""
    files = playbook_files()
    for pid, (st, _) in files.items():
        mcp.add_resource(FunctionResource(uri=f"playbook://{pid}", name=pid, description=f"{st} playbook {pid}",
                                          mime_type="text/yaml", fn=lambda pid=pid: _playbook_text(pid)))
    return len(files)


def main() -> None:
    register_playbook_resources()
    mcp.run("stdio")


if __name__ == "__main__":
    main()
