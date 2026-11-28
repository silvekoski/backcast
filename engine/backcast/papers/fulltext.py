"""Read only the methods and acknowledgment sections of an open access paper.

Order: PMC JATS XML from NCBI efetch (open access subset, clean sections), then the best_oa_location PDF
when its license is a Creative Commons or public domain license. Nothing else is read.
"""
from __future__ import annotations

import re

import pymupdf
from lxml import etree

from backcast.connectors.http import fetch

OPEN_LICENSES = ("cc", "public-domain")
METHODS_TITLE = re.compile(r"method|material|experimental|procedure", re.I)
ACK_TITLE = re.compile(r"acknowledg|funding", re.I)


BLOCKS = ("title", "p", "label", "caption", "list-item", "td", "th", "funding-statement")


def _text(el) -> str:
    """Element text. jats_sections() puts a line break after each block element first."""
    t = re.sub(r"[ \t\r\f\v]+", " ", "".join(el.itertext(tag=etree.Element)))
    return re.sub(r"\s*\n\s*", "\n", t).strip()


def jats_sections(xml: bytes) -> dict:
    """{methods, ack, award_ids} from Europe PMC full text XML."""
    root = etree.fromstring(xml, parser=etree.XMLParser(recover=True, huge_tree=True, remove_comments=True))
    for b in root.iter(*BLOCKS):  # titles and paragraphs must not run together
        b.tail = "\n" + (b.tail or "")
    methods = []
    for sec in root.iter("sec"):
        title = sec.findtext("title") or ""
        if "method" in (sec.get("sec-type") or "") or METHODS_TITLE.search(title):
            # top-level match only: a nested section is already inside its parent text
            if not any(a.tag == "sec" and a in methods for a in sec.iterancestors()):
                methods.append(sec)
    ack = [_text(a) for a in root.iter("ack")]
    ack += [_text(s) for s in root.iter("sec") if ACK_TITLE.search(s.findtext("title") or "")]
    ack += [_text(f) for f in root.iter("funding-statement")]
    awards = sorted({_text(a) for a in root.iter("award-id") if _text(a)})
    return {"methods": "\n".join(_text(s) for s in methods), "ack": "\n".join(dict.fromkeys(ack)),
            "award_ids": awards}


_HEAD = r"^\s*(?:\d{1,2}(?:\.\d)?\.?\s*|[IVX]{1,4}\.\s*)?"
PDF_METHODS = re.compile(_HEAD + r"(materials?\s+and\s+methods|methods(\s+and\s+materials)?|experimental"
                         r"(\s+section|\s+procedures?)?|methodology|online methods|star\s?\+?\s?methods)\s*$", re.I | re.M)
PDF_METHODS_END = re.compile(_HEAD + r"(results(\s+and\s+discussion)?|discussion|conclusions?|references|"
                             r"acknowledge?ments?|data availability)\s*$", re.I | re.M)
PDF_ACK = re.compile(_HEAD + r"(acknowledge?ments?|funding)\s*$", re.I | re.M)
PDF_ACK_END = re.compile(_HEAD + r"(references|bibliography|author contributions?|conflicts? of interest|"
                         r"competing interests?|declarations?|data availability|ethics)\b.*$", re.I | re.M)


def pdf_sections(pdf: bytes, max_pages: int = 80) -> dict:
    """{methods, ack, award_ids} from a PDF, cut at section headings. Empty strings when no heading is found."""
    try:
        doc = pymupdf.open(stream=pdf, filetype="pdf")
    except Exception:
        return {"methods": "", "ack": "", "award_ids": []}
    text = "\n".join(p.get_text() for p in list(doc)[:max_pages])
    out = {"methods": "", "ack": "", "award_ids": []}
    m = PDF_METHODS.search(text)
    if m:
        end = PDF_METHODS_END.search(text, m.end())
        out["methods"] = text[m.end(): end.start() if end else m.end() + 40000]
    a = PDF_ACK.search(text)
    if a:
        end = PDF_ACK_END.search(text, a.end())
        out["ack"] = text[a.end(): end.start() if end else a.end() + 3000]
    out["methods"] = re.sub(r"-\n(?=[a-z])", "", out["methods"])  # join words split at line ends
    out = {k: re.sub(r"\s+", " ", v).strip() if isinstance(v, str) else v for k, v in out.items()}
    return out


EFETCH = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"


def pmc_id(work: dict) -> str | None:
    """Numeric PMC id of an OpenAlex work, or None."""
    p = (work.get("ids") or {}).get("pmcid")
    return p.rstrip("/").rsplit("/", 1)[-1].replace("PMC", "") if p else None


def pmc_batch(ids: list[str]) -> dict[str, bytes]:
    """JATS XML for up to 20 PMC ids in one NCBI efetch call. Only the open access subset has a body."""
    raw = fetch("ncbi_pmc", EFETCH, params={"db": "pmc", "id": ",".join(ids)}, suffix=".xml", timeout=120)
    out: dict[str, bytes] = {}
    if not raw:
        return out
    root = etree.fromstring(raw, parser=etree.XMLParser(recover=True, huge_tree=True))
    for art in root.iter("article"):
        pid = art.findtext(".//article-id[@pub-id-type='pmcid']") or art.findtext(".//article-id[@pub-id-type='pmc']")
        if pid:
            out[pid.replace("PMC", "")] = etree.tostring(art)
    return out


def sections(work: dict, jats: bytes | None = None) -> dict:
    """Methods and acknowledgment text of a work. {methods, ack, award_ids, url, origin}.
    `jats` is the PMC XML of the work when the caller fetched it in a batch (pmc_batch)."""
    if jats:
        s = jats_sections(jats)
        if s["methods"] or s["ack"]:
            return {**s, "url": f"https://pmc.ncbi.nlm.nih.gov/articles/PMC{pmc_id(work)}/", "origin": "pmc"}
    loc = work.get("best_oa_location") or {}
    lic = (loc.get("license") or "").lower()
    if loc.get("pdf_url") and lic.startswith(OPEN_LICENSES):
        pdf = fetch("oa_pdf", loc["pdf_url"], suffix=".pdf", timeout=30)
        if pdf and pdf[:4] == b"%PDF":
            s = pdf_sections(pdf)
            if s["methods"] or s["ack"]:
                return {**s, "url": loc["pdf_url"], "origin": "oa_pdf"}
    return {"methods": "", "ack": "", "award_ids": [], "url": None, "origin": None}
