"""The `backcast` command line (spec 10.1). Every command prints the ASCII logo first (`backcast --quiet ...` hides it).

Commands call the workstream functions. A function that is not there yet gives a clear message, not a traceback.
Every command that can call an LLM has --dry-run: it counts the items and prints the cost estimate only.
"""
from __future__ import annotations

import importlib.metadata
import json
import os
from datetime import date
from typing import Any, Optional

import typer
from rich import box
from rich.console import Console
from rich.table import Table

from backcast.banner import ACCENT, print_banner
from backcast.export import NotReady, call, hook

console = Console()
app = typer.Typer(name="backcast", help="See public tenders before they drop.", no_args_is_help=True,
                  add_completion=False, pretty_exceptions_enable=False)
factory_app = typer.Typer(help="Playbook factory: mine, propose, compile, backtest, gate, retire.", no_args_is_help=True)
case_app = typer.Typer(help="Deep cases (cases/*.yaml).", no_args_is_help=True)
export_app = typer.Typer(help="Static exports.", no_args_is_help=True)
app.add_typer(factory_app, name="factory")
app.add_typer(case_app, name="case")
app.add_typer(export_app, name="export")

# kit colors (brand/tokens.json)
MUTED, GOOD, WARN, BAD = "#67638a", "#2f8a3e", "#b44a0d", "#d23f31"

# functions that ws2, ws4 and ws6 build in parallel: the first candidate that exists wins
HOOKS: dict[str, tuple[str, ...]] = {
    "detect": ("backcast.detective.engine:detect", "backcast.detective.detect:run", "backcast.detective.detect:detect", "backcast.detective:detect",
               "backcast.detective.run:run"),
    "factory": ("backcast.factory.loop:factory_run", "backcast.factory.run:run", "backcast.factory:run", "backcast.factory.factory:run"),
    "backtest": ("backcast.backtest.report:backtest_run", "backcast.backtest.harness:run", "backcast.backtest.run:run", "backcast.backtest:run"),
    "desk": ("backcast.desk.run:desk_run", "backcast.desk.run:run", "backcast.desk.desk:run", "backcast.desk:run"),
    "brief": ("backcast.desk.run:get_brief", "backcast.brief.brief:brief", "backcast.brief.brief:build", "backcast.brief.run:run", "backcast.brief:brief"),
}

FAMILIES: dict[str, list[str]] = {
    "papers_grants": ["research_fi", "cordis"],
    "permits_construction": ["construction", "press"],
    "minutes": ["minutes"],
    "contract_clock": ["ted_history"],
    "remote_sensing": [],
}


# --------------------------------------------------------------------------- output helpers

def table(rows: list[dict], title: str | None = None) -> Table:
    t = Table(title=title, box=box.SIMPLE_HEAD, header_style=f"bold {ACCENT}", border_style=MUTED, title_style="bold")
    cols = list(dict.fromkeys(k for r in rows for k in r))
    for c in cols:
        t.add_column(c, justify="right" if all(isinstance(r.get(c), (int, float)) for r in rows if r.get(c) is not None) else "left")
    for r in rows:
        t.add_row(*[_cell(r.get(c)) for c in cols])
    return t


def _cell(v: Any) -> str:
    if v is None:
        return ""
    if isinstance(v, float):
        return f"{v:,.4f}".rstrip("0").rstrip(".")
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False, default=str)[:120]
    return str(v)


def show(result: Any, title: str | None = None) -> None:
    """A report dict as a key/value table, a list of dicts as a table, anything else as JSON."""
    if hasattr(result, "model_dump"):
        result = result.model_dump(mode="json")
    if isinstance(result, dict) and all(not isinstance(v, (dict, list)) or len(json.dumps(v, default=str)) <= 120
                                        for v in result.values()):
        console.print(table([{"key": k, "value": _cell(v)} for k, v in result.items()], title))
    elif isinstance(result, list) and result and all(isinstance(r, dict) for r in result):
        console.print(table(result, title))
    elif result is not None:
        if title:
            console.print(f"[bold]{title}[/]")
        console.print_json(json.dumps(result, ensure_ascii=False, default=str))


def run_hook(name: str, **kwargs: Any) -> Any:
    """Call a workstream function. Exits with a clear message when it is not there yet."""
    try:
        return call(hook(*HOOKS[name]), **kwargs)
    except NotReady as e:
        console.print(f"[{WARN}]{name}: {e}[/]\nThe workstream that owns this step has not shipped it yet. Try again later.")
        raise typer.Exit(2)


def _spent() -> float:
    from backcast.llm.client import spent_usd
    return spent_usd()


def _record_fetch(name: str, rep: dict, cost: float) -> None:
    """A funnel run for one connector run (spec 7.10), from the counts the connector reports."""
    from backcast import funnel
    stages = [("items fetched", rep.get("candidates"), "Items the connector fetched"),
              ("items after the prefilter", rep.get("shortlist", rep.get("title_shortlist")), "Deterministic prefilter"),
              ("items read by an LLM", rep.get("llm_items"), "Cheap tier on the shortlist only"),
              ("signals extracted", rep.get("signals"), "URL, public date and exact quote required")]
    st = [dict(stage=s, count=int(n), rule=r, llm_cost_usd=round(cost, 6) if s == "items read by an LLM" else 0.0)
          for s, n, r in stages if isinstance(n, int)]
    if st:
        funnel.record(f"fetch-{name}-{date.today().isoformat()}", "fetch", st)


