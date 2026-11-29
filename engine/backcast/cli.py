"""The `backcast` command line (spec 10.1). Every command and every help page prints the ASCII logo first.
`--quiet` or `-q` anywhere on the line, or BACKCAST_QUIET=1, hides it.

Commands call the workstream functions. A function that is not there yet gives a clear message, not a traceback.
Every command that can call an LLM has --dry-run: it counts the items and prints the cost estimate only.
"""
from __future__ import annotations

import importlib.metadata
import json
import os
from datetime import date
from typing import Any, Callable, Optional

import click
import typer
from rich import box
from rich.console import Console
from rich.table import Table
from typer.core import TyperGroup

from backcast.banner import ACCENT, print_banner
from backcast.export import NotReady, brief_for, call, hook, iso_week, supplier_ids

console = Console()
QUIET = ("-q", "--quiet")


def _quiet(ctx: click.Context) -> bool:
    return bool(ctx.meta.get("quiet") or os.environ.get("BACKCAST_QUIET"))


class BannerGroup(TyperGroup):
    """The root group: the banner also tops `backcast`, `backcast --help`, and --quiet works after a subcommand."""

    def parse_args(self, ctx: click.Context, args: list[str]) -> list[str]:
        if any(a in QUIET for a in args):  # no command has another -q, so take it from any position
            ctx.meta["quiet"] = True
            args = [a for a in args if a not in QUIET]
        return super().parse_args(ctx, args)

    def format_help(self, ctx: click.Context, formatter: click.HelpFormatter) -> None:
        if not _quiet(ctx):
            print_banner(console)
        super().format_help(ctx, formatter)


app = typer.Typer(name="backcast", help="See public tenders before they drop.", no_args_is_help=True, cls=BannerGroup,
                  add_completion=False, pretty_exceptions_enable=False)
factory_app = typer.Typer(help="Playbook factory: mine, propose, compile, backtest, gate, retire.", no_args_is_help=True)
case_app = typer.Typer(help="Deep cases (cases/*.yaml).", no_args_is_help=True)
export_app = typer.Typer(help="Static exports.", no_args_is_help=True)
app.add_typer(factory_app, name="factory")
app.add_typer(case_app, name="case")
app.add_typer(export_app, name="export")

# kit colors (brand/tokens.json)
MUTED, GOOD, WARN, BAD = "#67638a", "#2f8a3e", "#b44a0d", "#d23f31"
DRY_HELP = "Count items and estimate the LLM cost only."


def flag(default: bool, *decls: str, help: str) -> Any:
    """A boolean option without the misleading <bool> type column in the help."""
    return typer.Option(default, *decls, help=help, metavar="")


# workstream in the ledger -> budget slice in config.yaml (spec 6.2.6)
SLICES = {"dev": "dev", "ws8": "cases", "cases": "cases", "ws1": "extract", "ws2": "extract", "ws3": "extract",
          "detective": "extract", "ws4": "factory", "factory": "factory", "ws5": "cascade", "ws6": "desk", "desk": "desk",
          "demo": "demo"}

