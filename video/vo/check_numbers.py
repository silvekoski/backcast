# Checks that every number written by hand on screen (src/scenes/all.tsx) and in the spoken script (script.json)
# matches its source file. Run from video/: uv run --project .. python vo/check_numbers.py
import datetime as dt, json, re, yaml

R = ".."
bt = json.load(open(f"{R}/ui/public/data/backtest.json"))
cases = json.load(open(f"{R}/ui/public/data/cases.json"))
chains = json.load(open(f"{R}/ui/public/data/chains.json"))
cfg = yaml.safe_load(open(f"{R}/config.yaml"))
pb = yaml.safe_load(open(f"{R}/playbooks/live/pb-aging-instrument-fleet-replacement.yaml"))
brief = open(f"{R}/docs/sources/viran-brief.md").read()
report = open(f"{R}/docs/BACKTEST.md").read()
noodi = yaml.safe_load(open(f"{R}/cases/noodi.yaml"))
turku = yaml.safe_load(open(f"{R}/cases/turku-microscope.yaml"))
mcp = open(f"{R}/engine/backcast/mcp_server.py").read()
scenes = open("src/scenes/all.tsx").read() + open("src/scenes/charts.tsx").read()  # charts.tsx reads its numbers from the data files
funnel = {r["kind"]: {x["stage"]: x for x in r["stages"]} for r in json.load(open(f"{R}/ui/public/data/funnel.json"))}
lead = {c["chain"]["chain_id"]: c["chain"]["earliest_lead_days"] for c in chains}
spoken = " ".join(r.get("text", "") for r in json.load(open("script.json")))

