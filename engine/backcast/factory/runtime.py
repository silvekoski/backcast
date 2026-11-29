"""Playbook runtime (spec 7.4, docs/PLAYBOOK_SPEC.md): load, compile and fire playbooks.

- The trigger (family, kinds, sources, rules) makes zero LLM calls.
- `score.add[].when` is a tiny expression language. `ast` parses it and every node outside the whitelist is rejected.
- LLM steps run only for signals that passed the trigger. Calls are cached by the LLM client.
- `compile_playbook` rejects playbooks that cannot run deterministically.

Link fields (`buyer_from`, `unit_from`, `expected_purchase_from`) are expressions in the same language, so a
dotted path, a string literal or `details.a or signal.b` all work.

Window anchor: `window.anchor_from` (optional, raw YAML) names a date field, for example `details.contract_end`.
The default anchor is the signal public date. shortcut: the Playbook model has no anchor field yet, so the raw
YAML carries it (contract request filed); move it into models.Window when the lead adds it.
"""
from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import yaml

from backcast.config import ROOT, path
from backcast.models import Buyer, Condition, Playbook, RuleGroup, Signal

CONTEXT_ROOTS = {"signal", "details", "buyer", "text", "value_tier", "extract"}
SIGNAL_FIELDS = set(Signal.model_fields)
BUYER_FIELDS = set(Buyer.model_fields) | {"has_prior_tender_same_cpv", "n_tenders_before"}
LIST_OPS = {"in", "not_in", "contains_any"}
ID_RX = re.compile(r"^pb-[a-z0-9][a-z0-9-]{2,80}$")

_ALLOWED = (ast.Expression, ast.BoolOp, ast.And, ast.Or, ast.UnaryOp, ast.Not, ast.Compare, ast.Eq, ast.NotEq,
            ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn, ast.Constant, ast.List, ast.Tuple, ast.Name,
            ast.Attribute, ast.Load)


# --------------------------------------------------------------------------- loading

def load_raw(file: Path | str) -> dict:
    raw = yaml.safe_load(Path(file).read_text()) or {}
    return normalize(raw)


def normalize(raw: dict) -> dict:
    """Accept the short condition form of the spec example (`field: x` + `in: [...]`) as `op: in, value: [...]`."""
    def fix(node):
        if isinstance(node, dict):
            if "field" in node and "op" not in node:
                ops = [k for k in node if k in Condition.model_fields["op"].annotation.__args__]
                if len(ops) == 1:
                    node = {"field": node["field"], "op": ops[0], "value": node[ops[0]]}
            return {k: fix(v) for k, v in node.items()}
        if isinstance(node, list):
            return [fix(x) for x in node]
        return node
    return fix(raw)


def load(file: Path | str) -> Playbook:
    return Playbook.model_validate(load_raw(file))


def anchor_path(raw: dict | None) -> str:
    return ((raw or {}).get("window") or {}).get("anchor_from") or "signal.public_date"


def playbook_files(statuses=("live", "candidate")) -> list[Path]:
    return sorted(f for s in statuses for f in (path("playbooks") / s).glob("*.yaml"))


def find(playbook_id: str) -> Path:
    for f in playbook_files(("live", "candidate", "retired")):
        if f.stem == playbook_id or load_raw(f).get("id") == playbook_id:
            return f
    raise KeyError(f"no playbook {playbook_id!r}")


# --------------------------------------------------------------------------- context and expressions

def get_path(ctx: dict, dotted: str) -> Any:
    """Dotted path into the context. A bare name is looked up in signal, then details. Missing gives None."""
    parts = dotted.split(".")
    if parts[0] not in CONTEXT_ROOTS:
        sig = ctx.get("signal") or {}
        cur = sig if parts[0] in sig else (ctx.get("details") or {})
    else:
        cur, parts = ctx.get(parts[0]), parts[1:]
    for p in parts:
        if not isinstance(cur, dict):
            return None
        cur = cur.get(p)
    return cur


@lru_cache(maxsize=4096)
def parse_expr(src: str) -> ast.Expression:
    tree = ast.parse(src, mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED):
            raise ValueError(f"expression node {type(node).__name__} is not allowed: {src!r}")
        if isinstance(node, ast.Attribute) and not isinstance(node.value, (ast.Name, ast.Attribute)):
            raise ValueError(f"only dotted names are allowed: {src!r}")
    return tree