# functions that ws2, ws4 and ws6 build in parallel: the first candidate that exists wins
HOOKS: dict[str, tuple[str, ...]] = {
    "detect": ("backcast.detective.engine:detect", "backcast.detective.detect:run", "backcast.detective.detect:detect", "backcast.detective:detect",
               "backcast.detective.run:run"),
    "factory": ("backcast.factory.loop:factory_run", "backcast.factory.run:run", "backcast.factory:run", "backcast.factory.factory:run"),
    "backtest": ("backcast.backtest.report:backtest_run", "backcast.backtest.harness:run", "backcast.backtest.run:run", "backcast.backtest:run"),
    "desk": ("backcast.desk.run:desk_run", "backcast.desk.run:run", "backcast.desk.desk:run", "backcast.desk:run"),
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
        t.add_row(*[_cell(r.get(c), c) for c in cols])
    return t


def _cell(v: Any, col: str = "") -> str:
    if v is None:
        return ""
    if v == [] or v == {}:
        return "none"
    if isinstance(v, float):  # money with fixed decimals, so the column lines up
        return f"{v:,.4f}" if "usd" in col else f"{v:,.4f}".rstrip("0").rstrip(".")
    if isinstance(v, (dict, list)):
        return json.dumps(v, ensure_ascii=False, default=str)[:120]
    return str(v)


def show(result: Any, title: str | None = None) -> None:
    """A dict as a key/value table plus one table per nested list or dict, a list of dicts as a table (one key/value
    table per item when it has more than 6 fields), a list of pairs (name, count) as a two-column table, and a list
    of strings as a one-column table."""
    if hasattr(result, "model_dump"):
        result = result.model_dump(mode="json")
    if isinstance(result, dict):
        nested = {k: v for k, v in result.items() if isinstance(v, (dict, list)) and v}
        flat = [{"key": k, "value": _cell(v, k)} for k, v in result.items() if k not in nested]
        if flat:
            console.print(table(flat, title))
        for k, v in nested.items():
            show(v, f"{title}: {k}" if title else k)
    elif isinstance(result, list) and result:
        if all(isinstance(r, dict) for r in result) and len({k for r in result for k in r}) > 6:
            for i, r in enumerate(result, 1):  # too wide for one row each: one key/value table per item
                show(r, f"{title} {i}" if title else str(i))
        elif all(isinstance(r, dict) for r in result):
            console.print(table(result, title))
        elif all(isinstance(r, (list, tuple)) and len(r) == 2 for r in result):
            console.print(table([{"name": a, "value": b} for a, b in result], title))
        else:
            console.print(table([{title or "value": _cell(r)} for r in result]))
    elif result is not None:
        console.print(f"{title}: {_cell(result)}" if title else _cell(result))


def run_hook(name: str, fn: Callable | None = None, **kwargs: Any) -> Any:
    """Call a workstream function (or fn). A missing function or a bad id or value gives one clear line, no traceback."""
    try:
        return call(fn or hook(*HOOKS[name]), **kwargs)
    except NotReady as e:
        console.print(f"[{WARN}]{name}: {e}[/]\nThe workstream that owns this step has not shipped it yet. Try again later.")
        raise typer.Exit(2)
    except (KeyError, ValueError) as e:
        console.print(f"[{BAD}]{name}: {e.args[0] if e.args else repr(e)}[/]")
        raise typer.Exit(1)


def _week(week: str | None) -> str | None:
    try:
        return iso_week(week)
    except ValueError as e:
        raise typer.BadParameter(str(e), param_hint="--week") from None


def _supplier(supplier: str | None) -> str | None:
    if supplier is not None and supplier not in (known := supplier_ids()):
        raise typer.BadParameter(f"no supplier {supplier!r}. Suppliers: {', '.join(known)}", param_hint="--supplier")
    return supplier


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
         quiet: bool = flag(False, *QUIET, help="Do not print the logo banner. Works anywhere on the line."),
         version: bool = flag(False, "--version", help="Print the banner and the version.")) -> None:
    # BannerGroup.parse_args takes --quiet out of the line, so `quiet` is here for the help page only
    if ctx.invoked_subcommand is None and not version:
        click.echo(ctx.get_help(), nl=False)  # the help page prints the banner itself
        raise typer.Exit()
    if not _quiet(ctx):
        print_banner(console)
    if version:
        console.print(f"backcast {importlib.metadata.version('backcast')}")
        raise typer.Exit()


