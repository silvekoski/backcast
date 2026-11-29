"""Storage for the analytical tables and the shared ops state.

Each DuckDB table lives in data/tables/<name>.parquet and has exactly one owner
workstream that writes it with `write_table`. The write is atomic (temp file
plus rename), so many workers can read while one writes. `connect()` returns a
DuckDB connection with one view per table. `build_duckdb()` copies all tables
into data/backcast.duckdb as one file for the read API.

SQLite (data/ops.sqlite, WAL) holds write-heavy shared state: llm_cache,
budget_ledger, jobs, fetch_log.
"""
from __future__ import annotations

import json
import os
import sqlite3
import types
import typing
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterable, Literal, get_args, get_origin

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
from pydantic import BaseModel

from backcast import models as m
from backcast.config import path

# table name -> row model
TABLES: dict[str, type[BaseModel]] = {
    "notices": m.Notice,
    "buyers": m.Buyer,
    "procedures": m.Procedure,
    "signals": m.Signal,
    "chains": m.Chain,
    "playbooks": m.PlaybookRow,
    "predictions": m.Prediction,
    "backtest_runs": m.BacktestRun,
    "backtest_results": m.BacktestResult,
    "installed_base": m.InstalledBase,
    "buildings": m.Building,
    "rooms": m.Room,
    "room_items": m.RoomItem,
    "funnel_runs": m.FunnelRun,
}


def _arrow_type(tp: Any) -> pa.DataType:
    origin = get_origin(tp)
    if origin in (typing.Union, types.UnionType):
        args = [a for a in get_args(tp) if a is not type(None)]
        return _arrow_type(args[0])
    if origin is Literal:
        return pa.string()
    if origin is list:
        return pa.list_(_arrow_type(get_args(tp)[0]))
    return {
        str: pa.string(), int: pa.int64(), float: pa.float64(), bool: pa.bool_(),
        date: pa.date32(), datetime: pa.timestamp("us"),
    }.get(tp, pa.string())


def arrow_schema(model: type[BaseModel]) -> pa.Schema:
    hints = typing.get_type_hints(model)
    return pa.schema([(name, _arrow_type(hints[name])) for name in model.model_fields])


def table_path(name: str, part: str = "main") -> Path:
    """A table is a folder of part files: data/tables/<name>/<part>.parquet.
    Each producer writes its own part, so producers never overwrite each other."""
    return path("tables") / name / f"{part}.parquet"


def write_table(name: str, rows: Iterable[BaseModel | dict], mode: Literal["replace", "append"] = "replace",
                part: str = "main") -> int:
    """Validate rows against the table model and write one part file atomically.
    Use a part name per producer, for example write_table("signals", rows, part="research_fi")."""
    model = TABLES[name]
    schema = arrow_schema(model)
    dicts = [model.model_validate(r if isinstance(r, dict) else r.model_dump()).model_dump() for r in rows]
    for d in dicts:  # non-scalar leftovers become JSON text
        for k, v in d.items():
            if isinstance(v, (dict,)) or (isinstance(v, list) and v and isinstance(v[0], dict)):
                d[k] = json.dumps(v, default=str)
    new = pa.Table.from_pylist(dicts, schema=schema)
    target = table_path(name, part)
    target.parent.mkdir(parents=True, exist_ok=True)
    if mode == "append" and target.exists():
        new = pa.concat_tables([pq.read_table(target, schema=schema), new])
    tmp = target.with_suffix(f".tmp{os.getpid()}")
    pq.write_table(new, tmp)
    os.replace(tmp, target)
    return new.num_rows


def connect() -> duckdb.DuckDBPyConnection:
    """In-memory DuckDB with a view per table (empty typed view if the file is missing),
    plus `hf_notices` and `hf_documents` views over the raw dataset."""
    con = duckdb.connect()
    con.execute("SET memory_limit='3GB'")
    for name, model in TABLES.items():
        empty = table_path(name, "_empty")
        if not empty.exists():
            empty.parent.mkdir(parents=True, exist_ok=True)
            pq.write_table(arrow_schema(model).empty_table(), empty)
        glob = (empty.parent / "*.parquet").as_posix()
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{glob}', union_by_name=true)")
    for view, key in (("hf_notices", "hf_notices"), ("hf_documents", "hf_documents")):
        p = path(key)
        if p.exists():
            con.execute(f"CREATE VIEW {view} AS SELECT * FROM read_parquet('{p.as_posix()}')")
    return con


def read_rows(name: str, where: str = "", params: list | None = None) -> list[BaseModel]:
    """Read a table back as model instances."""
    con = connect()
    rel = con.execute(f"SELECT * FROM {name} {where}", params or [])
    cols = [c[0] for c in rel.description]
    model = TABLES[name]
    return [model.model_validate(dict(zip(cols, r))) for r in rel.fetchall()]


def build_duckdb() -> Path:
    """Materialize every table into data/backcast.duckdb (one file, for the read API)."""
    target = path("duckdb")
    tmp = target.with_suffix(".tmp.duckdb")
    tmp.unlink(missing_ok=True)
    con = duckdb.connect(tmp.as_posix())
    src = connect()
    for name in TABLES:
        con.register("t", src.execute(f"SELECT * FROM {name}").to_arrow_table())
        con.execute(f"CREATE TABLE {name} AS SELECT * FROM t")
        con.unregister("t")
    con.close()
    os.replace(tmp, target)
    return target


# --------------------------------------------------------------------------- SQLite ops

OPS_SCHEMA = """
CREATE TABLE IF NOT EXISTS llm_cache (
  key TEXT PRIMARY KEY, model TEXT, prompt_version TEXT, response TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS budget_ledger (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, workstream TEXT, step TEXT, model TEXT,
  tokens_in INTEGER, tokens_out INTEGER, cost_usd REAL, cached INTEGER, demo INTEGER
);
CREATE TABLE IF NOT EXISTS jobs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, payload TEXT, status TEXT,
  created_at TEXT, updated_at TEXT, error TEXT
);
CREATE TABLE IF NOT EXISTS fetch_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, source TEXT, url TEXT, status INTEGER,
  bytes INTEGER, raw_path TEXT, error TEXT
);
"""


def ops() -> sqlite3.Connection:
    p = path("ops_sqlite")
    p.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(p, timeout=60, isolation_level=None)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute("PRAGMA busy_timeout=60000")
    con.executescript(OPS_SCHEMA)
    return con


def log_fetch(source: str, url: str, status: int | None, nbytes: int = 0, raw_path: str | None = None,
              error: str | None = None) -> None:
    ops().execute(
        "INSERT INTO fetch_log (ts, source, url, status, bytes, raw_path, error) VALUES (?,?,?,?,?,?,?)",
        (datetime.now().isoformat(timespec="seconds"), source, url, status, nbytes, raw_path, error),
    )


def delete_part(name: str, part: str) -> None:
    table_path(name, part).unlink(missing_ok=True)
