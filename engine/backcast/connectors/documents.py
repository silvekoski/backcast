"""Search the dataset document text in place (DuckDB over `hf_documents`). Nothing is copied."""
from __future__ import annotations

import re

from backcast.db.store import connect

SQL = """
WITH hits AS (
  SELECT tender_id::VARCHAR AS tender_id, notice_ref, document_id, filename, text,
         length(regexp_extract(text, '(?s)^(.*?)' || $pat, 1)) AS pos
  FROM hf_documents
  WHERE regexp_matches(text, $pat)
    AND ($tids IS NULL OR list_contains($tids, tender_id::VARCHAR))
    AND ($refs IS NULL OR list_contains($refs, notice_ref))
  ORDER BY document_id
  LIMIT $lim
)
SELECT tender_id, notice_ref, document_id, filename,
       substr(text, greatest(pos - $ctx, 0) + 1, 2 * $ctx) AS snippet,
       TRY_CAST(regexp_extract_all(substr(text, 1, pos), '--- page ([0-9]+) ---', 1)[-1] AS INTEGER) AS page
FROM hits
"""


def search(terms: str | list[str], tender_ids: list[str] | None = None, notice_refs: list[str] | None = None,
           limit: int = 50, context: int = 150) -> list[dict]:
    """Case-insensitive literal search. Returns dicts with tender_id, notice_ref, document_id, filename,
    snippet (text around the first match) and page (from the '--- page N ---' markers, None if absent)."""
    terms = [terms] if isinstance(terms, str) else list(terms)
    pat = "(?i)(" + "|".join(re.escape(t) for t in terms if t) + ")"
    rel = connect().execute(SQL, {"pat": pat, "tids": tender_ids, "refs": notice_refs, "lim": limit, "ctx": context})
    cols = [c[0] for c in rel.description]
    return [dict(zip(cols, r)) for r in rel.fetchall()]


def get_text(document_id: int) -> str | None:
    row = connect().execute("SELECT text FROM hf_documents WHERE document_id = ?", [document_id]).fetchone()
    return row[0] if row else None
