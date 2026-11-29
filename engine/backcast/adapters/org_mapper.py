"""OrgMapper (spec 7.12, K21, K22, K23): who to contact at a buyer and unit.

Roles first, then public names from papers, grants and minutes, each with its source URL. A person is a contact
only when their affiliation is the buyer: the paper's OpenAlex institution (data/papers/snippets.jsonl) or the
grant's consortium organisation (research.fi) must be the buyer by OpenAlex id, business id or name.
It never reads the contact fields of procurement notices: the dataset terms forbid outreach use of them.
Viran can replace PublicSourceOrgMapper with its own organization mapper of decision makers.
"""
from __future__ import annotations

import glob
import json
from functools import lru_cache
from typing import Protocol, runtime_checkable

from rapidfuzz import fuzz

from backcast.config import path
from backcast.db.store import connect as _connect
from backcast.linker.buyers import normalize_name, normalize_reg
from backcast.models import Contact

ROLES = {  # product class group -> the roles that own the purchase
    "lab": ["Head of the research group or lab that uses the instrument",
            "Manager of the core facility or research infrastructure"],
    "medical": ["Head of the clinical department that uses the device", "Medical physicist or biomedical engineer"],
    "furniture": ["Laboratory or facility manager of the new space", "Project manager of the construction project"],
}
GROUP = {"lab_furniture": "furniture", "lab_bench": "furniture", "fume_hood": "furniture", "glove_box": "furniture",
         "imaging_mri": "medical", "imaging_ct": "medical", "imaging_xray": "medical", "ultrasound": "medical",
         "patient_monitor": "medical", "surgical_robot": "medical", "radiotherapy": "medical",
         "endoscopy": "medical", "operating_table": "medical", "hospital_beds": "medical"}


@lru_cache(maxsize=1)
def _con():
    return _connect()  # one DuckDB connection per process, connect() builds every view


@runtime_checkable
class OrgMapper(Protocol):
    def contacts(self, buyer_id: str | None, org_unit: str | None, product_class: str,
                 chain: list[dict]) -> list[Contact]: ...


Person = tuple[str, str, frozenset[str], str]  # name, role, affiliation keys, affiliation name


def _keys(ids=(), regs=(), names=()) -> frozenset[str]:
    """Comparable affiliation keys: OpenAlex ids, business ids (digits) and normalized names."""
    return frozenset([f"oa:{i}" for i in ids if i] + [f"reg:{r}" for r in map(normalize_reg, regs) if r]
                     + [f"name:{n}" for n in map(normalize_name, names) if n])


@lru_cache(maxsize=1)
def _buyer_keys() -> dict[str, frozenset[str]]:
    """buyer_id -> affiliation keys from table buyers and the OpenAlex match in data/papers/institutions.json."""
    out = {bid: _keys(regs=[bid.split("-", 1)[-1], *(regs or [])], names=[name, *(variants or [])])
           for bid, name, variants, regs in _con().execute(
               "SELECT buyer_id, name, name_variants, reg_ids FROM buyers").fetchall()}
    f = path("data") / "papers" / "institutions.json"
    for b in json.loads(f.read_text()) if f.exists() else []:
        out[b["buyer_id"]] = out.get(b["buyer_id"], frozenset()) | _keys([b.get("openalex_id")],
                                                                         names=[b.get("openalex_name")])
    return out


@lru_cache(maxsize=1)
def _paper_authors() -> dict[str, list[tuple[str, frozenset[str], str]]]:
    """OpenAlex work id -> [(author, affiliation keys, affiliation names)] from data/papers/snippets.jsonl."""
    out: dict[str, list[tuple[str, frozenset[str], str]]] = {}
    f = path("data") / "papers" / "snippets.jsonl"
    for line in f.open() if f.exists() else []:
        w = json.loads(line)
        out[w["id"]] = [(a["name"], _keys([i for i, _ in a["institutions"]], names=[n for _, n in a["institutions"]]),
                         ", ".join(n for _, n in a["institutions"][:2])) for a in w["authors"]]
    return out


