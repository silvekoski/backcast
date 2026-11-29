"""Backtest run and report (spec 7.5, 6.3).

`backtest_run()` runs every live and candidate playbook plus the B1 and B2 baselines through the harness, writes
the tables and data/backtest/last_run.json, and refreshes the backtest numbers in each playbook YAML.
`write_report()` writes docs/BACKTEST.md, ui/public/data/backtest.json and ui/public/data/playbooks.json.

Run: uv run python -m backcast.backtest.report [--ted-limit N]
"""
from __future__ import annotations

import json
import statistics
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

from backcast.backtest import harness as H
from backcast.backtest import metrics as M
from backcast.config import ROOT, config, path
from backcast.db.store import connect, write_table
from backcast.factory import runtime as R
from backcast.models import (BacktestReport, BacktestResult, BacktestRun, BaselineRow, FunnelRun, FunnelStage,
                             Playbook, PlaybookExport, PlaybookRow)

LAST_RUN = ROOT / "data" / "backtest" / "last_run.json"
FOLDS = {None: ("train", "test", "fold1", "fold2"), 0: ("train", "test"), 1: ("fold1",), 2: ("fold2",)}
PRED_KEYS = ("prediction_id", "playbook_id", "as_of", "signal_ids", "buyer_id", "buyer_name", "country",
             "expected_purchase", "cpv_prefixes", "window_start", "window_end", "outcome", "matched_notice_ref",
             "matched_tender", "lead_days", "lead_ok", "hit_buyer", "hit_country", "matched_url", "ted_ref",
             "ted_url", "local_ted_ref", "class_match", "hit_origin")


def _j(x):
    return x.isoformat() if isinstance(x, (date, datetime)) else str(x)


def dump_playbook(pb: Playbook, raw: dict | None, file: Path) -> None:
    """Write a playbook YAML. Keeps window.anchor_from from the raw YAML (not in the model yet).
    A live playbook file is never rewritten (spec 7.4): the old file moves to playbooks/history/<id>.v<N>.yaml and
    the new file gets version N+1. pb.version is updated too."""
    import yaml
    d = json.loads(pb.model_dump_json())
    anchor = ((raw or {}).get("window") or {}).get("anchor_from")
    if anchor:
        d["window"]["anchor_from"] = anchor
    if file.exists() and file.parent.name == "live":
        old = yaml.safe_load(file.read_text()) or {}
        if {**old, "version": d["version"]} != d:
            v = max(int(old.get("version") or 1), pb.version)
            hist = path("playbooks") / "history" / f"{file.stem}.v{v}.yaml"
            hist.parent.mkdir(parents=True, exist_ok=True)
            hist.write_text(file.read_text())
            pb.version = d["version"] = v + 1
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_suffix(".tmp")
    tmp.write_text(yaml.safe_dump(d, sort_keys=False, allow_unicode=True, width=110))
    tmp.replace(file)


def addressable_tenders(d: H.Data, p: H.Period) -> set[str]:
    """Tenders with a first call in the period whose CPV (3 digits) and text match a supplier product line."""
    from backcast.desk.profiles import load_profiles, score_line
    from backcast.linker.hit_matcher import product_classes
    lines = [ln for prof in load_profiles() for ln in prof.product_lines]
    out = set()
    for tid, m in d.tender_meta.items():
        if m["origin"] != "dataset" or not p.start <= m["first"] <= p.end or not m["title"]:
            continue
        cls = sorted(product_classes(m["title"]))
        for ln in lines:
            if not {c[:3] for c in ln.cpv_codes} & {c[:3] for c in m["cpv"] or [] if c}:
                continue
            _, why = score_line(ln, m["title"], [c for c in m["cpv"] or [] if c], cls, None)
            if any(w.startswith(("product class", "keyword")) for w in why):
                out.add(tid)
                break
    return out


def _supplier_of(preds: list[dict]) -> dict[str, list[dict]]:
    from backcast.desk.profiles import load_profiles, product_match
    from backcast.linker.hit_matcher import product_classes
    profs = load_profiles()
    out, cache = defaultdict(list), {}
    for p in preds:
        k = (p["expected_purchase"], tuple(p["cpv_prefixes"]))
        if k not in cache:
            cls = sorted(product_classes(p["expected_purchase"]))
            cache[k] = [pr.supplier_id for pr in profs
                        if product_match(pr, p["expected_purchase"], list(p["cpv_prefixes"]), cls)[1] >= 0.5]
        for sid in cache[k]:
            out[sid].append(p)
    return out


def _class_match(p: dict, d: H.Data) -> bool | None:
    """True when the hit tender shares a product class with the prediction (a strict hit)."""
    if p["outcome"] != "hit":
        return None
    from backcast.linker.hit_matcher import product_classes
    return bool(product_classes(p["expected_purchase"]) & product_classes(d.tender_meta[p["matched_tender"]]["title"]
                                                                          or ""))