@app.command()
def ingest(ted: bool = flag(True, "--ted/--no-ted", help="Also pull the older TED notices (TED search API, cached).")) -> None:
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
          dry_run: bool = flag(False, "--dry-run", help=DRY_HELP),
          llm: bool = flag(True, "--llm/--no-llm", help="Use the LLM extraction step where the connector has one.")) -> None:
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
           tender: Optional[str] = typer.Option(None, help="Run it on one notice ref, for example ted:FI:340043-2026."),
           dry_run: bool = flag(False, "--dry-run", help=DRY_HELP)) -> None:
    """Tender detective: search backwards from real tenders for the signals before them."""
    if sample is None and tender is None:
        sample = 120
    if tender is not None:
        from backcast.db.store import connect
        if not connect().execute("SELECT 1 FROM notices WHERE notice_ref = ? LIMIT 1", [tender]).fetchone():
            raise typer.BadParameter(f"no notice {tender!r} in the notices table. Refs look like ted:FI:340043-2026.",
                                     param_hint="--tender")
    show(run_hook("detect", sample=sample, tender_ref=tender, dry_run=dry_run), "detective")


@app.command()
def papers(dry_run: bool = flag(False, "--dry-run", help=DRY_HELP),
           build_only: bool = flag(False, "--build-only", help="Rebuild tables from data/papers, no LLM."),
           from_cache: bool = flag(False, "--from-cache", help="Reuse the pulled snippets.")) -> None:
    """Paper reader and installed base (ws3)."""
    from backcast.papers.run import app as papers_app
    args = [f for f, on in (("--dry-run", dry_run), ("--build-only", build_only), ("--from-cache", from_cache)) if on]
    papers_app(args, standalone_mode=False)


@factory_app.command("run")
def factory_run(dry_run: bool = flag(False, "--dry-run", help=DRY_HELP)) -> None:
    """Mine, propose, compile, backtest, gate and retire playbooks."""
    show(run_hook("factory", dry_run=dry_run), "factory")


@app.command()
def backtest(playbook: Optional[str] = typer.Option(None, help="One playbook id."),
             fold: Optional[int] = typer.Option(None, min=0, max=2, help="0: train and test, 1 or 2: a stability fold. Default: all."),
             dry_run: bool = flag(False, "--dry-run", help=DRY_HELP),
             report: bool = flag(False, "--report", help="Show the result of the last full run (backtest.json). Runs nothing.")) -> None:
    """Backtest the live and candidate playbooks on the held-out period."""
    if report:
        show(_backtest_report(), "backtest: last full run")
        return
    if dry_run:
        show(run_hook("backtest", _backtest_estimate, playbook=playbook, fold=fold), "backtest dry run")
        return
    res = run_hook("backtest", playbook_id=playbook, playbook=playbook, fold=fold)
    if isinstance(res, dict) and "slices" in res:  # ws4 summary: a full run also refreshes the report files
        if playbook is None and fold is None:
            call(hook("backcast.backtest.report:write_report"), summary=res)
        # The "overall" slice of a --playbook run covers that one playbook only, so show its own test result instead.
        res = (res["slices"].get("overall") if playbook is None else None) or {
            pid: e["results"].get("test") for pid, e in res["playbooks"].items()}
    show(res, "backtest")


def _backtest_report() -> dict:
    """The headline of the published run: how many playbooks were tested and went live, and the overall test result."""
    from backcast.export import read_export
    b = read_export("backtest.json")
    if not b:
        console.print(f"[{BAD}]No backtest.json yet. Run backcast backtest first.[/]")
        raise typer.Exit(1)
    o = b["overall"]
    return {"run_id": b["run_id"], "test_period": " to ".join(b["test_period"]), "playbooks_tested": len(b["by_playbook"]),
            "live": b["n_live"], "candidate": b["n_candidate"],
            **{k: o[k] for k in ("hits", "false_alarms", "pending", "precision", "median_lead_days")}}