@lru_cache(maxsize=1)
def _research_fi_people() -> dict[str, list[Person]]:
    """project_id -> [(name, role, affiliation keys, organisation)] from the cached research.fi pages."""
    out: dict[str, list[Person]] = {}
    for f in glob.glob((path("raw") / "research_fi" / "*.json").as_posix()):
        for h in json.load(open(f)).get("hits", {}).get("hits", []):
            for p in h["_source"].get("fundingGroupPerson") or []:
                name = f"{p.get('fundingGroupPersonFirstNames') or ''} {p.get('fundingGroupPersonLastName') or ''}"
                org = [p.get(f"consortiumOrganizationName{x}") for x in ("En", "Fi", "Sv")]
                if name.strip():
                    out.setdefault(str(p.get("projectId") or h["_source"]["projectId"]), []).append(
                        (name.strip(), p.get("roleInFundingGroup") or "funded person",
                         _keys(regs=[p.get("consortiumOrganizationBusinessId")], names=org),
                         next((o for o in org if o), "")))
    return out


def _author(work_id: str | None, name: str) -> tuple[frozenset[str], str]:
    """Affiliation of a named person in the paper's author list (fuzzy name match), else nothing."""
    for author, keys, orgs in _paper_authors().get(work_id or "", []):
        if fuzz.token_set_ratio(normalize_name(author), normalize_name(name)) >= 90:
            return keys, orgs
    return frozenset(), ""


def _names(sig: dict, buyer: frozenset[str] = frozenset()) -> list[Contact]:
    """Named people of one signal whose affiliation is the buyer (keys from _buyer_keys). Minutes give a body."""
    d = json.loads(sig.get("details_json") or "{}")
    url = sig["url"]
    if sig["source"] == "openalex":
        found = [("Lab head named in the paper", d.get("lab_head"))]
        found += [("Corresponding author", n) for n in d.get("corresponding_authors") or []]
        found += [("Last author", d.get("last_author"))]
        out = []
        for r, n in found:
            keys, orgs = _author(d.get("openalex_id"), n) if n and n != "None" else (frozenset(), "")
            if keys & buyer:
                out.append(Contact(role=f"{r} ({orgs})", name=n, source_url=url, source_kind="paper"))
        return out
    if sig["source"] == "research_fi":
        people = _research_fi_people().get(str(d.get("project_id")), [])
        return [Contact(role=f"Grant {role} ({org})", name=n, source_url=url, source_kind="grant")
                for n, role, keys, org in dict.fromkeys(people) if keys & buyer]
    if sig["source"] == "minutes" and d.get("body"):
        return [Contact(role=f"Decision body: {d['body']}", source_url=d.get("meeting_url") or url,
                        source_kind="minutes")]
    return []


class PublicSourceOrgMapper:
    """Minimal version: roles by product class, names from the chain, then paper authors at the same buyer and class."""

    def contacts(self, buyer_id: str | None, org_unit: str | None, product_class: str,
                 chain: list[dict]) -> list[Contact]:
        unit = f" ({org_unit})" if org_unit else ""
        out = [Contact(role=r + unit) for r in ROLES[GROUP.get(product_class, "lab")]]
        out.append(Contact(role="Procurement unit of the buyer (role only, no names from notices)"))
        buyer = _buyer_keys().get(buyer_id or "", frozenset())
        names = [c for s in chain for c in _names(s, buyer)]
        if buyer_id and len(names) < 4:
            rel = _con().execute(
                "SELECT source, url, details_json FROM signals WHERE source = 'openalex' AND buyer_id = ? "
                "AND list_contains(product_classes, ?) ORDER BY public_date DESC LIMIT 6", [buyer_id, product_class])
            names += [c for row in rel.fetchall()
                      for c in _names(dict(source=row[0], url=row[1], details_json=row[2]), buyer)]
        seen, uniq = set(), []
        for c in names:
            if c.name not in seen:
                seen.add(c.name)
                uniq.append(c)
        return out + uniq[:6]