# --------------------------------------------------------------------------- app

@app.callback(invoke_without_command=True)
def main(ctx: typer.Context,
         quiet: bool = typer.Option(False, "--quiet", "-q", help="Do not print the logo banner."),
         version: bool = typer.Option(False, "--version", help="Print the banner and the version.")) -> None:
    if not (quiet or os.environ.get("BACKCAST_QUIET")):
        print_banner(console)
    if version:
        console.print(f"backcast {importlib.metadata.version('backcast')}")
        raise typer.Exit()
    if ctx.invoked_subcommand is None:
        console.print(ctx.get_help())


@app.command()
def ingest(ted: bool = typer.Option(True, help="Also pull the older TED notices (TED search API, cached).")) -> None:
    """Dataset and TED notices into the tables (notices, buyers, contract clock signals)."""
    from backcast.connectors import hf_dataset
    rep = hf_dataset.run()
    show({k: v for k, v in rep.items() if not isinstance(v, dict)}, "dataset")
    if ted:
        from backcast.connectors import ted_history
        show(ted_history.run(), "TED history")


@app.command()
def link() -> None:
    """Procedures: the notice history of each purchase, with prior information links."""
    from backcast.linker import procedures
    show(procedures.run(), "procedures")


@app.command()
def fetch(family: str = typer.Argument(..., help=f"A family ({', '.join(FAMILIES)}) or a connector name."),
          dry_run: bool = typer.Option(False, "--dry-run", help="Count items and estimate the LLM cost only."),
          llm: bool = typer.Option(True, help="Use the LLM extraction step where the connector has one.")) -> None:
    """Run the source connectors of one signal family."""
    names = FAMILIES.get(family, [family])
    if not names:
        console.print(f"[{WARN}]No connector for {family} yet.[/]")
        raise typer.Exit(2)
    for name in names:
        before = _spent()
        if name == "construction":
            from backcast.cascade import signals as SG, twin
            rep = SG.fitout_signals(SG.fitout_candidates(), dry_run=True)[1] if dry_run else twin.write_signals(use_llm=llm)
        elif name == "ted_history":
            if dry_run:
                show({"connector": name, "llm_items": 0, "est_usd": 0.0}, name)
                continue
            from backcast.connectors import ted_history
            rep = ted_history.run()
        elif name in ("research_fi", "cordis", "minutes", "press"):
            mod = __import__(f"backcast.connectors.{name}", fromlist=["run"])
            rep = call(mod.run, dry_run=dry_run, use_llm=llm)
        else:
            console.print(f"[{BAD}]Unknown family or connector: {name}[/]")
            raise typer.Exit(1)
        if not dry_run:
            _record_fetch(name, rep, _spent() - before)
        show(rep, name)


@app.command()
def detect(sample: Optional[int] = typer.Option(None, help="Run the tender detective on a sample of N tenders."),
           tender: Optional[str] = typer.Option(None, help="Run it on one tender id."),
           dry_run: bool = typer.Option(False, "--dry-run")) -> None:
    """Tender detective: search backwards from real tenders for the signals before them."""
    if sample is None and tender is None:
        sample = 120
    show(run_hook("detect", sample=sample, tender_ref=tender, dry_run=dry_run), "detective")


@app.command()
def papers(dry_run: bool = typer.Option(False, "--dry-run"),
           build_only: bool = typer.Option(False, help="Rebuild tables from data/papers, no LLM."),
           from_cache: bool = typer.Option(False, help="Reuse the pulled snippets.")) -> None:
    """Paper reader and installed base (ws3)."""
    from backcast.papers.run import app as papers_app
    args = [f for f, on in (("--dry-run", dry_run), ("--build-only", build_only), ("--from-cache", from_cache)) if on]
    papers_app(args, standalone_mode=False)


@factory_app.command("run")
def factory_run(dry_run: bool = typer.Option(False, "--dry-run")) -> None:
    """Mine, propose, compile, backtest, gate and retire playbooks."""
    show(run_hook("factory", dry_run=dry_run), "factory")


@app.command()
def backtest(playbook: Optional[str] = typer.Option(None, help="One playbook id."),
             fold: Optional[int] = typer.Option(None, help="Fold number."),
             dry_run: bool = typer.Option(False, "--dry-run")) -> None:
    """Backtest the playbooks on the held-out period."""
    res = run_hook("backtest", playbook_id=playbook, playbook=playbook, fold=fold, dry_run=dry_run)
    if isinstance(res, dict) and "slices" in res:  # ws4 summary: a full run also refreshes the report files
        if playbook is None and fold is None:
            call(hook("backcast.backtest.report:write_report"), summary=res)
        res = res["slices"].get("overall") or {pid: e["results"].get("test") for pid, e in res["playbooks"].items()}
    show(res, "backtest")