def backtest_run(playbook: str | None = None, fold: int | None = None, ted_limit: int = 0,
                 statuses=("live", "candidate"), write: bool = True, refresh_yaml: bool = True) -> dict:
    d = H.data()
    folds = FOLDS[fold]
    run_id = "bt-" + datetime.now().strftime("%Y%m%d-%H%M%S")
    files = [R.find(playbook)] if playbook else R.playbook_files(statuses)
    P = H.periods()
    evals, pbs = {}, {}
    for f in files:
        raw, pb = R.load_raw(f), R.load(f)
        pbs[pb.id] = (pb, raw, f)
        evals[pb.id] = H.evaluate(pb, raw, run_id, d, folds, ted_limit=ted_limit)
    base = H.evaluate_baselines(run_id, d, folds) if playbook is None else {}
    for ev in list(evals.values()) + list(base.values()):
        for preds in ev["preds"].values():
            for p in preds:
                p["class_match"] = _class_match(p, d)
    # YAML first, so the summary and the playbooks table show the new version and numbers
    if refresh_yaml and {"train", "test", "fold1", "fold2"} <= set(folds):
        for pid, (pb, raw, f) in pbs.items():
            ev = evals[pid]
            pb.backtest.run_id = run_id
            pb.backtest.train = M.period_stats(ev["results"]["train"])
            pb.backtest.test = M.period_stats(ev["results"]["test"])
            pb.backtest.fold2_test = M.period_stats(ev["results"]["fold2"])
            pb.backtest.gate, pb.backtest.gate_passed = ev["gate"], ev["gate_passed"]
            dump_playbook(pb, raw, f)
    summary = summarize(run_id, folds, pbs, evals, base, d, P)
    if write:
        _write_tables(run_id, folds, pbs, evals, base, summary)
        LAST_RUN.parent.mkdir(parents=True, exist_ok=True)
        LAST_RUN.write_text(json.dumps(summary, default=_j, indent=1))
    return summary


def by_origin(preds: list[dict]) -> dict:
    """Hits and distinct hit tenders by origin of the matched tender (dataset or TED API)."""
    hits = [p for p in preds if p["outcome"] == "hit"]
    return {o: {"hits": sum(p.get("hit_origin") == o for p in hits),
                "distinct_tenders": len({p["matched_tender"] for p in hits if p.get("hit_origin") == o})}
            for o in ("dataset", "ted_api")}


