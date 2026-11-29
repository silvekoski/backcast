"""English quote_en for every non-English signal whose quote_en is a copy of the quote (hard constraint 7).

Cheap tier, 20 quotes per call, structured output. Translations are kept in data/cache/translate_quotes.json
(key: sha1 of the quote), so a producer that rewrites its part can run this again at no cost.
Rewrites the signals parts in place: same rows and signal_ids, only quote_en and details.needs_translation change.

Run: uv run python -m backcast.extract.translate --dry-run
     uv run python -m backcast.extract.translate [--max-usd 1.0] [--retry-copies]
"""
from __future__ import annotations

import hashlib
import json
import sys

import duckdb
from pydantic import BaseModel

from backcast.config import path
from backcast.db.store import table_path, write_table
from backcast.llm.client import complete_many, estimate_usd, load_prompt, render, spent_usd
from backcast.models import Signal

BATCH = 20
STORE = path("data") / "cache" / "translate_quotes.json"


class Item(BaseModel):
    id: int
    en: str


class Batch(BaseModel):
    items: list[Item]


def _key(quote: str) -> str:
    return hashlib.sha1(quote.encode()).hexdigest()


def needs(language: str, quote: str, quote_en: str | None) -> bool:
    return language != "en" and bool(quote) and (not quote_en or quote_en == quote)


def parts() -> list[str]:
    return sorted(p.stem for p in (path("tables") / "signals").glob("*.parquet") if not p.stem.startswith("_"))


def load(part: str) -> list[dict]:
    rel = duckdb.connect().execute(f"SELECT * FROM read_parquet('{table_path('signals', part)}')")
    cols = [c[0] for c in rel.description]
    return [dict(zip(cols, r)) for r in rel.fetchall()]


def todo(store: dict, retry_copies: bool = False) -> list[str]:
    """Unique quotes that need a translation and are not in the store, in a stable order.
    retry_copies: also quotes whose stored translation is the quote itself (the model copied a mixed text)."""
    qs = {r["quote"] for p in parts() for r in load(p) if needs(r["language"], r["quote"], r["quote_en"])}
    return sorted(q for q in qs if _key(q) not in store or (retry_copies and store[_key(q)] == q))


def jobs(quotes: list[str], size: int = BATCH) -> list[dict]:
    tmpl, version = load_prompt("translate_batch.v2")
    out = []
    for i in range(0, len(quotes), size):
        chunk = quotes[i:i + size]
        texts = "\n\n".join(f"[{j + 1}]\n{q}" for j, q in enumerate(chunk))
        # Greek and Cyrillic take about one token per character
        out.append(dict(tier="cheap", prompt=render(tmpl, texts=texts), prompt_version=version, workstream="translate",
                        step="quote_en", schema=Batch, max_tokens=min(16000, 500 + len(texts))))
    return out


def translate(quotes: list[str], store: dict, size: int = BATCH) -> int:
    """Calls the LLM for the quotes and adds the results to the store. Returns the number translated.
    A provider content filter can cut a whole batch, so the quotes of a failed batch are tried one by one."""
    n = 0
    for k, res in enumerate(complete_many(jobs(quotes, size))):
        chunk = quotes[k * size:(k + 1) * size]
        for it in (res.items if res else []):
            if 1 <= it.id <= len(chunk) and it.en.strip():
                store[_key(chunk[it.id - 1])] = it.en.strip()
                n += 1
    STORE.parent.mkdir(parents=True, exist_ok=True)
    STORE.write_text(json.dumps(store, ensure_ascii=False))
    left = [q for q in quotes if _key(q) not in store]
    return n + (translate(left, store, 1) if left and size > 1 else 0)


def apply(store: dict) -> dict:
    """Writes the stored translations into every part that changes. Drops details.needs_translation where the
    quote_en is now English, or was never a copy."""
    report = {}
    for part in parts():
        rows, changed, left = load(part), 0, 0
        for r in rows:
            d = json.loads(r["details_json"] or "{}")
            if needs(r["language"], r["quote"], r["quote_en"]):
                en = store.get(_key(r["quote"]))
                if en is None:
                    left += 1
                    continue
                r["quote_en"] = en
                changed += 1
            if "needs_translation" in d:
                d.pop("needs_translation")
                r["details_json"] = json.dumps(d, ensure_ascii=False)
                changed += 1
        if changed:
            report[part] = {"rows": write_table("signals", [Signal.model_validate(r) for r in rows], part=part),
                            "still_untranslated": left}
    return report


def main(argv: list[str]) -> None:
    if "-h" in argv or "--help" in argv:  # never start the paid step when someone only asks for help
        print(__doc__)
        return
    store = json.loads(STORE.read_text()) if STORE.exists() else {}
    retry = "--retry-copies" in argv
    quotes = todo(store, retry)
    js = jobs(quotes, 1 if retry else BATCH)
    est = sum(estimate_usd("cheap", len(j["prompt"]), j["max_tokens"] // 2) for j in js)  # output about half the cap
    max_usd = float(argv[argv.index("--max-usd") + 1]) if "--max-usd" in argv else 1.0
    print(f"quotes to translate: {len(quotes)} in {len(js)} calls, estimate USD {est:.3f} (limit {max_usd})")
    if "--dry-run" in argv:
        return
    if est > max_usd:
        sys.exit("Estimate is over the limit. Nothing was sent.")
    before = spent_usd()
    if quotes:
        print("translated:", translate(quotes, store, 1 if retry else BATCH))
    print("spent USD", round(spent_usd() - before, 4))
    print(json.dumps(apply(store), indent=1))


if __name__ == "__main__":
    main(sys.argv[1:])
