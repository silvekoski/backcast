"""Read-only API for local use (spec 10.3): the tables in data/backcast.duckdb, plus GET /data/<file>, which serves
the same JSON as the static export in ui/public/data/ (the UI uses it when VITE_API_URL is set).

Run: uv run uvicorn backcast.api:app --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import importlib.metadata
import os
from functools import lru_cache

import duckdb
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from backcast.config import path
from backcast.db.store import TABLES, build_duckdb, connect

app = FastAPI(title="Backcast read API", version=importlib.metadata.version("backcast"))
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])


@lru_cache
def _db() -> duckdb.DuckDBPyConnection:
    """Open data/backcast.duckdb read-only. Rebuild it first when a table part is newer than the file."""
    p = path("duckdb")
    newest = max((f.stat().st_mtime for f in path("tables").glob("*/*.parquet")), default=0)
    if not p.exists() or p.stat().st_mtime < newest:
        # shortcut: store.build_duckdb calls .arrow(), which DuckDB 2 removed; drop the fallback when the store is fixed
        build_duckdb() if hasattr(duckdb.DuckDBPyConnection, "arrow") else _build_duckdb()
    return duckdb.connect(p.as_posix(), read_only=True)


def _build_duckdb() -> None:
    """Same file as store.build_duckdb, copied through ATTACH."""
    target = path("duckdb")
    tmp = target.with_suffix(".api-tmp.duckdb")
    tmp.unlink(missing_ok=True)
    src = connect()
    src.execute(f"ATTACH '{tmp.as_posix()}' AS out")
    for name in TABLES:
        src.execute(f"CREATE TABLE out.{name} AS SELECT * FROM {name}")
    src.execute("DETACH out")
    os.replace(tmp, target)


def _rows(sql: str, params: list) -> list[dict]:
    cur = _db().cursor()  # one cursor per request: FastAPI runs sync handlers in threads
    rel = cur.execute(sql, params)
    cols = [c[0] for c in rel.description]
    return [dict(zip(cols, r)) for r in rel.fetchall()]


@app.get("/tables")
def tables() -> dict[str, int]:
    """Row count of every table."""
    return {name: _rows(f"SELECT count(*) AS n FROM {name}", [])[0]["n"] for name in TABLES}


@app.get("/tables/{name}")
def table(name: str, request: Request, limit: int = Query(100, ge=1, le=1000), offset: int = Query(0, ge=0)) -> dict:
    """Rows of one table. Any other query parameter is an equality filter on a column, e.g. ?signal_id=rfi:26333."""
    if name not in TABLES:
        raise HTTPException(404, f"No table {name}. Tables: {', '.join(TABLES)}")
    cols = list(TABLES[name].model_fields)
    filters = {k: v for k, v in request.query_params.items() if k not in ("limit", "offset")}
    bad = [k for k in filters if k not in cols]
    if bad:
        raise HTTPException(400, f"Unknown column(s) {bad}. Columns: {', '.join(cols)}")
    where = " AND ".join(f'CAST("{k}" AS VARCHAR) = ?' for k in filters)
    sql = f"SELECT * FROM {name}{' WHERE ' + where if where else ''} ORDER BY \"{cols[0]}\" LIMIT ? OFFSET ?"
    return {"table": name, "limit": limit, "offset": offset, "rows": _rows(sql, [*filters.values(), limit, offset])}


@app.get("/data/{file:path}")
def data(file: str) -> FileResponse:
    """The static export file, for example /data/cards.json or /data/buildings/<id>/building.json."""
    root = path("ui_data").resolve()
    p = (root / file).resolve()
    if not p.is_relative_to(root) or p.suffix != ".json" or not p.is_file():
        raise HTTPException(404, f"No export file {file}. Run `backcast export ui`.")
    return FileResponse(p, media_type="application/json")