def expr_names(tree: ast.AST) -> list[str]:
    """Dotted names used in an expression, outermost only."""
    out, inner = [], set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and id(node) not in inner:
            out.append(_dotted(node))
            n = node.value
            while isinstance(n, ast.Attribute):
                inner.add(id(n))
                n = n.value
            inner.add(id(n))
        elif isinstance(node, ast.Name) and id(node) not in inner and node.id not in ("True", "False", "None"):
            out.append(node.id)
    return out


def _dotted(node: ast.AST) -> str:
    return _dotted(node.value) + "." + node.attr if isinstance(node, ast.Attribute) else node.id


_CMP = {ast.Eq: lambda a, b: a == b, ast.NotEq: lambda a, b: a != b, ast.Lt: lambda a, b: a < b,
        ast.LtE: lambda a, b: a <= b, ast.Gt: lambda a, b: a > b, ast.GtE: lambda a, b: a >= b,
        ast.In: lambda a, b: a in b, ast.NotIn: lambda a, b: a not in b}


def eval_expr(expr: str | ast.AST, ctx: dict) -> Any:
    tree = parse_expr(expr) if isinstance(expr, str) else expr
    return _eval(tree.body if isinstance(tree, ast.Expression) else tree, ctx)


def _eval(n: ast.AST, ctx: dict) -> Any:
    if isinstance(n, ast.Constant):
        return n.value
    if isinstance(n, (ast.List, ast.Tuple)):
        return [_eval(e, ctx) for e in n.elts]
    if isinstance(n, (ast.Name, ast.Attribute)):
        return get_path(ctx, _dotted(n))
    if isinstance(n, ast.BoolOp):  # Python semantics: `a or b` gives the first true value
        r = None
        for v in n.values:
            r = _eval(v, ctx)
            if bool(r) == isinstance(n.op, ast.Or):
                return r
        return r
    if isinstance(n, ast.UnaryOp):
        return not _eval(n.operand, ctx)
    if isinstance(n, ast.Compare):
        left = _eval(n.left, ctx)
        for op, comp in zip(n.ops, n.comparators):
            right = _eval(comp, ctx)
            try:
                if not _CMP[type(op)](left, right):
                    return False
            except TypeError:  # None or mixed types compare as false
                return False
            left = right
        return True
    raise ValueError(f"node {type(n).__name__} is not allowed")


def _as_cmp(v: Any, ref: Any) -> tuple[Any, Any]:
    if isinstance(v, date) and isinstance(ref, str):
        return v, date.fromisoformat(ref)
    if isinstance(v, str) and isinstance(ref, (int, float)):
        try:
            return float(v), ref
        except ValueError:
            return v, ref
    return v, ref


def check(cond: Condition, ctx: dict) -> bool:
    from backcast.prefilter.filters import match_keywords
    v, op, ref = get_path(ctx, cond.field), cond.op, cond.value
    if op == "exists":
        return v not in (None, "", [], {})
    if v is None:
        return op in ("not_in", "neq")
    if op in ("in", "not_in"):
        hit = bool(set(map(str, v)) & set(map(str, ref))) if isinstance(v, list) else v in ref
        return hit if op == "in" else not hit
    if op == "eq":
        return v == ref
    if op == "neq":
        return v != ref
    if op in ("gte", "lte"):
        a, b = _as_cmp(v, ref)
        try:
            return a >= b if op == "gte" else a <= b
        except TypeError:
            return False
    if op == "contains_any":
        if isinstance(v, list):
            return bool({str(x).lower() for x in v} & {str(x).lower() for x in ref})
        t = str(v).lower()
        return any(str(x).lower() in t for x in ref)
    if op == "keyword_list":
        return bool(match_keywords(v if isinstance(v, str) else json.dumps(v, ensure_ascii=False), ref))
    if op == "regex":
        return re.search(ref, v if isinstance(v, str) else json.dumps(v, ensure_ascii=False), re.I) is not None
    raise ValueError(f"unknown op {op}")


def eval_group(group: RuleGroup, ctx: dict) -> bool:
    def one(item):
        return eval_group(item, ctx) if isinstance(item, RuleGroup) else check(item, ctx)
    ok = True
    if group.all is not None:
        ok = all(one(i) for i in group.all)
    if ok and group.any is not None:
        ok = any(one(i) for i in group.any)
    return ok


