#!/usr/bin/env python3
"""Execute every tagged query in sql/03_business_queries.sql and export CSVs.

Each query block starts with `-- @query: <name>`. Outputs:
    reports/tables/<name>.csv
    reports/tables/query_manifest.json
"""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "olist.duckdb"
SQL_PATH = ROOT / "sql" / "03_business_queries.sql"
OUT_DIR = ROOT / "reports" / "tables"

QUERY_MARKER = re.compile(r"^-- @query:\s*([A-Za-z0-9_]+)\s*$", re.MULTILINE)


def parse_queries(sql_text: str) -> list[tuple[str, str]]:
    matches = list(QUERY_MARKER.finditer(sql_text))
    if not matches:
        raise ValueError(f"No '-- @query:' markers found in {SQL_PATH}")
    queries: list[tuple[str, str]] = []
    for i, match in enumerate(matches):
        name = match.group(1)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(sql_text)
        body = sql_text[match.end() : end].strip()
        if not body:
            raise ValueError(f"Query {name} is empty")
        queries.append((name, body))
    names = [name for name, _ in queries]
    if len(set(names)) != len(names):
        raise ValueError("Duplicate @query names found")
    return queries


def main() -> int:
    if not DB_PATH.exists():
        raise SystemExit(
            f"Database not found: {DB_PATH}\nRun: python scripts/build_database.py"
        )

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    queries = parse_queries(SQL_PATH.read_text(encoding="utf-8"))
    con = duckdb.connect(str(DB_PATH), read_only=True)

    manifest_queries: list[dict[str, object]] = []
    print(f"Running {len(queries)} business queries from {SQL_PATH.name}")
    for name, sql in queries:
        df = con.execute(sql).fetchdf()
        csv_path = OUT_DIR / f"{name}.csv"
        df.to_csv(csv_path, index=False, encoding="utf-8")
        manifest_queries.append(
            {
                "name": name,
                "csv": f"reports/tables/{name}.csv",
                "rows": int(len(df)),
                "columns": [str(c) for c in df.columns],
            }
        )
        print(f"  {name:<32} {len(df):>4} rows x {len(df.columns):>2} cols -> {csv_path.name}")

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "database": "data/olist.duckdb",
        "sql_file": "sql/03_business_queries.sql",
        "query_count": len(manifest_queries),
        "queries": manifest_queries,
    }
    (OUT_DIR / "query_manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    con.close()
    print(f"[done] wrote {len(manifest_queries)} CSVs and query_manifest.json to reports/tables/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
