#!/usr/bin/env python3
"""End-to-end reproducible pipeline for Olist Delivery Risk.

Steps:
  1. download_data.py    verify/fetch the nine canonical CSVs
  2. build_database.py   run 01_create_schema.sql + 02_load_data.sql
  3. run_queries.py      run 03_business_queries.sql -> reports/tables/*.csv
  4. validate_database.py run 04_validation_checks.sql (fails on any failed check)
  5. build_notebook.py   regenerate the notebook from its source template
  6. run_notebook.py     execute the notebook and refresh the charts

Usage:
    python scripts/run_pipeline.py
    python scripts/run_pipeline.py --skip-download --skip-notebook
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


def run_step(script: str) -> None:
    print(f"\n{'=' * 78}\n>>> {script}\n{'=' * 78}", flush=True)
    result = subprocess.run([sys.executable, str(SCRIPTS / script)], cwd=ROOT, check=False)
    if result.returncode != 0:
        raise SystemExit(f"Pipeline failed at {script} (exit {result.returncode})")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-download", action="store_true", help="Do not fetch/verify raw CSVs")
    parser.add_argument("--skip-notebook", action="store_true", help="Do not rebuild/execute the notebook")
    args = parser.parse_args()

    started = time.perf_counter()
    if not args.skip_download:
        run_step("download_data.py")
    run_step("build_database.py")
    run_step("run_queries.py")
    run_step("validate_database.py")
    if not args.skip_notebook:
        run_step("build_notebook.py")
        run_step("run_notebook.py")

    print(f"\nPipeline completed successfully in {time.perf_counter() - started:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
