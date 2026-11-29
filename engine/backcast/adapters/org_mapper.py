"""OrgMapper (spec 7.12, K21, K22, K23): who to contact at a buyer and unit.

Roles first, then public names from papers, grants and minutes, each with its source URL.
It never reads the contact fields of procurement notices: the dataset terms forbid outreach use of them.
Viran can replace PublicSourceOrgMapper with its own organization mapper of decision makers.
"""
from __future__ import annotations

import glob
import json
from functools import lru_cache
from typing import Protocol, runtime_checkable

from backcast.config import path
from backcast.db.store import connect as _connect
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


@lru_cache(maxsize=1)
def _research_fi_people() -> dict[str, list[tuple[str, str]]]:
    """project_id -> [(name, role)] from the cached research.fi API pages (fundingGroupPerson)."""
    out: dict[str, list[tuple[str, str]]] = {}
    for f in glob.glob((path("raw") / "research_fi" / "*.json").as_posix()):
        for h in json.load(open(f)).get("hits", {}).get("hits", []):
            for p in h["_source"].get("fundingGroupPerson") or []:
                name = f"{p.get('fundingGroupPersonFirstNames') or ''} {p.get('fundingGroupPersonLastName') or ''}"
                if name.strip():
                    out.setdefault(str(p.get("projectId") or h["_source"]["projectId"]), []).append(
                        (name.strip(), p.get("roleInFundingGroup") or "funded person"))
    return out


def _names(sig: dict) -> list[Contact]:
    d = json.loads(sig.get("details_json") or "{}")
    url = sig["url"]
    if sig["source"] == "openalex":
        found = [("Lab head named in the paper", d.get("lab_head"))]
        found += [("Corresponding author", n) for n in d.get("corresponding_authors") or []]
        found += [("Last author", d.get("last_author"))]
        return [Contact(role=r, name=n, source_url=url, source_kind="paper") for r, n in found if n and n != "None"]
    if sig["source"] == "research_fi":
        people = _research_fi_people().get(str(d.get("project_id")), [])
        return [Contact(role=f"Grant {role}", name=n, source_url=url, source_kind="grant")
                for n, role in dict.fromkeys(people)]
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
        names = [c for s in chain for c in _names(s)]
        if buyer_id and len(names) < 4:
            rel = _con().execute(
                "SELECT source, url, details_json FROM signals WHERE source = 'openalex' AND buyer_id = ? "
                "AND list_contains(product_classes, ?) ORDER BY public_date DESC LIMIT 6", [buyer_id, product_class])
            names += [c for row in rel.fetchall() for c in _names(dict(source=row[0], url=row[1], details_json=row[2]))]
        seen, uniq = set(), []
        for c in names:
            if c.name not in seen:
                seen.add(c.name)
                uniq.append(c)
        return out + uniq[:6]
