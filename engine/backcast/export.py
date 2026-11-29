"""`backcast export ui`: the static JSON in ui/public/data/ that the UI, the twin, the deck and the cover read.

Every file is validated against models.EXPORT_MODELS. Output is deterministic: stable order, sorted keys, and
`generated_at` is the newest input file time, so the same inputs give the same bytes.
backtest.json and playbooks.json come from the ws4 report, cards.json from the ws6 export, buildings/ from ws5.
"""
from __future__ import annotations

import importlib
import importlib.metadata
import inspect
import json
import os
import re
from datetime import date, datetime
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, TypeAdapter

from backcast import funnel
from backcast.cases import cases_export
from backcast.config import config, path
from backcast.db.store import connect, read_rows
from backcast.desk.profiles import load_profiles
from backcast.llm.client import budget_lines, spent_usd
from backcast.models import EXPORT_MODELS, BudgetLine, BudgetReport, ChainExport, ChainLink, ExportMeta, Signal

LINKS = {"demo": "https://silvekoski.github.io/backcast/", "repo": "https://github.com/silvekoski/backcast"}

# Functions that other workstreams own. The first candidate that exists wins.
HOOKS: dict[str, tuple[str, ...]] = {
    # write_report writes both backtest.json and playbooks.json from data/backtest/last_run.json
    "backtest_report": ("backcast.backtest.report:write_report",),
    "playbooks_export": ("backcast.backtest.report:write_report",),
    "cards_export": ("backcast.desk.run:write_cards_export", "backcast.desk.export:cards_export"),
}


# Per-building evidence files, so the twin page does not fetch all of cards.json and chains.json.
# shortcut: not in models.EXPORT_MODELS yet (contract request ws5 part 2), move them there when the contract changes.
BUILDING_EXTRA: dict[str, Any] = {"buildings/<id>/signals.json": list[Signal], "buildings/<id>/chains.json": list[ChainExport]}


class NotReady(RuntimeError):
    """A workstream function that is not there yet."""


def hook(*candidates: str) -> Callable:
    """First importable 'module:function' of the candidates. Raises NotReady when none exists yet."""
    for c in candidates:
        mod, attr = c.split(":")
        try:
            fn = getattr(importlib.import_module(mod), attr, None)
        except ModuleNotFoundError as e:
            if e.name and mod.startswith(e.name):  # the module itself is missing, not one of its imports
                continue
            raise
        if fn is not None:
            return fn
    raise NotReady("not available yet: " + " or ".join(candidates))


def call(fn: Callable, **kwargs: Any) -> Any:
    """Call fn with the keyword arguments it accepts. Refuses a dry run that the function cannot do."""
    params = inspect.signature(fn).parameters
    if any(p.kind is p.VAR_KEYWORD for p in params.values()):
        return fn(**kwargs)
    if kwargs.get("dry_run") and "dry_run" not in params:
        raise NotReady(f"{fn.__module__}.{fn.__name__} has no dry_run option yet")
    return fn(**{k: v for k, v in kwargs.items() if k in params})


WEEK = re.compile(r"(\d{4})-W?(\d{1,2})", re.IGNORECASE)


def iso_week(week: str | None) -> str | None:
    """'2026-W48', '2026-w48' or '2026-48' (spec 10.1) -> '2026-W48'. None stays None. Anything else: ValueError."""
    if week is None:
        return None
    m = WEEK.fullmatch(week.strip())
    try:
        y, w = int(m[1]), int(m[2])
        date.fromisocalendar(y, w, 1)
    except (TypeError, ValueError):
        raise ValueError(f"week must be an ISO week such as 2026-W48 or 2026-48, not {week!r}") from None
    return f"{y}-W{w:02d}"


def supplier_ids() -> list[str]:
    return sorted(p.supplier_id for p in load_profiles())


def brief_for(signal_id: str, supplier_id: str | None = None) -> dict:
    """Brief of a card id, or of the best card that holds this signal id (latest week, then rank), from the exported
    cards.json that the desk writes. Raises LookupError with the reason when there is no brief."""
    cards = [c for c in read_export("cards.json") or [] if supplier_id in (None, c["supplier_id"]) and
             (c["card_id"] == signal_id or any(s["signal_id"] == signal_id for s in c["signals"]))]
    with_brief = [c for c in cards if c.get("brief")]
    if with_brief:
        return max(with_brief, key=lambda c: (c["week"], -c["rank"]))["brief"]
    who = f" for {supplier_id}" if supplier_id else ""
    if not cards:
        raise LookupError(f"No signal card{who} holds {signal_id}. Only signals on a card have a brief: call "
                          "get_signals (CLI: backcast desk) for card and signal ids.")
    c = max(cards, key=lambda c: (c["week"], -c["rank"]))
    if c["status"] == "removed":
        raise LookupError(f"Card {c['card_id']} with {signal_id} was removed at the review pass, so it has no brief. "
                          f"Reason: {(c.get('removed_reason') or 'not given').rstrip('.')}.")
    raise LookupError(f"Card {c['card_id']} with {signal_id} is {c['status']} at rank {c['rank']}. Only the cards "
                      "after the cap (status sent) have a brief.")