def _backtest_estimate(playbook: str | None, fold: int | None) -> list[dict]:
    """The LLM steps that a backtest would run: one call per step for each signal that passes the trigger up to the
    end of the last period. An upper bound: cached calls cost nothing.
    shortcut: composes the ws4 harness and runtime; switch to backtest_run(dry_run=True) when ws4 adds it."""
    from backcast.backtest import harness as H
    from backcast.backtest.report import FOLDS
    from backcast.factory import runtime as R
    files = [R.find(playbook)] if playbook else R.playbook_files()  # a bad id fails before the data loads
    d, P = H.data(), H.periods()
    end = max(P[f].end for f in FOLDS[fold])
    rows = []
    for f in files:
        pb = R.load(f)
        trig = H.triggered(pb, d, end) if pb.llm_steps else []
        rows.append({"playbook": pb.id, "llm_steps": len(pb.llm_steps), "triggered": len(trig),
                     "llm_calls": len(trig) * len(pb.llm_steps),
                     "estimate_usd": round(float(sum(R.run_llm_steps(pb, ctx, dry_run=True) for ctx in trig)), 4)})
    rows.append({"playbook": "total", "llm_calls": sum(r["llm_calls"] for r in rows),
                 "estimate_usd": round(float(sum(r["estimate_usd"] for r in rows)), 4)})
    return rows


@app.command()
def cascade(building_id: str, llm: bool = flag(True, "--llm/--no-llm", help="Use the vision and fit-out LLM steps."),
            dry_run: bool = flag(False, "--dry-run", help="Estimate the fit-out LLM cost only.")) -> None:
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
def desk(week: Optional[str] = typer.Option(None, help="ISO week: 2026-W48 or 2026-48. Default: the latest week of the data."),
         supplier: Optional[str] = typer.Option(None, help="Supplier id."),
         dry_run: bool = flag(False, "--dry-run", help=DRY_HELP)) -> None:
    """Signal desk: rank, review and cap the signal cards (at most 20 per supplier per week)."""
    week, supplier = _week(week), _supplier(supplier)
    show(run_hook("desk", week=week, supplier_id=supplier, supplier=supplier, dry_run=dry_run), "desk")


@app.command()
def brief(signal_id: str, supplier: Optional[str] = typer.Option(None, help="Supplier id.")) -> None:
    """Supplier brief for one signal or card. It reads the briefs that `backcast desk` wrote and calls no LLM."""
    try:
        res = brief_for(signal_id, _supplier(supplier))
    except LookupError as e:
        console.print(f"[{WARN}]{e}[/]")
        raise typer.Exit(1)
    show_brief(res)


def show_brief(b: dict) -> None:
    """The brief as short tables: the fields a seller reads, not the evidence JSON."""
    pi = b.get("price_intel") or {}
    show({"signal_id": b["signal_id"], "supplier_id": b["supplier_id"], "incumbent": pi.get("incumbent"),
          **{k: pi.get(k) for k in ("p25_eur", "p50_eur", "p75_eur")}, "price_note": pi.get("note")}, "brief")
    show([{"role": c["role"], "name": c.get("name"), "source": c.get("source_url")} for c in b.get("contacts", [])],
         "contacts")
    show([{"instrument": f"{i.get('brand') or ''} {i.get('model') or ''}".strip(), "class": i.get("instrument_class"),
           "lab": i.get("lab") or i.get("org_name"), "years": f"{i.get('first_year')}-{i.get('last_year')}",
           "replace_by": i.get("replacement_due_year"), "mentions": i.get("n_mentions")}
          for i in b.get("installed_base", [])], "installed base")
    show([{"date": a.get("date"), "company": a.get("company"), "value_eur": a.get("value_eur"), "title": a.get("title")}
          for a in pi.get("past_awards", [])], "past awards")
    for k in ("talking_points", "spec_gaps", "questions"):
        show(b.get(k), k.replace("_", " "))
    show(b.get("bid_notes"), "bid notes")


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
    span = cases.lead_span(c)
    if c.lead_days is not None and span:
        console.print(f"lead time: [bold {ACCENT}]{c.lead_days} days[/] from {span[0].date} ({span[0].kind}: "
                      f"{span[0].title[:60]}) to the first tender on {span[1].date}")
    elif c.lead_days is not None:
        console.print(f"lead time: [bold {ACCENT}]{c.lead_days} days[/]")
    else:
        console.print(f"[{MUTED}]lead time: n/a (no verified signal event before a tender)[/]")
    for note in c.corrections:
        console.print(f"[{WARN}]correction:[/] {note}")
    if bad:
        console.print(f"[{WARN}]{bad} quote(s) not found. Fetch the case sources with `uv run python -m backcast.cases`. "
                      "Dataset quotes (source hf) also need data/raw/hf.[/]")
        raise typer.Exit(1)


