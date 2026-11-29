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
scenes = open("src/scenes/all.tsx").read()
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
    "55 hits on 42 tenders": bt["overall"]["hits"] == 55 and base["Backcast"]["tenders_covered"] == 42 and "hits on 42 tenders" in scenes and "55 hits on 42 tenders" in spoken,
    "66 percent": round(bt["overall"]["precision"] * 100) == 66 and "66 percent" in spoken,
    "471 days": bt["overall"]["median_lead_days"] == 471 and '"471"' in scenes and "471 days" in scenes and "471 days" in spoken,
    "B1 152, B2 166": base["B1"]["median_lead_days"] == 152 and base["B2"]["median_lead_days"] == 166 and "152 days" in scenes and "166 days" in scenes
        and "notices give 152" in spoken and "clock gives 166" in spoken,
    # 471 is per hit (overall), 504.5 is per tender (baselines). The voice and the callout say 504.5, the UI table 505.
    "per hit 471, per tender 504.5": base["Backcast"]["median_lead_days"] == 504.5 and "median hit came 471 days" in spoken
        and "Per tender, the median lead time is 504.5 days" in spoken and '"504.5 days"' in scenes and "over 500" not in spoken
        and "median per hit" in scenes and scenes.count("median per tender") == 3,
    "$4.58 total": round(bt["llm_cost_total_usd"], 2) == 4.58 and "$4.58" in spoken,
    "4 cents per hit": round(bt["cost_per_hit_usd"], 3) == 0.041 and "4 cents" in scenes and "$0.041" in scenes and "4 cents" in spoken,
    "cap 20": cfg["desk"]["cap_per_supplier_week"] == 20 and "20 a week" in scenes and "at most 20 signals" in spoken,
    "test period": "Test period: 2026-06-01 to 2026-11-26" in report and "1 Jun 2026 to 26 Nov 2026" in scenes,
}
bad = [k for k, ok in checks.items() if not ok]
for k, ok in checks.items():
    print("ok  " if ok else "FAIL", k)
assert not bad, bad
print(f"{len(checks)} number checks pass")
