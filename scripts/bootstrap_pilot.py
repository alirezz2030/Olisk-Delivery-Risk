#!/usr/bin/env python3
"""Bootstrap the 10-route pilot excess late GMV and excess late orders.

The ten pilot routes are selected on the same data used to size them, so the
observed excess is an optimistic upper bound (winner's curse). This script
reports a nonparametric order-level bootstrap interval conditional on the
selected routes: each replicate resamples orders within each of the ten pilot
routes and resamples all marketplace orders for the baseline late rate
(independent across routes).

Reads data/olist.duckdb (analytics.delivered_orders) and
reports/tables/q7_pilot_opportunity.csv; writes
reports/tables/q7_pilot_bootstrap.csv.

Usage:
    python scripts/bootstrap_pilot.py
    python scripts/bootstrap_pilot.py --replicates 20000 --seed 42
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "olist.duckdb"
PILOT_CSV = ROOT / "reports" / "tables" / "q7_pilot_opportunity.csv"
OUT_CSV = ROOT / "reports" / "tables" / "q7_pilot_bootstrap.csv"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replicates", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    if not DB_PATH.exists():
        raise SystemExit(f"Database not found: {DB_PATH}\nRun: python scripts/build_database.py")
    if not PILOT_CSV.exists():
        raise SystemExit(f"Pilot table not found: {PILOT_CSV}\nRun: python scripts/run_queries.py")

    pilot = pd.read_csv(PILOT_CSV)
    routes = pilot["route"].tolist()
    if len(routes) != 10:
        raise SystemExit(f"Expected 10 pilot routes in {PILOT_CSV.name}, found {len(routes)}")

    con = duckdb.connect(str(DB_PATH), read_only=True)
    df = con.execute(
        """
        SELECT route, is_late::INTEGER AS is_late, gmv::DOUBLE AS gmv
        FROM analytics.delivered_orders
        """
    ).fetchdf()
    con.close()

    baseline = df["is_late"].to_numpy(dtype=np.float64)
    n_market = len(baseline)
    observed_baseline = float(baseline.mean())
    observed_gmv = float(pilot["excess_late_gmv"].sum())
    observed_orders = float(pilot["excess_late_orders"].sum())

    route_arrays: dict[str, tuple[np.ndarray, np.ndarray]] = {}
    for route in routes:
        sub = df[df["route"] == route]
        if sub.empty:
            raise SystemExit(f"Pilot route not found in analytics.delivered_orders: {route}")
        route_arrays[route] = (
            sub["is_late"].to_numpy(dtype=np.float64),
            sub["gmv"].to_numpy(dtype=np.float64),
        )

    rng = np.random.default_rng(args.seed)
    gmv_totals = np.empty(args.replicates)
    order_totals = np.empty(args.replicates)
    chunk = 100  # cap memory: 100 x 96,470 baseline draws at a time

    for start in range(0, args.replicates, chunk):
        size = min(chunk, args.replicates - start)
        idx = rng.integers(0, n_market, size=(size, n_market))
        baseline_rates = baseline[idx].mean(axis=1)
        gmv_total = np.zeros(size)
        order_total = np.zeros(size)
        for route in routes:
            is_late, gmv = route_arrays[route]
            k = len(is_late)
            idx_route = rng.integers(0, k, size=(size, k))
            late_orders_b = is_late[idx_route]
            gmv_b = gmv[idx_route]
            gmv_total += (late_orders_b * gmv_b).sum(axis=1) - gmv_b.sum(axis=1) * baseline_rates
            order_total += late_orders_b.sum(axis=1) - k * baseline_rates
        gmv_totals[start : start + size] = gmv_total
        order_totals[start : start + size] = order_total

    gmv_low, gmv_high = np.percentile(gmv_totals, [2.5, 97.5])
    orders_low, orders_high = np.percentile(order_totals, [2.5, 97.5])

    summary = pd.DataFrame(
        [
            {
                "pilot_routes": len(routes),
                "baseline_late_rate_pct": round(observed_baseline * 100, 4),
                "observed_excess_late_gmv": round(observed_gmv, 2),
                "observed_excess_late_orders": round(observed_orders, 1),
                "bootstrap_replicates": args.replicates,
                "bootstrap_seed": args.seed,
                "ci95_low_excess_late_gmv": round(float(gmv_low), 2),
                "ci95_high_excess_late_gmv": round(float(gmv_high), 2),
                "bootstrap_median_excess_late_gmv": round(float(np.median(gmv_totals)), 2),
                "ci95_low_excess_late_orders": round(float(orders_low), 1),
                "ci95_high_excess_late_orders": round(float(orders_high), 1),
                "bootstrap_median_excess_late_orders": round(float(np.median(order_totals)), 1),
            }
        ]
    )

    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(OUT_CSV, index=False, encoding="utf-8")
    print(
        f"[bootstrap] {args.replicates:,} replicates (seed {args.seed}): "
        f"excess late GMV R${observed_gmv / 1000:,.1f}k, "
        f"95% interval R${gmv_low / 1000:,.1f}k-R${gmv_high / 1000:,.1f}k -> {OUT_CSV.name}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