def summarize(run_id, folds, pbs, evals, base, d, P) -> dict:
    """Everything the report needs, as plain JSON."""
    test = P["test"]
    status = {pid: pb.status for pid, (pb, _, _) in pbs.items()}
    live = [pid for pid, s in status.items() if s == "live"]
    overall_ids = live or list(pbs)
    out = {"run_id": run_id, "generated_at": datetime.now(), "folds": list(folds),
           "periods": {k: [v.start, v.end] for k, v in P.items()}, "config": {k: config()[k] for k in
           ("backtest", "gate")}, "overall_scope": "live" if live else "all evaluated playbooks",
           "playbooks": {}, "baselines": {}, "slices": {}}
    for pid, ev in evals.items():
        pb = pbs[pid][0]
        e = {"name": pb.name, "origin": pb.origin, "status": pb.status, "version": pb.version,
             "family": pb.trigger.family, "results": {f: r.model_dump() for f, r in ev["results"].items()},
             "stats": ev["stats"], "base_rate": ev.get("base_rate"), "lift": ev.get("lift"),
             "gate": [g.model_dump() for g in ev.get("gate", [])], "gate_passed": ev.get("gate_passed", False)}
        tp = ev["preds"].get("test", [])
        hits = [p for p in tp if p["outcome"] == "hit"]
        rt = ev["results"].get("test")
        e.update(distinct_tenders=M.distinct_hits(tp), class_match_hits=sum(bool(p["class_match"]) for p in hits),
                 hit_origin=by_origin(tp),
                 chance_p=M.chance_p(rt.hits, rt.false_alarms, ev.get("base_rate")) if rt else None,
                 ted_api_hits=sum(1 for p in tp if p.get("ted_url")), local_ted_history_hits=sum(
                     1 for p in tp if p.get("local_ted_ref") and p["outcome"] != "hit"),
                 borderline_only=sum(1 for p in tp if p["outcome"] != "hit" and p.get("borderline")),
                 examples=[{k: p.get(k) for k in PRED_KEYS} for p in sorted(hits, key=lambda x: -x["lead_days"])[:5]])
        out["playbooks"][pid] = e
    for bid, ev in base.items():
        out["baselines"][bid] = {"results": {f: r.model_dump() for f, r in ev["results"].items()},
                                 "base_rate": ev.get("base_rate"), "lift": ev.get("lift"),
                                 "distinct_tenders": M.distinct_hits(ev["preds"].get("test", [])),
                                 "hit_origin": by_origin(ev["preds"].get("test", []))}
    out["n_tested"] = len(evals)
    for e in out["playbooks"].values():  # Bonferroni: the chance that any of the n_tested passes by luck
        e["chance_p_adjusted"] = min(1.0, e["chance_p"] * len(evals)) if e.get("chance_p") is not None else None
    if "test" not in folds:
        return out
    # slices over the overall scope, test fold 0
    tp = [p for pid in overall_ids for p in evals[pid]["preds"]["test"]]
    for p in tp:
        p["_family"] = pbs[p["playbook_id"]][0].trigger.family
    cov = set(H.covered_tenders(test.start, test.end))
    addr = addressable_tenders(d, test)
    psc = M.per_signal_cost(d)
    led = M.ledger()
    cost_all = sum(M.playbook_cost(pbs[pid][0], d, test.end, psc, led) for pid in overall_ids)
    out["n_addressable"] = len(addr)
    out["slices"]["overall"] = M.result(tp, run_id, 0, "test", "overall", out["overall_scope"], cov, addr,
                                        cost_all).model_dump()
    allp = [p for ev in evals.values() for p in ev["preds"]["test"]]
    out["slices"]["overall_all"] = M.result(allp, run_id, 0, "test", "overall", "all evaluated playbooks", cov,
                                            addr).model_dump()
    out["overall_distinct_tenders"] = M.distinct_hits(tp)
    out["overall_origin"] = by_origin(tp)

    def group(key):
        g = defaultdict(list)
        for p in tp:
            g[key(p)].append(p)
        return g
    out["slices"]["field"] = [M.result(v, run_id, 0, "test", "field", M.FIELD_LABELS.get(k, f"CPV {k}"), cov,
                                       addr).model_dump() for k, v in sorted(group(
        lambda p: (p["cpv_prefixes"][0][:2] if p["cpv_prefixes"] else "none")).items())]
    out["slices"]["country"] = [M.result(v, run_id, 0, "test", "country", k or "unknown", cov, addr).model_dump()
                                for k, v in sorted(group(lambda p: p["country"]).items(), key=lambda x: str(x[0]))]
    out["slices"]["family"] = [M.result(v, run_id, 0, "test", "family", k, cov, addr).model_dump()
                               for k, v in sorted(group(lambda p: p["_family"]).items())]
    out["slices"]["supplier"] = [M.result(v, run_id, 0, "test", "supplier", k, cov, addr).model_dump()
                                 for k, v in sorted(_supplier_of(tp).items())]
    out["lead_days_hist"] = sorted(p["lead_days"] for p in tp if p["outcome"] == "hit" and p["lead_ok"])
    # pending: why
    pend = [p for p in allp if p["outcome"] == "pending"]
    out["pending"] = {"n": len(pend), "data_end": test.end,
                      "window_end_by_quarter": dict(sorted(Counter(
                          f"{p['window_end'].year}-Q{(p['window_end'].month - 1) // 3 + 1}" for p in pend).items())),
                      "window_not_open_yet": sum(1 for p in pend if p["window_start"] > test.end)}
    # baseline rows (tender coverage) plus Backcast
    from backcast.backtest.baselines import baseline_rows, compute
    rows = baseline_rows(H._baseline_leads(test.start, test.end))  # same tender universe as the hits
    out["n_tenders_test_dataset"] = baseline_rows(compute(test.start, test.end))[0].tenders_covered
    leads = defaultdict(list)
    for p in tp:
        if p["outcome"] == "hit" and p["lead_ok"]:
            leads[p["matched_tender"]].append(p["lead_days"])
    best = [max(v) for v in leads.values()]
    rows.append(BaselineRow(baseline="Backcast", name=f"Backcast playbooks ({out['overall_scope']})",
                            tenders_covered=len(best), median_lead_days=statistics.median(best) if best else None,
                            share_over_365=round(sum(x >= 365 for x in best) / len(best), 3) if best else None,
                            share_under_180=round(sum(x < 180 for x in best) / len(best), 3) if best else None))
    out["baseline_rows"] = [r.model_dump() for r in rows]
    out["n_tenders_test"] = rows[0].tenders_covered
    out["baseline_median_for_gate"] = H.baseline_median()
    # cost (spec 6.3)
    n_signals = len(d.signals)
    hits_n = out["slices"]["overall"]["hits"]
    n_factory_pbs = sum(1 for pid in pbs if pbs[pid][0].origin in ("mined", "proposed"))
    out["cost"] = {"ledger_total_usd": led["total_usd"], "producer_usd": led["producer_usd"],
                   "factory_usd": led["factory_usd"], "detective_usd": led["detective_usd"],
                   "per_signal_by_source": psc, "n_signals": n_signals,
                   "cost_per_signal_usd": round(led["producer_usd"] / n_signals, 6) if n_signals else None,
                   "cost_per_hit_usd": round((led["producer_usd"] + led["factory_usd"]) / hits_n, 6) if hits_n
                   else None,
                   "n_factory_playbooks": n_factory_pbs,
                   "cost_per_playbook_usd": round(led["factory_usd"] / n_factory_pbs, 6) if n_factory_pbs else None,
                   "lines": led["lines"]}
    return out


