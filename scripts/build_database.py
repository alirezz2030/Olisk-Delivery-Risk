#!/usr/bin/env python3
"""Build the DuckDB database from the SQL DDL and load scripts.

Run from anywhere:
    python scripts/build_database.py            # requires data/raw/*.csv
    python scripts/build_database.py --download # fetch CSVs first

The script is destructive to the `data/olist.duckdb` file's schemas: it drops
and recreates `raw`, `analytics` and `reporting` (see 01_create_schema.sql).
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
SQL_DIR = ROOT / "sql"
DB_PATH = ROOT / "data" / "olist.duckdb"

RAW_TABLES = (
    "customers",
    "geolocation",
    "order_items",
    "order_payments",
    "order_reviews",
    "orders",
    "products",
    "sellers",
    "product_category_translation",
)


def check_raw_files() -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    from download_data import FILES, verify  # noqa: PLC0415

    missing = [
        name
        for name, (size, sha) in FILES.items()
        if not verify(RAW_DIR / name, size, sha)
    ]
    if missing:
        raise SystemExit(
            "Raw data missing or failing checksum:\n  - "
            + "\n  - ".join(missing)
            + "\nRun: python scripts/download_data.py"
        )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--download",
        action="store_true",
        help="Run scripts/download_data.py before building",
    )
    args = parser.parse_args()

    if args.download:
        sys.path.insert(0, str(ROOT / "scripts"))
        import download_data  # noqa: PLC0415

        rc = download_data.main([])
        if rc != 0:
            return rc

    check_raw_files()
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    os.chdir(ROOT)  # COPY paths in 02_load_data.sql are relative to the project root

    started = time.perf_counter()
    con = duckdb.connect(str(DB_PATH))
    con.execute("PRAGMA enable_progress_bar = false;")

    ddl_path = SQL_DIR / "01_create_schema.sql"
    load_path = SQL_DIR / "02_load_data.sql"

    t0 = time.perf_counter()
    con.execute(ddl_path.read_text(encoding="utf-8"))
    print(f"[ddl ] {ddl_path.name}  ({time.perf_counter() - t0:.1f}s)")

    t0 = time.perf_counter()
    con.execute(load_path.read_text(encoding="utf-8"))
    print(f"[load] {load_path.name}  ({time.perf_counter() - t0:.1f}s)")

    print("\nRaw table row counts")
    for table in RAW_TABLES:
        n = con.execute(f"SELECT COUNT(*) FROM raw.{table}").fetchone()[0]
        print(f"  raw.{table:<30} {n:>10,}")

    n_orders = con.execute("SELECT COUNT(*) FROM analytics.delivered_orders").fetchone()[0]
    n_routes = con.execute("SELECT COUNT(*) FROM analytics.route_performance").fetchone()[0]
    print(f"\nAnalytics views ready: {n_orders:,} delivered orders across {n_routes} routes")
    con.execute("CHECKPOINT")
    con.close()
    print(f"[done] {DB_PATH.relative_to(ROOT)}  ({time.perf_counter() - started:.1f}s total)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