def context(signal: dict, buyer: dict | None = None, derived: dict | None = None) -> dict:
    details = signal.get("details")
    if details is None:
        details = json.loads(signal.get("details_json") or "{}")
    return {"signal": signal, "details": details, "buyer": {**(buyer or {}), **(derived or {})},
            "text": " ".join(str(signal.get(k) or "") for k in ("title", "quote", "quote_en")),
            "value_tier": signal.get("value_tier") or "unknown", "extract": {}}


# --------------------------------------------------------------------------- LLM steps (after the trigger only)

def schemas() -> dict[str, type]:
    from pydantic import BaseModel

    from backcast import models
    from backcast.extract import grants, papers
    out = {}
    for mod in (models, papers, grants):
        for k, v in vars(mod).items():
            if isinstance(v, type) and issubclass(v, BaseModel) and v is not BaseModel:
                out[k] = v
    return out


def prompt_path(name: str) -> Path:
    p = Path(name)
    return p if p.is_absolute() else ROOT / (name if name.startswith("prompts/") else f"prompts/{name}")


def run_llm_steps(pb: Playbook, ctx: dict, dry_run: bool = False) -> float:
    """Fill ctx['extract'] from the playbook's LLM steps. Returns the USD estimate when dry_run."""
    from backcast.llm.client import complete, estimate_usd, load_prompt, render
    usd = 0.0
    flat = {**{f"signal_{k}": v for k, v in ctx["signal"].items()}, **{f"details_{k}": v for k, v in
            ctx["details"].items()}, "text": ctx["text"]}
    for step in pb.llm_steps:
        template, version = load_prompt(prompt_path(step.prompt).name)
        prompt = render(template, **flat)
        if dry_run:
            usd += estimate_usd(step.tier, len(prompt), 300)
            continue
        out = complete(tier=step.tier, prompt=prompt, prompt_version=version, workstream="factory",
                       step=f"llm_step:{pb.id}", schema=schemas()[step.output_schema], max_tokens=600)
        if out is not None:
            ctx["extract"].update(out.model_dump())
    return usd


# --------------------------------------------------------------------------- firing

def trigger_passes(pb: Playbook, ctx: dict) -> bool:
    s, t = ctx["signal"], pb.trigger
    if s.get("family") != t.family or (t.kinds and s.get("kind") not in t.kinds) or \
            (t.sources and s.get("source") not in t.sources):
        return False
    if pb.countries != "all" and s.get("country") not in pb.countries:
        return False
    return eval_group(t.rules, ctx)


def purchase_key(text: str, cpv: list[str]) -> str:
    from backcast.linker.hit_matcher import product_classes
    cls = sorted(product_classes(text))
    return ",".join(cls) if cls else re.sub(r"\W+", " ", (text or "").lower()).strip()[:60]


def fire(pb: Playbook, ctx: dict, as_of: date, raw: dict | None = None, resolve_buyer=None,
         use_llm: bool = True) -> dict | None:
    """One prediction dict (fields of models.Prediction, no outcome) or None.
    The trigger must already have passed. The window never starts before as_of. A closed window gives None."""
    if pb.llm_steps and use_llm:
        run_llm_steps(pb, ctx)
    s = ctx["signal"]
    buyer_val = eval_expr(pb.link.buyer_from, ctx)
    buyer_id = s.get("buyer_id") if pb.link.buyer_from in ("signal.buyer_id", "buyer_id") else None
    if buyer_id is None and buyer_val:
        buyer_id = resolve_buyer(str(buyer_val), s.get("country")) if resolve_buyer else None
    btype = (ctx.get("buyer") or {}).get("buyer_type")
    if pb.fields.buyer_types and btype not in pb.fields.buyer_types:
        return None
    anchor = eval_expr(anchor_path(raw), ctx)
    if isinstance(anchor, str):
        try:
            anchor = date.fromisoformat(anchor[:10])
        except ValueError:
            anchor = None
    if not isinstance(anchor, date):
        return None
    start = max(anchor + timedelta(days=pb.window.min_days), as_of)
    end = anchor + timedelta(days=pb.window.max_days)
    if end < as_of:
        return None
    expected = eval_expr(pb.link.expected_purchase_from, ctx)
    if isinstance(expected, list):
        expected = ", ".join(map(str, expected))
    # class names such as light_microscope become words, so the hit matcher can read them
    expected = str(expected or s.get("expected_purchase") or s.get("title") or "").replace("_", " ")[:300]
    cpv = pb.expected_cpv_prefixes or pb.fields.cpv_prefixes or \
        sorted({c[:3] for c in s.get("cpv_guess") or [] if len(c) >= 3})
    score = pb.score.base + sum(a.value for a in pb.score.add if eval_expr(a.when, ctx))
    unit = eval_expr(pb.link.unit_from, ctx) if pb.link.unit_from else None
    return dict(playbook_id=pb.id, playbook_version=pb.version, as_of=as_of, signal_ids=[s["signal_id"]],
                buyer_id=buyer_id, buyer_name=(buyer_val if isinstance(buyer_val, str) and buyer_val != buyer_id
                                               else s.get("buyer_name")),
                country=s.get("country"), org_unit=str(unit)[:200] if unit else None, expected_purchase=expected,
                cpv_prefixes=list(cpv), window_start=start, window_end=end,
                score=round(min(max(score, 0.0), 1.0), 3), value_tier=s.get("value_tier") or "unknown")


