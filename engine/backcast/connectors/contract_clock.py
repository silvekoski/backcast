"""Contract clock signals from notices. Deterministic, no LLM.

At most one signal per notice. ws1 part 2 calls `signals_from_notices` for TED API notices.
"""
from __future__ import annotations

import json
import re
from datetime import datetime

from backcast.models import Notice, Signal

EXTRACTOR = "contract_clock.v2"

# The dataset files VEAT and direct-award announcements under prior_info, but no open tender follows them.
DIRECT_PROCEDURES = {"direct_award", "neg-wo-call", "V", "T"}  # dataset, eForms and legacy TED codes
DIRECT_SUBTYPES = ("25", "26", "27", "28")  # eForms VEAT notice subtypes
_DIRECT_TEXT = re.compile("|".join([
    # "direct award" and "intention to award" alone also occur in real UK PINs ("Direct Award procurement routes")
    r"\bex[\s-]?ante\b", r"\bveat\b", r"negotiated procedure without",
    r"without (?:a )?prior (?:publication|call for competition)",
    r"suorahankin", r"avoimuutta koskeva ennakkoilmoitus",                       # fi
    r"direktupphandl", r"frivillig förhandsinsyn",                                     # sv
    r"direkte tildel", r"intensjonskunngj", r"kunngjøring av intensjon",       # da, no
    r"vergabe ohne", r"direktvergabe", r"verhandlungsverfahren ohne",               # de
    r"attribution sans", r"attribution directe", r"intention de conclure", r"procédure négociée sans",  # fr
    r"affidamento diretto", r"procedura negoziata senza",                         # it
    r"vrijwillige transparantie", r"voornemen tot gunning", r"onderhandelingsprocedure zonder",  # nl
    r"adjudicación directa", r"procedimiento negociado sin", r"transparencia previa",  # es
    r"ajuste direto", r"transparência prévia",                               # pt
    r"z wolnej ręki", r"zamiarze zawarcia umowy",                              # pl
    r"bez (?:předchozího )?uveřejnění", r"rokovacie konanie bez", r"hirdetmény nélküli",  # cs, sk, hu
    r"atribuire directă", r"neskelbiamų derybų", r"otsehange", r"pogajanji brez", r"postupak bez prethodne",  # ro, lt, et, sl, hr
    r"договаряне без", r"διαπραγμάτευση χωρίς",  # bg, el
]), re.I)


def is_direct_award(procedure_type: str | None, title: str | None, description: str | None) -> bool:
    """True for a VEAT or direct-award announcement, from the procedure type or a phrase in the text."""
    return procedure_type in DIRECT_PROCEDURES or bool(_DIRECT_TEXT.search(f"{title or ''}\n{description or ''}"))


def _kind(n: Notice, direct_refs: set[str] | frozenset = frozenset()) -> str | None:
    if n.notice_type == "prior_info":
        direct = n.notice_ref in direct_refs or is_direct_award(n.procedure_type, n.title, n.description)
        return "direct_award_notice" if direct else "prior_info_notice"
    if n.notice_type == "award" and n.contract_end:
        return "contract_end"
    if n.notice_type == "award" and n.bids_min == 1:
        return "single_bid_award"
    if n.notice_type == "cancellation":
        return "cancellation"
    return None


_HEADLINE = {
    "prior_info_notice": "Prior information notice",
    "direct_award_notice": "Direct award or VEAT notice",
    "contract_end": "Awarded contract ends",
    "single_bid_award": "Single-bid award",
    "cancellation": "Tender cancelled",
}