def dump(obj: Any) -> Any:
    """Plain JSON data from models, lists of models and dicts."""
    if isinstance(obj, BaseModel):
        return obj.model_dump(mode="json")
    if isinstance(obj, list):
        return [dump(x) for x in obj]
    return obj


def write_json(target: Path, name: str, data: Any) -> int:
    """Validate against EXPORT_MODELS[name] and write atomically with sorted keys. Returns the item count."""
    key = "buildings/<id>/" + name.split("/")[-1] if name.startswith("buildings/") else name
    adapter = TypeAdapter(EXPORT_MODELS.get(key) or BUILDING_EXTRA[key])
    clean = adapter.dump_python(adapter.validate_python(dump(data)), mode="json")
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(f".tmp{os.getpid()}")
    tmp.write_text(json.dumps(clean, sort_keys=True, ensure_ascii=False, indent=1) + "\n")
    os.replace(tmp, target)
    return len(clean) if isinstance(clean, list) else 1


def validate_file(target: Path, name: str) -> int:
    key = "buildings/<id>/" + name.split("/")[-1] if name.startswith("buildings/") else name
    data = TypeAdapter(EXPORT_MODELS.get(key) or BUILDING_EXTRA[key]).validate_json(target.read_text())
    return len(data) if isinstance(data, list) else 1


# --------------------------------------------------------------------------- builders (also used by the MCP server)

def budget_report() -> BudgetReport:
    b = config()["budget"]
    lines = sorted((BudgetLine(**r) for r in budget_lines()), key=lambda r: (-r.cost_usd, r.workstream, r.step, r.model))
    spent = round(spent_usd(), 6)
    return BudgetReport(total_usd=b["total_usd"], spent_usd=spent, remaining_usd=round(b["total_usd"] - spent, 6),
                        stop_usd=b["stop_usd"], lines=lines)


def signals_by_id(ids: list[str]) -> dict[str, Signal]:
    if not ids:
        return {}
    return {s.signal_id: s for s in read_rows("signals", "WHERE signal_id IN (SELECT unnest(?))", [sorted(set(ids))])}


def chain_exports(where: str = "", params: list | None = None) -> list[ChainExport]:
    chains = sorted(read_rows("chains", where, params), key=lambda c: (c.tender_published, c.chain_id))
    links = {c.chain_id: [ChainLink.model_validate(x) for x in json.loads(c.links_json or "[]")] for c in chains}
    sigs = signals_by_id([lk.signal_id for ls in links.values() for lk in ls])
    out = []
    for c in chains:
        found = sorted((sigs[lk.signal_id] for lk in links[c.chain_id] if lk.signal_id in sigs),
                       key=lambda s: (s.public_date, s.signal_id))
        out.append(ChainExport(chain=c, links=links[c.chain_id], signals=found))
    return out


def building_evidence(bid: str, out: Path) -> dict[str, str]:
    """buildings/<id>/signals.json (the signals that the twin items cite) and chains.json (the chains to the
    tenders of the twin items). Reads the items.json that ws5 wrote."""
    items = json.loads((out / "buildings" / bid / "items.json").read_text())
    refs = sorted({i["timeline"]["tender_ref"] for i in items if i["timeline"].get("tender_ref")})
    sigs = signals_by_id([s for i in items for s in i.get("signal_ids") or []])
    data = {"signals.json": sorted(sigs.values(), key=lambda s: (s.public_date, s.signal_id)),
            "chains.json": chain_exports("WHERE tender_ref IN (SELECT unnest(?))", [refs]) if refs else []}
    return {f"buildings/{bid}/{f}": f"written, {write_json(out / 'buildings' / bid / f, f'buildings/{bid}/{f}', d)} items"
            for f, d in data.items()}


def building_ids() -> list[str]:
    idx = path("ui_data") / "buildings" / "index.json"
    if idx.exists():
        return list(json.loads(idx.read_text()))
    return sorted(r[0] for r in connect().execute("SELECT building_id FROM buildings").fetchall())