def _write_tables(run_id, folds, pbs, evals, base, summary) -> None:
    preds = []
    for pid, ev in list(evals.items()) + list(base.items()):
        for plist in ev["preds"].values():
            for p in plist:
                preds.append({**p, "run_id": run_id, "playbook_version": p.get("playbook_version", 1),
                              "outcome": p["outcome"]})
    write_table("predictions", preds, part="backtest")
    results = []
    for pid, ev in list(evals.items()) + list(base.items()):
        results += list(ev["results"].values())
    sl = summary["slices"]
    for k in ("overall", "overall_all"):
        if k in sl:
            results.append(BacktestResult(**sl[k]))
    for k in ("field", "country", "family", "supplier"):
        results += [BacktestResult(**r) for r in sl.get(k, [])]
    write_table("backtest_results", results, part="main")
    cfg = {k: summary[k] for k in ("config", "periods", "overall_scope") if k in summary}
    cfg["base_rate_lift"] = {pid: {"base_rate": e["base_rate"], "lift": e["lift"]} for pid, e in
                             summary["playbooks"].items()}
    cfg["base_rate_lift"].update({bid: {"base_rate": e["base_rate"], "lift": e["lift"]} for bid, e in
                                  summary["baselines"].items()})
    run = BacktestRun(run_id=run_id, created_at=datetime.now(), config_json=json.dumps(cfg, default=_j),
                      n_predictions=len(preds), n_tenders_test=summary.get("n_tenders_test", 0),
                      n_addressable=summary.get("n_addressable", 0),
                      notes=f"folds {','.join(folds)}; overall scope: {summary['overall_scope']}")
    write_table("backtest_runs", [run], mode="append", part="main")
    # the funnel has the scope of the headline (overall slice): live playbooks only, no candidates, no baselines
    scope = [ev for pid, ev in evals.items() if summary["overall_scope"] != "live" or pbs[pid][0].status == "live"]
    st = defaultdict(int)
    for ev in scope:
        for f, s in ev["stats"].items():
            if f == "test":
                for k, v in s.items():
                    st[k] += v
    tp = [p for ev in scope for p in ev["preds"].get("test", [])]
    oc = Counter(p["outcome"] for p in tp)
    stages = [FunnelStage(stage="signals scanned", count=st["scanned"], rule=f"{summary['overall_scope']} playbooks "
                          "only: signals of each playbook family, public on or before the last as-of date (summed "
                          "over playbooks)"),
              FunnelStage(stage="passed a trigger", count=st["triggered"], rule="trigger rules, zero LLM calls"),
              FunnelStage(stage="read by an LLM step", count=st["llm_items"], rule="playbook llm_steps only",
                          llm_cost_usd=sum(v for (ws, step), v in M.ledger()["by_step"].items()
                                           if ws == "factory" and step.startswith("llm_step:"))),
              FunnelStage(stage="predictions", count=len(tp), rule="one per signal set; window open at as-of"),
              FunnelStage(stage="hits", count=oc["hit"], rule="ws1 hit matcher, verdict hit, dataset or TED API tender"),
              FunnelStage(stage="false alarms", count=oc["false_alarm"], rule="window closed, no tender"),
              FunnelStage(stage="pending", count=oc["pending"], rule="window still open at the data end")]
    write_table("funnel_runs", [FunnelRun(run_id=run_id, created_at=datetime.now(), kind="backtest",
                                          stages_json=json.dumps([s.model_dump() for s in stages]))],
                part="backtest")
    rows = []
    for f in R.playbook_files(("live", "candidate", "retired")):
        pb = R.load(f)
        t = pb.backtest.test
        rows.append(PlaybookRow(playbook_id=pb.id, version=pb.version, status=pb.status, origin=pb.origin,
                                name=pb.name, family=pb.trigger.family, path=str(f.relative_to(ROOT)),
                                test_hits=t.hits, test_precision=t.precision,
                                test_median_lead_days=t.median_lead_days, gate_passed=pb.backtest.gate_passed))
    write_table("playbooks", rows, part="main")


# --------------------------------------------------------------------------- report files

def _p(x):
    return "n/a" if x is None else f"{x:.2g}"


def _fmt(x, pct=False):
    if x is None:
        return "n/a"
    if pct:
        return f"{x * 100:.0f}%"
    return f"{x:,.4f}".rstrip("0").rstrip(".") if isinstance(x, float) else f"{x:,}"


def write_report(summary: dict | None = None) -> dict:
    s = summary or json.loads(LAST_RUN.read_text())
    _write_json(s)
    md = render_md(s)
    (ROOT / "docs" / "BACKTEST.md").write_text(md)
    return s


def _status_counts() -> dict:
    c = Counter()
    proposed_live = 0
    for f in R.playbook_files(("live", "candidate", "retired")):
        pb = R.load(f)
        c[pb.status] += 1
        proposed_live += pb.status == "live" and pb.origin == "proposed"
    return {**c, "proposed_live": proposed_live}