@app.command()
def cascade(building_id: str, llm: bool = typer.Option(True, help="Use the vision and fit-out LLM steps."),
            dry_run: bool = typer.Option(False, "--dry-run", help="Estimate the fit-out LLM cost only.")) -> None:
    """Building cascade: floor plans, rooms, the room-to-purchase map and the twin export."""
    from backcast.cascade import sources
    if building_id != sources.BUILDING_ID:
        console.print(f"[{WARN}]Only {sources.BUILDING_ID} has a cascade so far.[/]")
        raise typer.Exit(2)
    if dry_run:
        from backcast.cascade import signals as SG
        show(SG.fitout_signals(SG.fitout_candidates(), dry_run=True)[1], "fit-out estimate (plan vision calls are cached)")
        return
    from backcast.cascade import twin
    twin.main([] if llm else ["--no-llm"])


@app.command()
def desk(week: Optional[str] = typer.Option(None, help="ISO week, for example 2026-W48. Default: the latest week of the data."),
         supplier: Optional[str] = typer.Option(None, help="Supplier id."),
         dry_run: bool = typer.Option(False, "--dry-run")) -> None:
    """Signal desk: rank, review and cap the signal cards (at most 20 per supplier per week)."""
    show(run_hook("desk", week=week, supplier_id=supplier, supplier=supplier, dry_run=dry_run), "desk")


@app.command()
def brief(signal_id: str, supplier: Optional[str] = typer.Option(None, help="Supplier id."),
          dry_run: bool = typer.Option(False, "--dry-run")) -> None:
    """Supplier brief for one signal or card."""
    res = run_hook("brief", signal_id=signal_id, supplier_id=supplier, dry_run=dry_run)
    if res is None:
        console.print(f"[{WARN}]No brief for {signal_id}. Briefs come with the signal cards: run `backcast desk` first.[/]")
        raise typer.Exit(1)
    show(res, "brief")


@case_app.command("run")
def case_run(case_id: str) -> None:
    """Show a deep case timeline and check every verified quote against the fetched source."""
    from backcast import cases
    try:
        c = cases.load_case(case_id)
    except FileNotFoundError:
        console.print(f"[{BAD}]No case {case_id}. Cases: {', '.join(p.stem for p in sorted(cases.path('cases').glob('*.yaml')))}[/]")
        raise typer.Exit(1)
    console.print(f"[bold]{c.title}[/]\n[{MUTED}]{c.summary}[/]")
    rows, bad = [], 0
    for e in sorted(c.events, key=lambda e: e.date):
        ok = cases.quote_found(e) if e.verified and e.quote else None
        bad += ok is False
        mark = {True: f"[{GOOD}]found[/]", False: f"[{BAD}]not found[/]", None: ""}[ok]
        rows.append({"date": str(e.date), "kind": e.kind, "title": e.title[:70], "source": e.source, "quote": mark})
    console.print(table(rows))
    if c.lead_days is not None:
        console.print(f"lead time: [bold {ACCENT}]{c.lead_days} days[/]")
    for note in c.corrections:
        console.print(f"[{WARN}]correction:[/] {note}")
    if bad:
        raise typer.Exit(1)


@export_app.command("ui")
def export_ui() -> None:
    """Write the static JSON for the UI, the twin, the deck and the cover to ui/public/data/."""
    from backcast.export import export_ui as run
    st = run()
    console.print(table([{"file": f, "status": s} for f, s in st.items()], "ui/public/data"))


@app.command()
def budget() -> None:
    """LLM spend by workstream, step and model, and the amount left."""
    from backcast.export import budget_report
    r = budget_report()
    console.print(table([ln.model_dump() for ln in r.lines], "LLM spend"))
    color = BAD if r.spent_usd >= r.stop_usd else GOOD
    console.print(f"spent [bold {color}]USD {r.spent_usd:.4f}[/] of {r.total_usd:.2f}, remaining USD {r.remaining_usd:.4f}, "
                  f"non-demo calls stop at USD {r.stop_usd:.2f}")


@app.command("funnel")
def funnel_cmd(run_id: Optional[str] = typer.Argument(None, help="Run id. Without it: list the runs.")) -> None:
    """Funnel stage counts, the rule at each stage, and the LLM cost at each stage."""
    from backcast import funnel
    if run_id is None:
        console.print(table([{"run_id": r.run_id, "kind": r.kind, "created_at": str(r.created_at), "stages": len(r.stages)}
                             for r in funnel.runs()], "funnel runs"))
        return
    r = funnel.get(run_id)
    if r is None:
        console.print(f"[{BAD}]No funnel run {run_id}.[/]")
        raise typer.Exit(1)
    console.print(table([s.model_dump() for s in r.stages], f"funnel {r.run_id} ({r.kind}, {r.created_at:%Y-%m-%d})"))
    console.print(f"cost per signal: USD {r.cost_per_signal_usd}, cost per hit: USD {r.cost_per_hit_usd}")


if __name__ == "__main__":
    app()