@export_app.command("ui")
def export_ui() -> None:
    """Write the static JSON for the UI, the twin, the deck and the cover to ui/public/data/."""
    from backcast.export import export_ui as run
    st = run()
    console.print(table([{"file": f, "status": s} for f, s in st.items()], "ui/public/data"))


@app.command()
def budget() -> None:
    """LLM spend by workstream, step and model, the spend of each budget slice, and the amount left."""
    from backcast.config import config
    from backcast.export import budget_report
    r = budget_report()
    lines: dict[tuple, dict] = {}
    for ln in r.lines:  # one row for the steps that differ only after the colon, such as keywords:fi
        step = ln.step.split(":")[0] + ":*" if ":" in ln.step else ln.step
        row = lines.setdefault((ln.workstream, step, ln.model), {"workstream": ln.workstream, "step": step,
                               "model": ln.model.split("/")[-1], "calls": 0, "cost_usd": 0.0})
        row["calls"] += ln.calls
        row["cost_usd"] += ln.cost_usd
    console.print(table(sorted(lines.values(), key=lambda x: -x["cost_usd"]), "LLM spend"))
    slices = {k: {"slice": k, "budget_usd": float(v), "spent_usd": 0.0, "left_usd": float(v), "workstreams": []}
              for k, v in config()["budget"]["slices_usd"].items()}
    for ln in r.lines:
        s = slices.setdefault(SLICES.get(ln.workstream, "other"),
                              {"slice": "other", "budget_usd": 0.0, "spent_usd": 0.0, "left_usd": 0.0, "workstreams": []})
        s["spent_usd"] += ln.cost_usd
        s["left_usd"] -= ln.cost_usd
        s["workstreams"] += [ln.workstream] if ln.workstream not in s["workstreams"] else []
    console.print(table([{**s, "workstreams": ", ".join(s["workstreams"])} for s in slices.values()], "budget slices"))
    color = BAD if r.spent_usd >= r.stop_usd else GOOD
    console.print(f"spent [bold {color}]USD {r.spent_usd:.4f}[/] of {r.total_usd:.2f}, remaining USD {r.remaining_usd:.4f}, "
                  f"non-demo calls stop at USD {r.stop_usd:.2f}")


@app.command("funnel")
def funnel_cmd(run_id: Optional[str] = typer.Argument(None, help="Run id. Without it: list the runs.")) -> None:
    """Funnel stage counts, the rule at each stage, and the LLM cost at each stage."""
    from backcast import funnel
    if run_id is None:
        console.print(table([{"run_id": r.run_id, "kind": r.kind, "created_at": f"{r.created_at:%Y-%m-%d %H:%M}", "stages": len(r.stages)}
                             for r in funnel.runs()], "funnel runs"))
        return
    r = funnel.get(run_id)
    if r is None:
        console.print(f"[{BAD}]No funnel run {run_id}.[/]")
        raise typer.Exit(1)
    console.print(table([s.model_dump() for s in r.stages], f"funnel {r.run_id} ({r.kind}, {r.created_at:%Y-%m-%d})"))
    usd = lambda v: "n/a" if v is None else f"USD {v:.4f}"  # noqa: E731
    console.print(f"cost per signal: {usd(r.cost_per_signal_usd)}, cost per hit: {usd(r.cost_per_hit_usd)}")


if __name__ == "__main__":
    app()
