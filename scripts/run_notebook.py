#!/usr/bin/env python3
"""Execute analysis/delivery_risk_analysis.ipynb in place and save outputs.

A project-local ipykernel is registered with an absolute interpreter path so
the notebook uses this environment's packages even when the venv is not
activated in the calling shell.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(__file__).resolve().parents[1]
NOTEBOOK = ROOT / "analysis" / "delivery_risk_analysis.ipynb"
KERNEL_NAME = "olist-delivery-risk"


def ensure_kernel() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "ipykernel",
            "install",
            "--sys-prefix",
            "--name",
            KERNEL_NAME,
            "--display-name",
            "Olist Delivery Risk (project venv)",
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise SystemExit(f"Could not register project kernel:\n{result.stdout}\n{result.stderr}")


def main() -> int:
    if not NOTEBOOK.exists():
        raise SystemExit(
            f"Notebook not found: {NOTEBOOK}\nRun: python scripts/build_notebook.py"
        )
    ensure_kernel()

    nb = nbformat.read(NOTEBOOK, as_version=4)
    for cell in nb.cells:
        if cell.cell_type == "code":
            cell["outputs"] = []
            cell["execution_count"] = None

    client = NotebookClient(
        nb,
        timeout=600,
        kernel_name=KERNEL_NAME,
        resources={"metadata": {"path": str(NOTEBOOK.parent)}},
    )
    client.execute()
    nbformat.write(nb, NOTEBOOK)

    code_cells = [c for c in nb.cells if c.cell_type == "code"]
    images = sum(
        1
        for cell in code_cells
        for output in cell.get("outputs", [])
        if "image/png" in output.get("data", {})
    )
    print(f"Executed {len(code_cells)} code cells; {images} PNG output(s)")
    print(f"Saved {NOTEBOOK.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