def _write_json(s: dict) -> None:
    con = connect()
    n_tenders = con.execute("SELECT count(DISTINCT tender_id) FROM notices WHERE origin = 'dataset'").fetchone()[0]
    n_countries = con.execute("SELECT count(DISTINCT country) FROM notices WHERE origin = 'dataset'").fetchone()[0]
    sc = _status_counts()
    sl = s["slices"]
    by_pb = [BacktestResult(**e["results"]["test"]) for e in s["playbooks"].values() if "test" in e["results"]]
    c = s.get("cost", {})
    limits = known_limits(s)
    rep = BacktestReport(
        run_id=s["run_id"], generated_at=s["generated_at"], train_period=s["periods"]["train"],
        test_period=s["periods"]["test"], n_tenders=n_tenders, n_tenders_test=s.get("n_tenders_test", 0),
        n_countries=n_countries, n_addressable=s.get("n_addressable", 0), n_live=sc.get("live", 0),
        n_proposed_live=sc["proposed_live"], n_candidate=sc.get("candidate", 0), n_retired=sc.get("retired", 0),
        overall=BacktestResult(**sl["overall"]), baselines=[BaselineRow(**r) for r in s.get("baseline_rows", [])],
        by_playbook=by_pb, by_field=[BacktestResult(**r) for r in sl.get("field", [])],
        by_country=[BacktestResult(**r) for r in sl.get("country", [])],
        by_supplier=[BacktestResult(**r) for r in sl.get("supplier", [])],
        by_family=[BacktestResult(**r) for r in sl.get("family", [])],
        lead_days_hist=s.get("lead_days_hist", []), llm_cost_total_usd=c.get("ledger_total_usd", 0.0),
        cost_per_signal_usd=c.get("cost_per_signal_usd"), cost_per_hit_usd=c.get("cost_per_hit_usd"),
        cost_per_playbook_usd=c.get("cost_per_playbook_usd"), known_limits=limits)
    ui = path("ui_data")
    ui.mkdir(parents=True, exist_ok=True)
    (ui / "backtest.json").write_text(rep.model_dump_json(indent=1))
    exports = []
    files = R.playbook_files(("live", "candidate", "retired"))
    examples = example_chains(con, [R.load(f) for f in files], s["run_id"])
    for f in files:
        pb = R.load(f)
        note = f.with_suffix(".md")
        exports.append(PlaybookExport(playbook=pb, note_md=note.read_text() if note.exists() else "",
                                      yaml_text=f.read_text(), example_chain_ids=examples.get(pb.id, [])))
    (ui / "playbooks.json").write_text(json.dumps([e.model_dump(mode="json") for e in exports], indent=1))


def example_chains(con, pbs: list[Playbook], run_id: str, limit: int = 5) -> dict[str, list[str]]:
    """Detective chains (table chains) that show each playbook at work, newest tender first: chains to a tender that
    one of its hit predictions matched, then chains with an accepted signal that a hit used, then chains with an
    accepted signal that its trigger accepts. A playbook with none of these gets no example (no made-up chain)."""
    try:
        chains = con.execute("SELECT chain_id, tender_ref, tender_id, links_json FROM chains "
                             "ORDER BY tender_published DESC, chain_id").fetchall()
        hits = con.execute("SELECT p.playbook_id, p.signal_ids, p.matched_notice_ref, n.tender_id FROM predictions p "
                           "LEFT JOIN notices n ON n.notice_ref = p.matched_notice_ref "
                           "WHERE p.run_id = ? AND p.outcome = 'hit'", [run_id]).fetchall()
    except Exception:  # no chains or predictions table yet
        return {}
    acc = {c: {lk["signal_id"] for lk in json.loads(lj or "[]") if lk["accepted"]} for c, _, _, lj in chains}
    cols = [x[0] for x in con.execute("SELECT * FROM signals LIMIT 0").description]
    sigs = [dict(zip(cols, r)) for r in con.execute("SELECT * FROM signals WHERE signal_id IN (SELECT unnest(?))",
                                                    [sorted(set().union(*acc.values()))]).fetchall()]
    d = H.data() if sigs else None
    by_pb: dict[str, tuple[set, set]] = defaultdict(lambda: (set(), set()))
    for pid, sids, ref, tid in hits:
        by_pb[pid][0].update(sids or [])
        by_pb[pid][1].update(x for x in (ref, tid) if x)
    out = {}
    for pb in pbs:
        used, tenders = by_pb.get(pb.id, (set(), set()))
        fired = {s["signal_id"] for s in sigs if R.trigger_passes(pb, d.context(s))}
        ids = [c for c, ref, tid, _ in chains if ref in tenders or tid in tenders]
        ids += [c for c, *_ in chains if acc[c] & used] + [c for c, *_ in chains if acc[c] & fired]
        out[pb.id] = list(dict.fromkeys(ids))[:limit]
    return out


def known_limits(s: dict) -> list[str]:
    p = s.get("pending", {})
    out = [
        f"The dataset covers about one year. {p.get('n', 0):,} predictions are pending because their window is "
        f"still open on the last dataset date ({p.get('data_end')}). Pending predictions are not false alarms.",
        "Hits come from the dataset and from TED API notices of the same buyers (calls, and awards without a call). "
        "A false alarm can still be a real tender on a national portal that is neither in the dataset nor on TED.",
        "A national portal notice in the dataset can also be on TED under another number. These twins are not "
        "removed. Two predictions can then hit one tender under two tender ids, so distinct tender counts can be "
        "too high. This affects B1 and B2 the same way.",
        "The TED API universe covers only the buyers of the predictions and signals. The base rate uses the buyers "
        "of that universe that have at least one TED notice, so it is a high estimate and the lift a low one.",
        "A hit needs the ws1 hit matcher verdict 'hit'. Borderline matches are not hits and no LLM adjudicates them "
        "in this run.",
        "Lead time is counted from the earliest signal public date, not from the as-of date of the prediction.",
        "The base rate needs only a CPV match while a hit also needs a text match, so the lift is a low estimate.",
        "Cost per hit spreads the extraction cost of each signal source over every signal of that source.",
    ]
    if s.get("overall_scope") != "live":
        out.append("No playbook is live, so the overall numbers cover every evaluated playbook.")
    out.append(f"{s.get('n_tested', len(s.get('playbooks', {})))} playbooks were tested on the same test period "
               "(multiple testing). With many tries, one playbook can pass the gate by luck. The adjusted chance "
               "p-value and the fold check reduce this risk, but they do not remove it.")
    out.append("TED notices from before eForms (late 2023) have only a CPV label as title. Signals from them carry "
               "generic text, so matches based on that text are weak.")
    for pid, e in sorted(s.get("playbooks", {}).items()):
        r = e["results"].get("test", {})
        if e["status"] == "live":
            out.append(f"{pid} (live): {e['class_match_hits']} of {r.get('hits', 0)} test hits share a product class "
                       f"with the prediction. Its hits come from {r.get('buyers', 0)} buyers in "
                       f"{r.get('countries', 0)} {'country' if r.get('countries') == 1 else 'countries'}. {r.get('hits_missed_by_baselines', 0)} hit tenders were "
                       "missed by B1 and B2.")
            from backcast.linker.hit_matcher import product_classes
            ncls = max((len(product_classes(x["expected_purchase"] or "")) for x in e["examples"]), default=0)
            if ncls >= 4:
                out.append(f"{pid} (live): its expected purchase names {ncls} product classes, so a tender that "
                           "names any one of them is a text match. Its hits are easier to get than for a playbook "
                           "that names one class.")
    return out


