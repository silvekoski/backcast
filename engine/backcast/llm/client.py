"""The only OpenRouter client in Backcast.

- Steps name a tier (cheap, strong, vision). config.yaml maps tiers to models.
- Every call is cached in SQLite by hash(model, prompt version, input).
- Every call writes a ledger row with the cost that OpenRouter reports.
- Non-demo calls stop when total spend reaches budget.stop_usd.
- Structured output: pass a pydantic model. The reply is validated, retried once, then None.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel, ValidationError

from backcast.config import ROOT, config, env
from backcast.db.store import ops

T = TypeVar("T", bound=BaseModel)
_lock = threading.Lock()
_prices: dict[str, tuple[float, float]] = {}


class BudgetExceeded(RuntimeError):
    pass


def model_for(tier: str) -> str:
    return config()["llm"]["tiers"][tier]


def load_prompt(name: str) -> tuple[str, str]:
    """prompts/<name>.md. Returns (text, version). The version is the file stem, e.g. extract_instrument.v2."""
    p = ROOT / "prompts" / (name if name.endswith(".md") else f"{name}.md")
    return p.read_text(), p.stem


def render(template: str, **vars: Any) -> str:
    return re.sub(r"\{\{\s*(\w+)\s*\}\}", lambda mt: str(vars.get(mt.group(1), "")), template)


def spent_usd(include_demo: bool = True) -> float:
    q = "SELECT COALESCE(SUM(cost_usd),0) FROM budget_ledger" + ("" if include_demo else " WHERE demo=0")
    return float(ops().execute(q).fetchone()[0])


def prices() -> dict[str, tuple[float, float]]:
    """USD per token (input, output) for every OpenRouter model. Cached per process."""
    if not _prices:
        data = httpx.get(f"{config()['llm']['base_url']}/models", timeout=30).json()["data"]
        for mdl in data:
            p = mdl.get("pricing", {})
            _prices[mdl["id"]] = (float(p.get("prompt") or 0), float(p.get("completion") or 0))
    return _prices


def estimate_usd(tier: str, input_chars: int, max_out_tokens: int = 500) -> float:
    pin, pout = prices()[model_for(tier)]
    return input_chars / 3.5 * pin + max_out_tokens * pout


def _key(model: str, version: str, payload: Any) -> str:
    return hashlib.sha256(json.dumps([model, version, payload], sort_keys=True, default=str).encode()).hexdigest()


def _strict(schema: dict) -> dict:
    """OpenRouter/Anthropic strict JSON schema: inline refs are fine, forbid extras."""
    if isinstance(schema, dict):
        if schema.get("type") == "object":
            schema.setdefault("additionalProperties", False)
        for v in schema.values():
            _strict(v)
    elif isinstance(schema, list):
        for v in schema:
            _strict(v)
    return schema


def complete(
    *,
    tier: str,
    prompt: str,
    prompt_version: str,
    workstream: str,
    step: str,
    schema: type[T] | None = None,
    system: str | None = None,
    images: list[Path] | None = None,
    max_tokens: int = 1500,
    demo: bool = False,
    extra: dict | None = None,
) -> T | str | None:
    """One LLM call with cache, budget check and ledger. Returns a model instance, text, or None on failure."""
    model = model_for(tier)
    img_hashes = [hashlib.sha256(Path(i).read_bytes()).hexdigest() for i in images or []]
    key = _key(model, prompt_version, [system, prompt, img_hashes, schema.__name__ if schema else None])
    db = ops()
    row = db.execute("SELECT response FROM llm_cache WHERE key=?", (key,)).fetchone()
    if row:
        db.execute(
            "INSERT INTO budget_ledger (ts, workstream, step, model, tokens_in, tokens_out, cost_usd, cached, demo)"
            " VALUES (?,?,?,?,0,0,0,1,?)",
            (datetime.now().isoformat(timespec="seconds"), workstream, step, model, int(demo)),
        )
        return _parse(row[0], schema)

    with _lock:
        stop = config()["budget"]["total_usd"] if demo else config()["budget"]["stop_usd"]
        if spent_usd() >= stop:
            raise BudgetExceeded(f"LLM spend reached USD {stop}. Non-demo calls are stopped.")

    content: Any = prompt
    if images:
        content = [{"type": "text", "text": prompt}] + [
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(Path(i).read_bytes()).decode()}}
            for i in images
        ]
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": content}]
    body: dict[str, Any] = {"model": model, "messages": messages, "max_tokens": max_tokens,
                            "temperature": 0, "usage": {"include": True}}
    if tier in ("cheap", "vision"):
        body["reasoning"] = {"enabled": False}  # extraction needs no reasoning tokens, this halves the cost
    body.update(extra or {})
    if schema:
        body["response_format"] = {"type": "json_schema", "json_schema": {
            "name": schema.__name__, "strict": True, "schema": _strict(schema.model_json_schema())}}

    text = None
    for attempt in range(2):  # one retry on a validation failure, never a loop
        resp = _post(body)
        usage = resp.get("usage", {})
        cost = usage.get("cost")
        if cost is None:
            pin, pout = prices().get(model, (0, 0))
            cost = usage.get("prompt_tokens", 0) * pin + usage.get("completion_tokens", 0) * pout
        db.execute(
            "INSERT INTO budget_ledger (ts, workstream, step, model, tokens_in, tokens_out, cost_usd, cached, demo)"
            " VALUES (?,?,?,?,?,?,?,0,?)",
            (datetime.now().isoformat(timespec="seconds"), workstream, step, model,
             usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0), float(cost), int(demo)),
        )
        text = resp["choices"][0]["message"].get("content") or ""
        if _parse(text, schema) is not None:
            db.execute("INSERT OR REPLACE INTO llm_cache VALUES (?,?,?,?,?)",
                       (key, model, prompt_version, text, datetime.now().isoformat(timespec="seconds")))
            return _parse(text, schema)
    return None


def _post(body: dict) -> dict:
    headers = {"Authorization": f"Bearer {env('OPENROUTER_API_KEY')}", "X-Title": "Backcast"}
    for attempt in range(4):  # network and rate-limit retries
        try:
            r = httpx.post(f"{config()['llm']['base_url']}/chat/completions", json=body, headers=headers,
                           timeout=config()["llm"]["timeout_s"])
            if r.status_code in (429, 500, 502, 503, 504):
                raise httpx.HTTPStatusError("retryable", request=r.request, response=r)
            r.raise_for_status()
            return r.json()
        except (httpx.HTTPError, json.JSONDecodeError):
            if attempt == 3:
                raise
            time.sleep(2 ** attempt * 2)
    raise RuntimeError("unreachable")


def _parse(text: str, schema: type[T] | None) -> T | str | None:
    if schema is None:
        return text
    t = text.strip()
    if t.startswith("```"):
        t = re.sub(r"^```(json)?|```$", "", t, flags=re.M).strip()
    try:
        return schema.model_validate_json(t)
    except ValidationError:
        return None


def complete_many(jobs: list[dict], max_workers: int | None = None) -> list[Any]:
    """Run complete(**job) for many jobs in threads. A failed job returns None."""
    def run(job: dict) -> Any:
        try:
            return complete(**job)
        except BudgetExceeded:
            raise
        except Exception:
            return None
    with ThreadPoolExecutor(max_workers or config()["llm"]["max_workers"]) as ex:
        return list(ex.map(run, jobs))


def budget_lines() -> list[dict]:
    rows = ops().execute(
        "SELECT workstream, step, model, COUNT(*), COALESCE(SUM(cost_usd),0) FROM budget_ledger"
        " GROUP BY 1,2,3 ORDER BY 5 DESC").fetchall()
    return [dict(workstream=a, step=b, model=c, calls=n, cost_usd=round(s, 6)) for a, b, c, n, s in rows]