# --------------------------------------------------------------------------- compile

@dataclass
class Catalog:
    """What exists in the signals table: (family, source, kind) triples and details keys per kind."""
    triples: set[tuple[str, str, str]] = field(default_factory=set)
    details_keys: dict[str, set[str]] = field(default_factory=dict)

    def sources(self, family: str) -> set[str]:
        return {s for f, s, _ in self.triples if f == family}

    def kinds(self, family: str) -> set[str]:
        return {k for f, _, k in self.triples if f == family}


def catalog(con=None) -> Catalog:
    from backcast.db.store import connect
    con = con or connect()
    cat = Catalog()
    for fam, src, kind, keys in con.execute(
            "SELECT family, source, kind, list_distinct(flatten(list(json_keys(details_json::JSON)))) "
            "FROM signals GROUP BY ALL").fetchall():
        cat.triples.add((fam, src, kind))
        cat.details_keys.setdefault(kind, set()).update(keys or [])
    return cat


def _field_error(name: str, cat: Catalog | None, kinds: set[str], extract_fields: set[str] | None) -> str | None:
    parts = name.split(".")
    root = parts[0]
    dkeys = set().union(*(cat.details_keys.get(k, set()) for k in kinds)) if cat and kinds else None
    if root in ("text", "value_tier"):
        return None if len(parts) == 1 else f"{name}: {root} has no sub-fields"
    if root == "signal":
        return None if len(parts) == 2 and parts[1] in SIGNAL_FIELDS else f"unknown signal field {name!r}"
    if root == "buyer":
        return None if len(parts) == 2 and parts[1] in BUYER_FIELDS else f"unknown buyer field {name!r}"
    if root == "details":
        if len(parts) < 2:
            return f"{name}: give a details key"
        return None if dkeys is None or parts[1] in dkeys else f"unknown details key {parts[1]!r} for kinds {sorted(kinds)}"
    if root == "extract":
        if extract_fields is None:
            return f"{name}: extract fields need an LLM step and are not allowed in the trigger"
        return None if len(parts) >= 2 and parts[1] in extract_fields else f"unknown extract field {name!r}"
    if len(parts) == 1 and (root in SIGNAL_FIELDS or (dkeys is not None and root in dkeys)
                            or (dkeys is None and cat is None)):
        return None
    return f"unknown field {name!r}"