def signal_from_notice(n: Notice, retrieved_at: datetime, direct_refs: set[str] | frozenset = frozenset()) -> Signal | None:
    kind = _kind(n, direct_refs)
    if not kind or not n.url:
        return None
    quote = n.title + (f"\n{n.description[:300]}" if n.description else "")
    details = {"notice_ref": n.notice_ref, "tender_id": n.tender_id, "notice_type": n.notice_type,
               "needs_translation": n.language != "en"}
    if kind == "contract_end":
        details.update(contract_end=n.contract_end.isoformat(),
                       contract_start=n.contract_start.isoformat() if n.contract_start else None,
                       duration=n.contract_duration_days, award_company=n.award_companies, bids=n.bids_min,
                       single_bid=n.bids_min == 1)
    elif kind == "single_bid_award":
        details.update(award_company=n.award_companies, bids=n.bids_min, single_bid=True)
    head = _HEADLINE[kind] + (f" {n.contract_end.isoformat()}" if kind == "contract_end" else "")
    return Signal(
        signal_id=f"cc:{n.notice_ref}", family="contract_clock", source=n.source, url=n.url,
        public_date=n.published_at, date_confidence="high", retrieved_at=retrieved_at,
        language=n.language or "unknown", title=f"{head}: {n.title}"[:200], quote=quote,
        quote_en=quote,  # shortcut: no LLM translation here, needs_translation flags it for a later pass
        buyer_id=n.buyer_id, buyer_name=n.buyer_name, location=n.nuts_codes[0] if n.nuts_codes else None,
        country=n.country, kind=kind, cpv_guess=n.cpv_codes, value_tier=n.value_tier, extractor=EXTRACTOR,
        details_json=json.dumps(details, ensure_ascii=False),
    )


def signals_from_notices(notices: list[Notice], retrieved_at: datetime,
                         direct_refs: set[str] | frozenset = frozenset()) -> tuple[list[Signal], int]:
    """Returns (signals, count of eligible notices skipped because they have no url).
    direct_refs: notice_refs known as VEAT or direct award from fields outside Notice (eForms subtype, TED type)."""
    out, no_url = [], 0
    for n in notices:
        s = signal_from_notice(n, retrieved_at, direct_refs)
        if s:
            out.append(s)
        elif _kind(n) and not n.url:
            no_url += 1
    return out, no_url


def direct_award_refs() -> set[str]:
    """notice_refs of every prior_info notice (all notices tables) that is a VEAT or direct-award announcement."""
    from backcast.connectors.hf_dataset import subtype_direct_refs
    from backcast.connectors.ted_history import veat_refs
    from backcast.db.store import connect
    rows = connect().execute("SELECT notice_ref, procedure_type, title, description FROM notices "
                             "WHERE notice_type = 'prior_info'").fetchall()
    return subtype_direct_refs() | veat_refs() | {r[0] for r in rows if is_direct_award(r[1], r[2], r[3])}


def rewrite_signals() -> dict:
    """Re-derive signals/contract_clock and signals/contract_clock_ted from notices/main and notices/ted_api.
    The notices tables stay as they are. retrieved_at and an existing translation (same quote) are kept."""
    import duckdb

    from backcast.db.store import table_path, write_table
    direct = direct_award_refs()
    report = {"direct_award_refs": len(direct)}
    for part, notice_part in (("contract_clock", "main"), ("contract_clock_ted", "ted_api")):
        con = duckdb.connect()
        rel = con.execute(f"SELECT * FROM read_parquet('{table_path('notices', notice_part)}')")
        cols = [c[0] for c in rel.description]
        notices = [Notice.model_validate(dict(zip(cols, r))) for r in rel.fetchall()]
        rel = con.execute(f"SELECT signal_id, kind, retrieved_at, quote, quote_en, details_json "
                          f"FROM read_parquet('{table_path('signals', part)}')")
        old = {r[0]: r for r in rel.fetchall()}
        sigs, _ = signals_from_notices(notices, datetime.now().replace(microsecond=0), direct)
        moved = 0
        for s in sigs:
            o = old.get(s.signal_id)
            if not o:
                continue
            s.retrieved_at = o[2]
            moved += o[1] != s.kind
            if o[3] == s.quote and o[4] and o[4] != o[3]:
                s.quote_en = o[4]
                d = json.loads(s.details_json)
                d.pop("needs_translation", None)
                s.details_json = json.dumps(d, ensure_ascii=False)
        before = {}
        for o in old.values():
            before[o[1]] = before.get(o[1], 0) + 1
        after = {}
        for s in sigs:
            after[s.kind] = after.get(s.kind, 0) + 1
        report[part] = {"before": before, "after": after, "kind_changed": moved, "rows_before": len(old),
                        "rows_after": write_table("signals", sigs, part=part)}
    return report


if __name__ == "__main__":
    print(json.dumps(rewrite_signals(), indent=1))
