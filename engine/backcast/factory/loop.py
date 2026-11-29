"""Playbook factory loop (spec 7.4): mine, propose, compile, backtest, gate, write, retire. No person approves.

- Mine: only chains whose tender was published before backtest.train_end, so test tenders never shape a playbook.
  Chains are grouped by signal family, source, kind, buyer type, CPV prefix and lead window, at four levels of
  detail. A group with chains from 3 or more buyers is a candidate pattern.
- Propose: the strong tier writes a YAML and a note per pattern (origin mined), and new angles (origin proposed).
  Each proposal round sees the TRAIN numbers of earlier proposals, never test numbers.
- Compile: runtime.compile_playbook. A failed compile gets one repair call with the errors, then it is rejected.
- Backtest on train, then on test and both folds. Gate with config.yaml as it is. Pass: live. Fail: candidate.
  A live playbook that fails twice in a row is retired.
- A live playbook is never edited in place: a changed rule set is written as `<id>-v<N>` with version N.

Run: uv run python -m backcast.factory.loop [--dry-run] [--angles N] [--rounds N]
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import date, datetime

import yaml
from pydantic import BaseModel

from backcast.backtest import harness as H
from backcast.backtest import metrics as M
from backcast.backtest.report import dump_playbook
from backcast.config import ROOT, config, path
from backcast.db.store import connect, write_table
from backcast.factory import runtime as R
from backcast.models import FunnelRun, FunnelStage, Playbook

PROMPT = "factory_propose.v1"
WS = "factory"
BUCKETS = ((0, 180, "0-180"), (180, 365, "180-365"), (365, 730, "365-730"), (730, 100000, "730+"))


class Proposal(BaseModel):
    yaml: str
    note_md: str


class ProposalSet(BaseModel):
    playbooks: list[Proposal]


# --------------------------------------------------------------------------- mine

def _bucket(days: int) -> str:
    return next(lbl for lo, hi, lbl in BUCKETS if lo <= days < hi)


def mine(train_only: bool = True, min_buyers: int | None = None) -> tuple[list[dict], dict]:
    """Candidate patterns from accepted chain links. Returns (patterns, counts)."""
    con = connect()
    min_buyers = min_buyers or config()["gate"]["min_buyers"]
    train_end = date.fromisoformat(str(config()["backtest"]["train_end"]))
    chains = H._rows(con, "SELECT * FROM chains")
    sig = {s["signal_id"]: s for s in H._rows(con, "SELECT signal_id, family, source, kind, url, title, quote, "
                                                     "public_date FROM signals")}
    btype = dict(con.execute("SELECT buyer_id, buyer_type FROM buyers").fetchall())
    used = [c for c in chains if not train_only or c["tender_published"] < train_end]
    counts = {"chains": len(chains), "chains_used": len(used), "links": 0}
    rows = []
    for c in used:
        for ln in json.loads(c["links_json"] or "[]"):
            s = sig.get(ln.get("signal_id"))
            if not ln.get("accepted") or not s:
                continue
            counts["links"] += 1
            cpv = (c["cpv_codes"] or [""])[0]
            rows.append(dict(chain=c, link=ln, sig=s, family=s["family"], source=s["source"], kind=s["kind"],
                             buyer_type=btype.get(c["buyer_id"], "other"), cpv3=cpv[:3], cpv2=cpv[:2],
                             bucket=_bucket(int(ln["lead_days"]))))
    levels = [("family", "source", "kind", "buyer_type", "cpv3", "bucket"), ("family", "kind", "buyer_type", "cpv2"),
              ("family", "kind", "cpv2"), ("family", "kind")]
    out, seen = [], set()
    for lvl, keys in enumerate(levels):
        groups = defaultdict(list)
        for r in rows:
            groups[tuple(r[k] for k in keys)].append(r)
        for key, rs in sorted(groups.items(), key=lambda x: -len({r["chain"]["buyer_id"] for r in x[1]})):
            buyers = {r["chain"]["buyer_id"] or r["chain"]["buyer_name"] for r in rs}
            ids = frozenset(r["chain"]["chain_id"] for r in rs)
            if len(buyers) < min_buyers or ids in seen:
                continue
            seen.add(ids)
            leads = sorted(int(r["link"]["lead_days"]) for r in rs)
            ex = sorted(rs, key=lambda r: -r["link"]["score"])[:2]
            out.append({"level": lvl, "key": dict(zip(keys, key)), "n_chains": len(ids), "n_buyers": len(buyers),
                        "lead_days": {"min": leads[0], "median": leads[len(leads) // 2], "max": leads[-1]},
                        "examples": [{"chain_id": r["chain"]["chain_id"], "tender": r["chain"]["tender_ref"],
                                      "tender_title": r["chain"]["tender_title"],
                                      "tender_published": str(r["chain"]["tender_published"]),
                                      "signal_url": r["sig"]["url"], "signal_title": r["sig"]["title"],
                                      "signal_date": str(r["sig"]["public_date"]), "lead_days": r["link"]["lead_days"],
                                      "quote": (r["link"].get("quote") or "")[:300]} for r in ex]})
    counts["patterns"] = len(out)
    return out, counts


# --------------------------------------------------------------------------- propose

def catalog_text(con=None) -> str:
    con = con or connect()
    lines = []
    for fam, src, kind, n, nb, d0, d1, keys, title, exp in con.execute("""
        SELECT family, list(DISTINCT source ORDER BY source)::VARCHAR, kind, count(*), count(buyer_id),
               min(public_date), max(public_date),
               list_sort(list_distinct(flatten(list(json_keys(details_json::JSON))))),
               any_value(title), any_value(expected_purchase)
        FROM signals GROUP BY family, kind ORDER BY family, kind""").fetchall():
        lines.append(f"- family {fam}, kind {kind}: {n:,} signals ({nb:,} with a buyer), {d0} to {d1}. "
                     f"Sources: {src}. Details keys: {', '.join(keys or [])}. Example title: {str(title)[:120]!r}. "
                     f"Example expected_purchase: {str(exp)[:100]!r}.")
    return "\n".join(lines)


def existing_text(train_numbers: dict | None = None) -> str:
    out = []
    for f in R.playbook_files(("live", "candidate", "retired")):
        pb = R.load(f)
        t = (train_numbers or {}).get(pb.id) or pb.backtest.train.model_dump()
        out.append(f"- {pb.id} ({pb.origin}, {pb.status}): {pb.name}. Trigger {pb.trigger.family} "
                   f"kinds {pb.trigger.kinds or 'all'}. Train: hits {t.get('hits')}, false alarms "
                   f"{t.get('false_alarms')}, pending {t.get('pending')}, precision {t.get('precision')}, "
                   f"median lead {t.get('median_lead_days')} days.")
    return "\n".join(out) or "none yet"


def _prompt(task: str, pattern: str, train_numbers: dict | None = None) -> tuple[str, str]:
    from backcast.llm.client import load_prompt, render
    from backcast.prefilter.filters import LISTS
    template, version = load_prompt(PROMPT)
    g = config()["gate"]
    schema = json.dumps(json.loads((ROOT / "docs" / "playbook.schema.json").read_text()), separators=(",", ":"))
    return render(template, task=task, playbook_spec=(ROOT / "docs" / "PLAYBOOK_SPEC.md").read_text(), schema=schema,
                  keyword_lists=", ".join(LISTS), min_hits=g["min_hits"], min_buyers=g["min_buyers"],
                  min_precision=g["min_precision"], min_lead=g["min_median_lead_days"], catalog=catalog_text(),
                  existing=existing_text(train_numbers), pattern=pattern), version


def jobs_for(patterns: list[dict], n_patterns: int, n_angles: int, train_numbers: dict | None = None) -> list[dict]:
    jobs = []
    for p in patterns[:n_patterns]:
        txt = "# Mined pattern (train chains)\n\n```json\n" + json.dumps(p, indent=1, default=str) + "\n```"
        prompt, ver = _prompt("Write ONE playbook (origin: mined) that generalizes this mined pattern to every "
                              "buyer and country where it applies. Use the example chains in the note.", txt,
                              train_numbers)
        jobs.append(dict(origin="mined", pattern=p, job=dict(tier="strong", prompt=prompt, prompt_version=ver,
                         workstream=WS, step="propose_mined", schema=ProposalSet, max_tokens=4000)))
    if n_angles:
        prompt, ver = _prompt(
            f"Propose {n_angles} NEW angles (origin: proposed) that no existing playbook covers yet. Each must name "
            "sources and kinds that exist in the catalog. Prefer angles that predict a concrete product at a known "
            "buyer 6 to 24 months ahead. Learn from the train numbers of the existing playbooks: keep what works, "
            "fix what gives false alarms, and do not repeat a failed angle.", "", train_numbers)
        jobs.append(dict(origin="proposed", pattern=None, job=dict(tier="strong", prompt=prompt, prompt_version=ver,
                         workstream=WS, step="propose_angles", schema=ProposalSet, max_tokens=12000)))
    return jobs


def estimate(jobs: list[dict]) -> float:
    from backcast.llm.client import estimate_usd
    return round(sum(estimate_usd("strong", len(j["job"]["prompt"]), j["job"]["max_tokens"] // 2) for j in jobs), 4)


def _repair(text: str, errors: list[str], cat) -> tuple[dict | None, list[str]]:
    from backcast.llm.client import complete
    prompt, ver = _prompt("Fix this playbook so that it compiles. Keep its idea. Return it as the only item.\n\n"
                          "Errors:\n" + "\n".join(f"- {e}" for e in errors) + "\n\nPlaybook:\n```yaml\n" + text +
                          "\n```", "")
    out = complete(tier="strong", prompt=prompt, prompt_version=ver, workstream=WS, step="repair",
                   schema=ProposalSet, max_tokens=4000)
    if not out or not out.playbooks:
        return None, errors + ["repair call failed"]
    return _parse(out.playbooks[0].yaml, cat)


def _parse(text: str, cat) -> tuple[dict | None, list[str]]:
    try:
        raw = yaml.safe_load(text.strip().removeprefix("```yaml").removesuffix("```"))
    except yaml.YAMLError as e:
        return None, [f"yaml: {e}"]
    if not isinstance(raw, dict):
        return None, ["yaml is not a mapping"]
    raw = R.normalize(raw)
    raw.update(status="candidate", backtest={}, suppliers_served=[])
    return raw, R.compile_playbook(raw, cat)


def angle_errors(raw: dict, cat) -> list[str]:
    """A proposed angle must name a source and a kind that exist together in the signals table (spec 7.4)."""
    t = raw.get("trigger") or {}
    fam, srcs, kinds = t.get("family"), t.get("sources") or [], t.get("kinds") or []
    if not srcs or not kinds:
        return ["a proposed angle must name trigger.sources and trigger.kinds"]
    bad = [k for k in kinds if not any((fam, s, k) in cat.triples for s in srcs)]
    return [f"kinds {bad} have no {fam} signals from sources {srcs}"] if bad else []


# --------------------------------------------------------------------------- write, gate, retire

def _rules(pb: Playbook, raw: dict | None) -> str:
    d = json.loads(pb.model_dump_json(exclude={"status", "backtest", "suppliers_served", "retired_reason",
                                               "version", "id"}))
    d["anchor"] = R.anchor_path(raw)
    return json.dumps(d, sort_keys=True)


def place(pb: Playbook, raw: dict | None) -> Playbook:
    """Give a new proposal a free id. A rule change to a live playbook becomes `<id>-v<N>` (never edited in place)."""
    existing = {}
    for f in R.playbook_files(("live", "candidate", "retired")):
        x = R.load(f)
        existing[x.id] = (x, R.load_raw(f))
    if pb.id not in existing:
        return pb
    old, old_raw = existing[pb.id]
    if _rules(old, old_raw) == _rules(pb, raw):
        return old
    base = pb.id.split("-v")[0] if pb.id.rsplit("-v", 1)[-1].isdigit() else pb.id
    v = max([old.version] + [x.version for i, (x, _) in existing.items() if i.startswith(base)]) + 1
    return pb.model_copy(update={"id": f"{base}-v{v}", "version": v})


def write(pb: Playbook, raw: dict | None, note: str | None = None) -> None:
    """Write the YAML (and note) into playbooks/<status>/ and remove copies in other status folders."""
    for s in ("live", "candidate", "retired"):
        if s != pb.status:
            for ext in (".yaml", ".md"):
                (path("playbooks") / s / f"{pb.id}{ext}").unlink(missing_ok=True)
    dump_playbook(pb, raw, path("playbooks") / pb.status / f"{pb.id}.yaml")
    if note is not None:
        (path("playbooks") / pb.status / f"{pb.id}.md").write_text(note.strip() + "\n")


def apply_gate(pb: Playbook, ev: dict, run_id: str, suppliers: list[str]) -> Playbook:
    """Store the numbers and move the playbook: pass -> live. Live and fails twice in a row -> retired."""
    b = pb.backtest
    b.run_id = run_id
    b.train, b.test = M.period_stats(ev["results"]["train"]), M.period_stats(ev["results"]["test"])
    b.fold2_test = M.period_stats(ev["results"]["fold2"])
    b.gate, b.gate_passed = ev["gate"], ev["gate_passed"]
    pb.suppliers_served = suppliers
    if ev["gate_passed"]:
        b.consecutive_fails = 0
        pb.status = "live"
    else:
        b.consecutive_fails += 1
        if pb.status == "live" and b.consecutive_fails >= config()["gate"]["retire_after_fails"]:
            pb.status = "retired"
            pb.retired_reason = (f"failed the gate {b.consecutive_fails} runs in a row (last run {run_id}): " +
                                 ", ".join(c.name for c in ev["gate"] if not c.passed))
    return pb


def _suppliers(preds: list[dict]) -> list[str]:
    from backcast.backtest.report import _supplier_of
    return sorted(k for k, v in _supplier_of([p for p in preds if p["outcome"] == "hit"]).items() if v)


def _move(pb_old_status: str, pb: Playbook, raw: dict | None) -> None:
    src = path("playbooks") / pb_old_status / f"{pb.id}.md"
    note = src.read_text() if src.exists() else None
    write(pb, raw, note)


# --------------------------------------------------------------------------- run

def factory_run(dry_run: bool = False, n_patterns: int = 6, n_angles: int = 6, rounds: int = 2,
                train_only: bool = True, ted_limit: int = 0, report: bool = True) -> dict:
    run_id = "fac-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    cat = R.catalog()
    patterns, counts = mine(train_only)
    out = {"run_id": run_id, **counts, "proposals": 0, "compiled": 0, "duplicates": 0, "rejected": [], "new": [],
           "rounds": rounds}
    if dry_run:
        jobs = jobs_for(patterns, n_patterns, n_angles)
        out.update(jobs=len(jobs) * rounds if n_angles else len(jobs),
                   estimate_usd=round(estimate(jobs) * (rounds if n_angles else 1), 4),
                   existing=len(R.playbook_files(("live", "candidate"))))
        return out
    from backcast.llm.client import complete_many
    d = H.data()
    P = H.periods()
    train_numbers: dict[str, dict] = {}
    new: list[tuple[Playbook, dict, str]] = []
    for rnd in range(rounds):
        jobs = jobs_for(patterns if rnd == 0 else [], n_patterns, n_angles, train_numbers)
        if not jobs:
            break
        results = complete_many([j["job"] for j in jobs])
        for j, res in zip(jobs, results):
            for item in (res.playbooks if res else []):
                out["proposals"] += 1
                raw, errs = _parse(item.yaml, cat)
                if raw is not None and j["origin"] == "proposed":
                    errs += angle_errors(raw, cat)
                if errs and raw is not None:
                    raw, errs = _repair(item.yaml, errs, cat)
                    if raw is not None and j["origin"] == "proposed":
                        errs += angle_errors(raw, cat)
                if errs or raw is None:
                    out["rejected"].append({"origin": j["origin"], "errors": errs[:5], "yaml": item.yaml[:400]})
                    continue
                raw["origin"] = j["origin"]
                pb = place(Playbook.model_validate(raw), raw)
                if pb.status != "candidate" or pb.backtest.run_id or any(x.id == pb.id for x, _, _ in new):
                    out["duplicates"] += 1  # same rules as a stored playbook, or a duplicate id in this run
                    continue
                raw["id"], raw["version"] = pb.id, pb.version
                out["compiled"] += 1
                ev = H.evaluate(pb, raw, run_id, d, folds=("train",))
                train_numbers[pb.id] = ev["results"]["train"].model_dump()
                new.append((pb, raw, item.note_md))
    # test period and gate for every playbook: new ones, existing candidates and live ones
    out["gate"] = {}
    todo = [(pb, raw, note, None) for pb, raw, note in new]
    for f in R.playbook_files(("live", "candidate")):
        todo.append((R.load(f), R.load_raw(f), None, f.parent.name))
    for pb, raw, note, old_status in todo:
        ev = H.evaluate(pb, raw, run_id, d, ted_limit=ted_limit if pb.origin != "human" else 0)
        pb = apply_gate(pb, ev, run_id, _suppliers(ev["preds"]["test"]))
        out["gate"][pb.id] = {"origin": pb.origin, "status": pb.status, "passed": ev["gate_passed"],
                              "failed": [c.name for c in ev["gate"] if not c.passed],
                              "test": ev["results"]["test"].model_dump(include={"hits", "false_alarms", "pending",
                                                                                 "precision", "median_lead_days",
                                                                                 "buyers"}),
                              "lift": ev.get("lift")}
        if old_status is None:
            write(pb, raw, note)
            out["new"].append(pb.id)
        else:
            _move(old_status, pb, raw)
    _funnel(run_id, out)
    if report:
        from backcast.backtest.report import backtest_run, write_report
        write_report(backtest_run(ted_limit=ted_limit, statuses=("live", "candidate", "retired"),
                                  refresh_yaml=False))
    out["spend_usd"] = M.ledger()["factory_usd"]
    (ROOT / "data" / "backtest").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "backtest" / f"{run_id}.json").write_text(json.dumps(out, indent=1, default=str))
    return out


def _funnel(run_id: str, out: dict) -> None:
    g, new = out.get("gate", {}), out.get("new", [])
    stages = [FunnelStage(stage="chains read", count=out["chains"], rule="table chains (detective)"),
              FunnelStage(stage="chains of train tenders", count=out["chains_used"],
                          rule="tender published before backtest.train_end"),
              FunnelStage(stage="candidate patterns", count=out["patterns"], rule="chains from 3 or more buyers"),
              FunnelStage(stage="proposals", count=out["proposals"], rule="strong tier, prompt " + PROMPT,
                          llm_cost_usd=M.ledger()["factory_usd"]),
              FunnelStage(stage="compiled", count=out["compiled"], rule="runtime.compile_playbook, one repair"),
              # this run's compiled playbooks only, so no stage is larger than the one before it (all stored
              # playbooks are gated too, but they would make the funnel grow from run to run)
              FunnelStage(stage="gated", count=sum(p in g for p in new),
                          rule="this run's compiled playbooks through the config.yaml gate on the test period"),
              FunnelStage(stage="live", count=sum(g[p]["status"] == "live" for p in new if p in g),
                          rule=f"new playbooks that passed all gate checks. Stored playbooks gated again: "
                               f"{len(set(g) - set(new))}, retired: {sum(v['status'] == 'retired' for v in g.values())}"
                               " (live and failed twice in a row)")]
    write_table("funnel_runs", [FunnelRun(run_id=run_id, created_at=datetime.now(), kind="factory",
                                          stages_json=json.dumps([s.model_dump() for s in stages]))], part="factory")


if __name__ == "__main__":
    a = sys.argv
    kw = dict(dry_run="--dry-run" in a)
    for flag, key in (("--angles", "n_angles"), ("--patterns", "n_patterns"), ("--rounds", "rounds"),
                      ("--ted-limit", "ted_limit")):
        if flag in a:
            kw[key] = int(a[a.index(flag) + 1])
    print(json.dumps(factory_run(**kw), indent=1, default=str))