base = {b["baseline"]: b for b in bt["baselines"]}
chain = next(c["chain"] for c in chains if c["chain"]["chain_id"] == "chain:ted:FI:340043-2026")
press = min(e["date"] for e in noodi["events"] if e["kind"] == "press")
tender = min(e["date"] for e in noodi["events"] if e.get("notice_ref") == "ted:FI:340043-2026")
checks = {
    "77 days (brief)": "**77 days**" in brief and '"77"' in scenes and "77 days" in spoken,
    "1 in 4 (brief)": "**1 in 4**" in brief and '"1 in 4"' in scenes and "1 in 4" in spoken,
    "brief data note": "13,406 TED calls for tenders and 1.1M TED awards" in brief and "13,406 TED calls for tenders and 1.1M TED awards" in scenes,
    "742 days (chains.json)": chain["earliest_lead_days"] == 742 and "742 days earlier" in scenes and "742 days" in spoken,
    "742 = press to tender": (dt.date.fromisoformat(tender) - dt.date.fromisoformat(press)).days == 742,
    "7 May 2024 (noodi.yaml)": press == "2024-05-07" and "7 May 2024" in scenes and "public 2024-05-07" in scenes,
    "19 May 2026 (noodi.yaml)": tender == "2026-05-19" and "19 May 2026" in scenes,
    "16 cabinets (noodi.yaml)": any("16 Class II biosafety cabinets" in e["quote"] for e in noodi["events"]) and "16 biosafety" in spoken,
    "26 tested, 5 live": len(bt["by_playbook"]) == 26 and bt["n_live"] == 5 and "26 playbooks were tested" in report and "26 → 5 live" in scenes,
    "fleet >= 3, age >= 7": [(r["field"], r["value"]) for r in pb["trigger"]["rules"]["all"][:2]] == [("details.fleet_count", 3), ("details.age_at_signal_years", 7)]
        and '"3+ instruments"' in scenes and '"7+ years"' in scenes,
    "Turku VEAT (turku-microscope.yaml)": any(e["date"] == "2026-05-08" and e.get("notice_ref") == "ted:FI:318596-2026" and "EUR 218,026" in e["title"] for e in turku["events"])
        and any(e["date"].startswith("2016") and e["kind"] == "tender" for e in turku["events"]) and "BergmanLabora AB, EUR 218,026" in scenes
        and "8 May 2026" in scenes and "TED 318596-2026" in scenes and "2016 EU tender" in scenes,
    "4 MCP tools (mcp_server.py)": all(f"def {t}(" in mcp for t in ("list_playbooks", "explain_signal", "budget_status", "run_playbook")) and "4 MCP tools" in scenes,
    "window 180 to 720": (pb["window"]["min_days"], pb["window"]["max_days"]) == (180, 720) and "180 to 720 days" in scenes and "180 to 720 days" in spoken,
    "origin proposed, live": pb["origin"] == "proposed" and pb["status"] == "live",
    "55 hits on 42 tenders": bt["overall"]["hits"] == 55 and base["Backcast"]["tenders_covered"] == 42 and "hits on ${base.Backcast.tenders_covered} tenders" in scenes and "55 hits on 42 tenders" in spoken,
    "66 percent": round(bt["overall"]["precision"] * 100) == 66 and "66 percent" in spoken,
    "471 days": bt["overall"]["median_lead_days"] == 471 and "String(bt.overall.median_lead_days)" in scenes and "471 days" in spoken,
    "B1 152, B2 166": base["B1"]["median_lead_days"] == 152 and base["B2"]["median_lead_days"] == 166 and "base.B1.median_lead_days" in scenes
        and "base.B2.median_lead_days" in scenes and "notices give 152" in spoken and "clock gives 166" in spoken,
    # 471 is per hit (overall), 504.5 is per tender (baselines). The voice and the callout say 504.5, the UI table 505.
    "per hit 471, per tender 504.5": base["Backcast"]["median_lead_days"] == 504.5 and "median hit came 471 days" in spoken
        and "Per tender, the median lead time is 504.5 days" in spoken and "base.Backcast.median_lead_days" in scenes and "over 500" not in spoken
        and "median per hit" in scenes and "days per hit" in scenes and "Lead time, median per tender" in scenes,
    "$4.58 total": round(bt["llm_cost_total_usd"], 2) == 4.58 and "$4.58" in spoken,
    "4 cents per hit": round(bt["cost_per_hit_usd"], 3) == 0.041 and f'{bt["cost_per_hit_usd"]:.2f}' == "0.04" and "4 cents" in scenes and "bt.cost_per_hit_usd.toFixed" in scenes and "4 cents" in spoken,
    # Video v2: the charts (charts.tsx), the KPI tiles (s24) and the game take (R12-game, live site).
    "s13 histogram: 55 hits, median 471": len(bt["lead_days_hist"]) == bt["overall"]["hits"] == 55 and sorted(bt["lead_days_hist"])[27] == 471
        and "bt.lead_days_hist" in scenes and "vline(180" in scenes and "vline(365" in scenes,
    "s13 counters: 42 tenders, 66%, 28 false alarms": base["Backcast"]["tenders_covered"] == 42 and round(bt["overall"]["precision"] * 100) == 66 and bt["overall"]["false_alarms"] == 28,
    "s14 tenders covered 42, 1,572, 998": [base[k]["tenders_covered"] for k in ("Backcast", "B1", "B2")] == [42, 1572, 998],
    "s15 funnel stages and costs": [funnel["system"][k]["count"] for k in ("items fetched", "items read by an LLM", "signals extracted", "predictions", "hits")] == [189938, 3774, 11819, 239, 55]
        and f'{funnel["system"]["items read by an LLM"]["llm_cost_usd"]:.2f}' == "4.44" and funnel["system"]["hits"]["count"] == bt["overall"]["hits"]
        and all(funnel["system"][k]["llm_cost_usd"] == 0 for k in ("items fetched", "signals extracted", "predictions", "hits")),
    "s24 tiles: 5 live, 2 proposed, 66.3%, $0.04": bt["n_live"] == 5 and bt["n_proposed_live"] == 2 and f'{bt["overall"]["precision"] * 100:.1f}' == "66.3"
        and "proposed by the machine" in scenes,
    "game toasts and win card: 742, 784, 772 days": [lead[f"chain:ted:FI:{t}"] for t in ("340043-2026", "448371-2026", "420958-2026")] == [742, 784, 772],
    "s13 lead time counts from the first signal (BACKTEST.md)": "earliest signal public date" in open("../docs/BACKTEST.md").read() and "days from the first public signal to the tender" in scenes,
    "s09 bar: 742 from chains.json": "NOODI.earliest_lead_days" in scenes and "7 May 2024" in scenes and "19 May 2026" in scenes,
    "credit logos present": all(__import__("os").path.exists(f"public/logos/credits/{x}") for x in ("viran.svg", "prompthack.svg", "huggingface.svg")),
    "cap 20": cfg["desk"]["cap_per_supplier_week"] == 20 and "20 a week" in scenes and "at most 20 signals" in spoken,
    "test period": "Test period: 2026-06-01 to 2026-11-26" in report and "1 Jun 2026 to 26 Nov 2026" in scenes,
}
bad = [k for k, ok in checks.items() if not ok]
for k, ok in checks.items():
    print("ok  " if ok else "FAIL", k)
assert not bad, bad
print(f"{len(checks)} number checks pass")