def dataset_counts() -> dict[str, int]:
    con = connect()
    one = lambda q: int(con.execute(q).fetchone()[0] or 0)  # noqa: E731
    return {
        "notices": one("SELECT count(*) FROM notices WHERE origin = 'dataset' AND NOT coalesce(stub, false)"),
        "tenders": one("SELECT count(DISTINCT tender_id) FROM notices WHERE origin = 'dataset'"),
        "countries": one("SELECT count(DISTINCT country) FROM notices WHERE origin = 'dataset'"),
        "ted_api_notices": one("SELECT count(*) FROM notices WHERE origin = 'ted_api'"),
        "buyers": one("SELECT count(*) FROM buyers"),
        "procedures": one("SELECT count(*) FROM procedures"),
        "signals": one("SELECT count(*) FROM signals"),
        "signal_sources": one("SELECT count(DISTINCT source) FROM signals"),
        "installed_base": one("SELECT count(*) FROM installed_base"),
        "chains": one("SELECT count(*) FROM chains"),
        "predictions": one("SELECT count(*) FROM predictions"),
    }


def _inputs_time() -> datetime:
    files = [*path("tables").glob("*/*.parquet"), *path("cases").glob("*.yaml"), *path("suppliers").glob("*.yaml"),
             *path("playbooks").glob("*/*.*"), path("ops_sqlite")]
    newest = max((f.stat().st_mtime for f in files if f.exists() and not f.name.startswith("_")), default=0)
    return datetime.fromtimestamp(newest).replace(microsecond=0)


def _from_hook(name: str, target: Path, file: str) -> str:
    """Write a file from another workstream's function. A list or a model is the file content. Any other return
    value means the function wrote the file itself: then it is validated and rewritten with sorted keys."""
    try:
        data = hook(*HOOKS[name])()
    except NotReady as e:
        return f"skipped ({e})"
    except FileNotFoundError as e:  # the run that the function reads has not happened yet
        return f"skipped ({name}: {e.filename} is missing)"
    if isinstance(data, (list, BaseModel)):
        return f"written, {write_json(target, file, data)} items"
    if not target.exists():
        return f"skipped ({name} wrote nothing)"
    return f"written by {name}, {write_json(target, file, json.loads(target.read_text()))} items"


def export_ui(out: Path | None = None) -> dict[str, str]:
    """Write every export file. Returns file -> status."""
    out = out or path("ui_data")
    status: dict[str, str] = {}
    w = lambda name, data: status.__setitem__(name, f"written, {write_json(out / name, name, data)} items")  # noqa: E731

    w("budget.json", budget_report())
    w("chains.json", chain_exports())
    w("cases.json", cases_export())
    status["backtest.json"] = _from_hook("backtest_report", out / "backtest.json", "backtest.json")
    status["playbooks.json"] = _from_hook("playbooks_export", out / "playbooks.json", "playbooks.json")
    w("funnel.json", funnel.runs())  # after backtest.json: the funnel takes its cost per signal and per hit from it
    status["cards.json"] = _from_hook("cards_export", out / "cards.json", "cards.json")
    suppliers = load_profiles()
    w("suppliers.json", suppliers)  # after the ws6 export, which also writes this file

    bids = building_ids()
    for bid in bids:
        for f in ("building.json", "items.json", "events.json"):
            name, p = f"buildings/{bid}/{f}", out / "buildings" / bid / f
            status[name] = f"valid, {validate_file(p, name)} items (written by ws5)" if p.exists() else "missing (run backcast cascade)"
        if (out / "buildings" / bid / "items.json").exists():
            status.update(building_evidence(bid, out))

    cards = out / "cards.json"
    weeks = sorted({c["week"] for c in json.loads(cards.read_text())}) if cards.exists() else []
    meta = ExportMeta(generated_at=_inputs_time(), version=importlib.metadata.version("backcast"), dataset=dataset_counts(),
                      links=LINKS, default_building=bids[0] if bids else None, weeks=weeks,
                      suppliers=sorted(p.supplier_id for p in suppliers))
    w("meta.json", meta)
    return status


def read_export(name: str) -> Any:
    """One exported file as plain JSON, or None when it is not there."""
    p = (path("ui_data") / name).resolve()
    if not p.is_relative_to(path("ui_data").resolve()) or p.suffix != ".json" or not p.exists():
        return None
    return json.loads(p.read_text())


if __name__ == "__main__":
    print(json.dumps(export_ui(), indent=1))
