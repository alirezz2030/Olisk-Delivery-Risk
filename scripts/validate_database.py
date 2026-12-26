#!/usr/bin/env python3
"""Run sql/04_validation_checks.sql against the built database.

Writes reports/tables/validation_checks.csv and exits non-zero if any check
fails. Intended to run after scripts/build_database.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "olist.duckdb"
SQL_PATH = ROOT / "sql" / "04_validation_checks.sql"
OUT_PATH = ROOT / "reports" / "tables" / "validation_checks.csv"


def main() -> int:
    if not DB_PATH.exists():
        raise SystemExit(f"Database not found: {DB_PATH}\nRun: python scripts/build_database.py")

    con = duckdb.connect(str(DB_PATH), read_only=True)
    df = con.execute(SQL_PATH.read_text(encoding="utf-8")).fetchdf()
    con.close()

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT_PATH, index=False, encoding="utf-8")

    pd.set_option("display.width", 180)
    pd.set_option("display.max_colwidth", 60)
    view = df.copy()
    view["status"] = view["passed"].map({True: "PASS", False: "FAIL"})
    print(view[["status", "check_name", "expected", "actual"]].to_string(index=False))

    failed = int((~df["passed"].astype(bool)).sum())
    print(f"\n{len(df) - failed}/{len(df)} checks passed -> {OUT_PATH.relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