def compile_playbook(raw: dict | Playbook, cat: Catalog | None = None) -> list[str]:
    """Errors that stop a playbook from running deterministically. An empty list means it compiles."""
    from pydantic import ValidationError

    from backcast.prefilter.filters import LISTS
    if isinstance(raw, Playbook):
        raw = json.loads(raw.model_dump_json())
    raw = normalize(raw)
    errs: list[str] = []

    def raw_rules(node):  # a bad condition would otherwise parse as an empty RuleGroup
        for item in list((node or {}).get("all") or []) + list((node or {}).get("any") or []):
            if isinstance(item, dict) and "field" in item:
                try:
                    Condition.model_validate(item)
                except ValidationError as e:
                    errs.extend(f"schema: condition {item}: {x['msg']}" for x in e.errors())
            elif isinstance(item, dict) and ({"all", "any"} & set(item)):
                raw_rules(item)
            else:
                errs.append(f"schema: unknown rule item {item!r}")
    raw_rules(((raw.get("trigger") or {}).get("rules")))
    try:
        pb = Playbook.model_validate(raw)
    except ValidationError as e:
        return errs + [f"schema: {x['loc']}: {x['msg']}" for x in e.errors()]
    if not ID_RX.match(pb.id):
        errs.append(f"id {pb.id!r} must match {ID_RX.pattern}")
    t = pb.trigger
    if cat:
        bad_s = set(t.sources) - cat.sources(t.family)
        bad_k = set(t.kinds) - cat.kinds(t.family)
        if bad_s:
            errs.append(f"sources {sorted(bad_s)} have no {t.family} signals")
        if bad_k:
            errs.append(f"kinds {sorted(bad_k)} have no {t.family} signals")
    if pb.origin == "proposed" and (not t.sources or not t.kinds):
        errs.append("a proposed playbook must name its sources and kinds")
    kinds = set(t.kinds) or (cat.kinds(t.family) if cat else set())

    def walk(g: RuleGroup, depth=0):
        if g.all is None and g.any is None or not (g.all or g.any):
            errs.append("empty rule group")
        for item in (g.all or []) + (g.any or []):
            if isinstance(item, RuleGroup):
                walk(item, depth + 1)
                continue
            e = _field_error(item.field, cat, kinds, None)
            if e:
                errs.append(e)
            v = item.value
            if item.op in LIST_OPS and not (isinstance(v, list) and v):
                errs.append(f"{item.field} {item.op}: value must be a non-empty list")
            elif item.op == "keyword_list" and v not in LISTS:
                errs.append(f"{item.field}: unknown keyword list {v!r} (known: {', '.join(LISTS)})")
            elif item.op == "regex":
                try:
                    re.compile(str(v))
                except re.error as x:
                    errs.append(f"{item.field}: bad regex {v!r}: {x}")
            elif item.op in ("gte", "lte", "eq", "neq") and isinstance(v, (list, dict)):
                errs.append(f"{item.field} {item.op}: value must be a scalar")
            elif item.op in ("gte", "lte") and v is None:
                errs.append(f"{item.field} {item.op}: value missing")
    walk(t.rules)

    sch = schemas()
    extract_fields: set[str] | None = None
    for st in pb.llm_steps:
        if not prompt_path(st.prompt).exists():
            errs.append(f"llm step {st.id}: prompt file {st.prompt} not found")
        if st.output_schema not in sch:
            errs.append(f"llm step {st.id}: unknown output schema {st.output_schema!r}")
        else:
            extract_fields = (extract_fields or set()) | set(sch[st.output_schema].model_fields)
    anchor = (raw.get("window") or {}).get("anchor_from")
    for src in filter(None, (pb.link.buyer_from, pb.link.unit_from, pb.link.expected_purchase_from, anchor)):
        try:
            for name in expr_names(parse_expr(src)):
                e = _field_error(name, cat, kinds, extract_fields)
                if e:
                    errs.append("link: " + e)
        except (SyntaxError, ValueError) as x:
            errs.append(f"link {src!r}: {x}")
    w, lo = pb.window, -3650 if anchor else 0  # an anchor such as a contract end allows negative offsets
    if not lo <= w.min_days <= w.typical_days <= w.max_days <= 3650:
        errs.append(f"window must have {lo} <= min <= typical <= max <= 3650 days, got "
                    f"{w.min_days}/{w.typical_days}/{w.max_days}")
    if not 0 <= pb.score.base <= 1:
        errs.append("score.base must be in 0..1")
    for a in pb.score.add:
        try:
            for name in expr_names(parse_expr(a.when)):
                e = _field_error(name, cat, kinds, extract_fields)
                if e:
                    errs.append(f"score {a.when!r}: {e}")
        except (SyntaxError, ValueError) as x:
            errs.append(f"score {a.when!r}: {x}")
    for p in pb.expected_cpv_prefixes + pb.fields.cpv_prefixes:
        if not re.fullmatch(r"\d{2,8}", p):
            errs.append(f"CPV prefix {p!r} must be 2 to 8 digits")
    return errs