def render_md(s: dict) -> str:
    P, g = s["periods"], s["config"]["gate"]
    L = ["# Backtest report", "",
         f"Run `{s['run_id']}`, generated {str(s['generated_at'])[:19]}. Every number below comes from this run. "
         "The same numbers are in `ui/public/data/backtest.json` and in the backtest block of each playbook YAML.", "",
         "## How the backtest works", "",
         f"- Train period: {P['train'][0]} to {P['train'][1]}. Test period: {P['test'][0]} to {P['test'][1]} "
         "(the last dataset date).",
         f"- Fold 1: {P['fold1'][0]} to {P['fold1'][1]}. Fold 2: {P['fold2'][0]} to {P['fold2'][1]}. "
         "The gate needs the playbook to work in both folds.",
         f"- As-of dates are weekly ({s['config']['backtest']['step_days']} days). On each date a playbook sees only "
         "signals with a public date on or before that date.",
         "- Each signal set fires once, on the first as-of date where it is visible. The window never starts before "
         "the as-of date.",
         "- A hit is a tender of the same buyer that the ws1 hit matcher scores as a hit inside the window. The "
         "tender can be in the dataset or be a TED API notice of the same buyer (a call, or an award without a call). "
         "The same rule applies to the playbooks and to B1 and B2. When both match, the dataset tender counts.",
         "- The first call of the tender must be inside the evaluated period, so train tenders never count in test "
         "numbers. A prediction cannot hit the tender that its own signal came from, or a TED copy of it (first call "
         "7 days or less from the own tender).",
         "- A false alarm is a closed window with no matching tender. A pending prediction has an open window. "
         "Pending is never a false alarm.",
         "- Lead time is the first call date of the tender minus the earliest signal public date. Signals with a "
         "low date confidence stay out of lead time numbers.", ""]
    if "overall" in s["slices"]:
        o = s["slices"]["overall"]
        live_txt = ", ".join(f"{pid} v{e['version']}, origin {e['origin']}" for pid, e in sorted(s["playbooks"].items())
                             if e["status"] == "live")
        L += ["## Headline", "",
              f"- Scope: {s['overall_scope']} ({live_txt or 'no live playbook'}). "
              f"Test tenders: {s.get('n_tenders_test', 0):,} (dataset {s.get('n_tenders_test_dataset', 0):,}, "
              f"the rest TED API notices of the same buyers). "
              f"Addressable dataset tenders (CPV and text match a supplier product line): {s.get('n_addressable', 0):,}.",
              f"- Hits: {o['hits']:,} predictions on {s.get('overall_distinct_tenders', 0):,} distinct tenders "
              f"(dataset {s['overall_origin']['dataset']['hits']} hits on "
              f"{s['overall_origin']['dataset']['distinct_tenders']} tenders, TED API "
              f"{s['overall_origin']['ted_api']['hits']} hits on {s['overall_origin']['ted_api']['distinct_tenders']} "
              f"tenders). False alarms: {o['false_alarms']:,}. Pending: {o['pending']:,}. "
              f"Precision: {_fmt(o['precision'])}.",
              f"- Median lead time: {_fmt(o['median_lead_days'])} days. Share of hits with 365 days or more: "
              f"{_fmt(o['share_over_365'], True)}. Share under 180 days: {_fmt(o['share_under_180'], True)}.",
              f"- Recall on the addressable set: {_fmt(o['recall_addressable'])}. Hits that B1 and B2 missed: "
              f"{o['hits_missed_by_baselines']:,}.", ""]
        L += ["## Backcast against the baselines (test tenders)", "",
              "| Baseline | Tenders covered | Median lead (days) | 365 days or more | Under 180 days |",
              "|---|---:|---:|---:|---:|"]
        for r in s.get("baseline_rows", []):
            L.append(f"| {r['baseline']}: {r['name']} | {r['tenders_covered']:,} | {_fmt(r['median_lead_days'])} | "
                     f"{_fmt(r['share_over_365'], True)} | {_fmt(r['share_under_180'], True)} |")
        L += ["", "The tender universe of this table is the dataset plus the TED API notices of the same buyers.", "",
              "B1 and B2 also run through the same harness and universe as the playbooks:", "",
              "| Baseline | Hits | Dataset hits | TED API hits | Distinct tenders | False alarms | Pending | Precision | "
              "Median lead | Base rate | Lift |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
        for bid, e in sorted(s["baselines"].items()):
            r = e["results"].get("test")
            if r:
                og = e.get("hit_origin") or {"dataset": {"hits": "n/a"}, "ted_api": {"hits": "n/a"}}
                L.append(f"| {bid} | {r['hits']:,} | {og['dataset']['hits']} | {og['ted_api']['hits']} | "
                         f"{e['distinct_tenders']:,} | {r['false_alarms']:,} | "
                         f"{r['pending']:,} | {_fmt(r['precision'])} | {_fmt(r['median_lead_days'])} | "
                         f"{_fmt(e['base_rate'])} | {_fmt(e['lift'])} |")
        L.append("")
    L += ["## Playbooks on the test period", "",
          "| Playbook | Origin | Status | Hits | Dataset / TED API hits | Distinct tenders | Strict hits | False alarms | "
          "Pending | Precision | Median lead | 365+ | <180 | Buyers | Countries | Missed by B1/B2 | Cost per hit (USD) | "
          "Base rate | Lift | Chance p | Gate |",
          "|---|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for pid, e in sorted(s["playbooks"].items(), key=lambda x: (-x[1]["gate_passed"], x[0])):
        r = e["results"].get("test")
        if not r:
            continue
        fails = [c["name"] for c in e["gate"] if not c["passed"]]
        og = e.get("hit_origin") or {}
        L.append(f"| {pid} v{e['version']} | {e['origin']} | {e['status']} | {r['hits']} | "
                 f"{og.get('dataset', {}).get('hits', 'n/a')} / {og.get('ted_api', {}).get('hits', 'n/a')} | "
                 f"{e['distinct_tenders']} | "
                 f"{e['class_match_hits']} | {r['false_alarms']} | {r['pending']} | {_fmt(r['precision'])} | "
                 f"{_fmt(r['median_lead_days'])} | {_fmt(r['share_over_365'], True)} | "
                 f"{_fmt(r['share_under_180'], True)} | {r['buyers']} | {r['countries']} | "
                 f"{r['hits_missed_by_baselines']} | {_fmt(r['cost_per_hit_usd'])} | {_fmt(e['base_rate'])} | "
                 f"{_fmt(e['lift'])} | {_p(e.get('chance_p'))} | "
                 f"{'pass' if e['gate_passed'] else 'fail: ' + ', '.join(fails)} |")
    L += ["", "A strict hit shares a product class with the prediction. The other hits match on buyer, CPV and words.",
          "Base rate: the share of buyers of the same type and country that tender the same CPV class in a window of "
          "the same length. Lift = precision / base rate. A lift near 1 means the playbook is no better than chance.",
          "Chance p: the probability of this many hits or more if each resolved prediction hit with the base rate "
          "(binomial tail). The base rate needs only a CPV match, so this p-value is cautious (too high).", ""]
    n = s.get("n_tested", len(s["playbooks"]))
    passed = [(pid, e) for pid, e in sorted(s["playbooks"].items()) if e["gate_passed"]]
    L += ["## Multiple testing", "",
          f"{n} playbooks were tested on the same test period ({P['test'][0]} to {P['test'][1]}). The gate is a filter "
          "over many tries. If each playbook had a small chance to pass by luck, the chance that at least one of "
          f"the {n} passes by luck is much larger. So a single pass is weaker evidence than it looks.",
          f"A Bonferroni check multiplies each chance p-value by {n}. A playbook with an adjusted p-value under 0.05 "
          "is unlikely to be a lucky pass, even after the many tries."]
    for pid, e in passed:
        L.append(f"- {pid} ({e['origin']}, {e['status']}): chance p {_p(e.get('chance_p'))}, adjusted "
                 f"{_p(e.get('chance_p_adjusted'))}.")
    if not passed:
        L.append("- No playbook passed the gate in this run.")
    L += ["- The fold check also helps: a lucky pass must repeat in both test folds. The test period is still one "
          "period of about six months, and all playbooks share it.", ""]
    L += ["## Train period and folds", "",
          "| Playbook | Train hits | Train false alarms | Train precision | Fold 1 hits | Fold 1 precision | "
          "Fold 2 hits | Fold 2 precision |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for pid, e in sorted(s["playbooks"].items()):
        rs = e["results"]
        if not {"train", "fold1", "fold2"} <= set(rs):
            continue
        L.append(f"| {pid} | {rs['train']['hits']} | {rs['train']['false_alarms']} | {_fmt(rs['train']['precision'])}"
                 f" | {rs['fold1']['hits']} | {_fmt(rs['fold1']['precision'])} | {rs['fold2']['hits']} | "
                 f"{_fmt(rs['fold2']['precision'])} |")
    L += ["", "## Gate checks (every number)", "",
          f"Gate from `config.yaml`: at least {g['min_hits']} distinct tenders hit, at least {g['min_buyers']} buyers, "
          f"precision at least {g['min_precision']}, median lead at least {g['min_median_lead_days']} days, at least "
          f"{g['min_beats_baseline_hits']} hits that B1 and B2 missed or a median lead "
          f"{g['or_median_lead_advantage_days']} days longer than the stronger baseline "
          f"({_fmt(s.get('baseline_median_for_gate'))} days), stable on both folds, and cost per hit at most USD "
          f"{g['max_cost_per_hit_usd']}. The thresholds were not changed for any playbook.", ""]
    for pid, e in sorted(s["playbooks"].items()):
        if not e["gate"]:
            continue
        L.append(f"- **{pid}**: " + "; ".join(
            f"{c['name']} {'ok' if c['passed'] else 'FAIL'} ({json.dumps(c['value'], default=str)} vs "
            f"{json.dumps(c['threshold'], default=str)})" for c in e["gate"]))
    L.append("")
    if s["slices"].get("field"):
        for key, title in (("field", "By field (CPV division of the prediction)"), ("family", "By signal family"),
                           ("supplier", "By supplier (prediction matches a product line)"), ("country", "By country")):
            L += [f"## {title}", "", "| Slice | Hits | False alarms | Pending | Precision | Median lead | Buyers |",
                  "|---|---:|---:|---:|---:|---:|---:|"]
            for r in s["slices"][key]:
                L.append(f"| {r['slice_value']} | {r['hits']} | {r['false_alarms']} | {r['pending']} | "
                         f"{_fmt(r['precision'])} | {_fmt(r['median_lead_days'])} | {r['buyers']} |")
            L.append("")
    if s.get("pending"):
        p = s["pending"]
        L += ["## Pending predictions", "",
              f"{p['n']:,} predictions (playbooks, test period) are pending. The dataset ends on {p['data_end']}, so "
              f"their window is still open. {p['window_not_open_yet']:,} of them have a window that opens after the "
              "data end. Window end by quarter: " + ", ".join(f"{k} {v:,}" for k, v in
                                                              p["window_end_by_quarter"].items()) + ".", ""]
    L += ["## Hits by origin (test period)", "",
          "Dataset: the tender is in the Hugging Face dataset. TED API: the tender is a TED notice of the same buyer that "
          "the dataset does not hold (connectors/ted_universe.py). Every TED API hit has a real notice URL.", "",
          "| Playbook | Dataset hits | Dataset tenders | TED API hits | TED API tenders |", "|---|---:|---:|---:|---:|"]
    for pid, e in sorted(list(s["playbooks"].items()) + list(s["baselines"].items())):
        og = e.get("hit_origin")
        if og and (og["dataset"]["hits"] or og["ted_api"]["hits"]):
            L.append(f"| {pid} | {og['dataset']['hits']} | {og['dataset']['distinct_tenders']} | "
                     f"{og['ted_api']['hits']} | {og['ted_api']['distinct_tenders']} |")
    L.append("")
    ex = [(pid, x) for pid, e in s["playbooks"].items() for x in e["examples"]]
    if ex:
        L += ["## Example hits", "", "| Playbook | Signal | Buyer | Expected purchase | Tender | Lead (days) |",
              "|---|---|---|---|---|---:|"]
        for pid, x in ex[:25]:
            url = x.get("matched_url") or ""
            tender = f"[{x['matched_notice_ref']}]({url})" if url else x["matched_notice_ref"]
            L.append(f"| {pid} | {x['signal_ids'][0]} | {x.get('buyer_name') or ''} | "
                     f"{(x['expected_purchase'] or '')[:70].replace('|', '/')} | {tender} | {x['lead_days']} |")
        L.append("")
    c = s.get("cost")
    if c:
        L += ["## LLM cost (spec 6.3)", "",
              f"- Ledger total: USD {c['ledger_total_usd']:.4f}. Signal producers (ws2, ws3, ws5): USD "
              f"{c['producer_usd']:.4f}. Factory: USD {c['factory_usd']:.4f}. Detective: USD {c['detective_usd']:.4f}.",
              f"- Cost per signal: USD {_fmt(c['cost_per_signal_usd'])} (producer spend / {c['n_signals']:,} signals).",
              f"- Cost per hit: USD {_fmt(c['cost_per_hit_usd'])} ((producer + factory spend) / overall hits).",
              f"- Cost per factory playbook: USD {_fmt(c['cost_per_playbook_usd'])} (factory spend / "
              f"{c['n_factory_playbooks']} mined or proposed playbooks).",
              "- Cost per signal by source: " + ", ".join(f"{k} USD {v:.5f}" for k, v in
                                                          sorted(c["per_signal_by_source"].items())) + ".", ""]
    L += ["## How to reproduce", "", "```",
          "uv run python -m backcast.backtest.report          # backtest every live and candidate playbook",
          "uv run python -m backcast.factory.loop --dry-run --patterns 0 --angles 6 --rounds 1   # cost estimate",
          "uv run python -m backcast.factory.loop --patterns 0 --angles 6 --rounds 1   # one round of new angles",
          "uv run pytest -q engine/tests/test_ws4_*.py", "```", "",
          "## Known limits", ""] + [f"- {x}" for x in known_limits(s)] + [""]
    return "\n".join(L)


if __name__ == "__main__":
    lim = int(sys.argv[sys.argv.index("--ted-limit") + 1]) if "--ted-limit" in sys.argv else 0
    summ = backtest_run(ted_limit=lim)
    write_report(summ)
    print(json.dumps(summ["slices"].get("overall"), default=_j, indent=1))
