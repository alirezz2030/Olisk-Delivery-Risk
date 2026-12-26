# Olist Delivery Risk
### Which delivery routes cause late orders, and how much revenue is at risk?

![Route-level late delivery risk: top 10 routes by late GMV above baseline](reports/figures/route_delivery_risk.png)

**Bottom line:** **6.77%** of delivered orders arrive after the promised date, putting **R$1.15M of GMV at risk** (7.46% of delivered GMV). The problem is concentrated: **SP → RJ** alone carries **R$95.6k of late GMV above the marketplace baseline**, and a **10-route pilot** addresses **R$202.9k of excess late GMV** — 17.6% of all late GMV. **72.2%** of late orders were handed to the carrier on time, pointing first to carrier-leg performance; seller handoff compliance is a secondary, lane-specific fix.

## Business question

**Which delivery routes cause late orders, and how much revenue is at risk?**

| Concept | Definition |
|---|---|
| **Late order** | Delivered **calendar date** is later than the promised estimated delivery date. |
| **Route** | Primary seller state → customer state (seller state with the largest item GMV in the order). |
| **GMV at risk** | Item price + freight on late orders (BRL). It is marketplace transaction value, not Olist net revenue or profit. |
| **Excess late GMV** | Route late GMV − (route GMV × 6.77% baseline). Measures risk above what normal marketplace performance would predict. |
| **Route scope** | 70 routes with **≥100 delivered orders**, covering 94.6% of orders and 91.5% of GMV. |
| **Failure stage** | **Seller miss** if carrier handoff occurred after the latest item `shipping_limit_date`; otherwise the **carrier leg** ran late. |

**Dataset:** [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) — 9 tables, 1,550,922 rows, 99,441 orders, purchases Sep 2016 – Aug 2018. Analysis population: **96,470 delivered orders** with complete dates and items. All numbers are reproducible from the SQL layer.

## Key findings

1. **The baseline is material.** 6,534 late orders carry **R$1,150,892 of GMV**. Late orders arrive **10.6 days late on average** (median 7, 90th percentile 22) and average **2.27 stars vs 4.29** for on-time orders. Counting any timestamp after midnight on the promise date would raise the late rate to 8.11%; calendar-date comparison matches the customer promise.
2. **SP → RJ is the biggest addressable lane.** 8,156 orders, **14.1% late**, **R$180.7k late GMV** (15.7% of all late GMV), of which **R$95.6k is excess** — 47% of the top-10 excess. The lane reached **29.9%–42.1% late** in the four shock months (Nov–Dec 2017, Feb–Mar 2018), versus **5.3%** across the other 16 full months. Late orders on this lane average **1.86 stars**, below the 2.27 late-order average.
3. **Ten routes form a focused pilot.** SP → RJ, SP → BA, SP → MA, SP → CE, SP → ES, SP → PE, SC → RJ, PR → RJ, SP → AL and PR → ES carry **R$202.9k of excess late GMV** and roughly **1,091 excess late orders** (17.6% of all late GMV). Seven originate in São Paulo; three terminate in Rio de Janeiro.
4. **SP → SP is a volume issue, not a route defect.** It has the largest *absolute* late GMV (**R$220.6k**, 19.2% of total) but a **4.65%** late rate, below the 6.77% baseline. Its excess is **−R$49.6k**, ranking 70th of 70. It still deserves seller-handoff attention: **41.1%** of its late orders missed the handoff deadline.
5. **The failure point differs by lane.**
   - Overall, **72.2%** of late orders (4,717 of 6,531 with valid timestamps) were handed to the carrier on time and still arrived late; carrier transit averaged **31.6 days** against a 23.7-day promise.
   - Seller handoff misses explain **27.8%** (1,814); handling averaged **13.9 days**.
   - Carrier leg dominates SP → RJ (79.3%), SP → BA (87.5%), SP → CE (87.2%) and SP → ES (82.8%). Seller misses dominate PR → SP (55.1%), SP → SP (41.1%) and MG → SP (39.6%).
6. **Peak windows drive a third of late GMV.** Feb–Mar 2018 produced **R$371.9k** of late GMV — **32.3%** of the total in two of 20 months. Nov 2017 added R$148.9k at 12.4% late.
7. **Late delivery damages sentiment.** **62.4%** of reviewed late orders receive 1–2 stars vs 9.2% on time; 53.7% receive 1 star vs 6.6%. Only 16.5% give 5 stars vs 62.2%. This is an association, not a causal estimate.

## Recommendation

1. **Run a 10-route control tower targeting the 6.77% baseline.** Manage weekly on late rate, excess late GMV and seller-handoff compliance. If the top 10 routes perform at baseline, roughly **R$202.9k of late GMV** and **1,091 late orders** are avoided — 17.6% of all late GMV.
2. **Start with SP → RJ as a carrier-performance lane.** 79.3% of its late orders were handed off on time, and the risk is concentrated in recurring shock months. Pre-book linehaul/last-mile capacity for November and Q1, enforce transit SLAs and add carrier ID per order so the responsible carrier can be identified.
3. **Treat SP → SP, PR → SP and MG → SP as seller-handoff lanes.** They account for **R$255.7k** of absolute late GMV and miss handoff on 41.1%, 55.1% and 39.6% of late orders. Use daily handoff-aging alerts, pickup-slot discipline and seller scorecards.
4. **Build peak-season readiness and service recovery.** Pre-position carrier capacity for Nov and Feb–Mar, send proactive delay notifications and prioritize support for predicted-late orders. With late reviews at 2.27 stars, customer recovery belongs in the ROI case.
5. **Pilot with a control group and avoid vanity fixes.** Compare pilot lanes with matched lanes before/after; track actual transit, handoff compliance and review scores. Do not “fix” lateness only by padding promised dates. Treat small lanes such as PR → ES (109 orders) and SP → AL (255 orders) as validation cases.

## SQL layer and outputs

```text
sql/
├── 01_create_schema.sql      # raw tables + analytics.delivered_orders + analytics.route_performance
├── 02_load_data.sql          # typed COPY of the 9 CSV files
├── 03_business_queries.sql   # 8 tagged business queries (the only source of notebook numbers)
└── 04_validation_checks.sql  # 27 reconciliation and data-quality checks
```

| Query tag | Output | Answers |
|---|---|---|
| `q1_marketplace_baseline` | baseline KPI row (26 columns) | How big is the problem? Includes timestamp-rule sensitivity. |
| `q2_monthly_delivery_risk` | monthly, Jan 2017–Aug 2018 | When does lateness happen? |
| `q3_route_priority_ranking` | 70 routes ≥100 orders | Which routes are hotspots and how much is above baseline? |
| `q4_failure_stage` | 2 rows | Seller handoff miss vs carrier-leg lateness |
| `q5_destination_state_risk` | 27 states | Which destinations absorb risk? |
| `q6_review_impact` | 2 rows | What happens to review scores? |
| `q7_pilot_opportunity` | top 10 routes, cumulative | What is a focused pilot worth? |
| `q8_route_monthly_drilldown` | 8 routes × 20 months | Is SP → RJ chronically slow or shock-prone? |

Query outputs live in [`reports/tables/`](reports/tables/) with [`query_manifest.json`](reports/tables/query_manifest.json). The executed notebook is [`analysis/delivery_risk_analysis.ipynb`](analysis/delivery_risk_analysis.ipynb); it reads only those CSV outputs. Full table definitions, row counts and checksums are in [`data/README.md`](data/README.md).

## How to run

Requires Python 3.11+ (tested on 3.14.7, DuckDB 2.0.1). From the project root in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt

# One command: verify/download CSVs -> build DB -> export queries -> validate -> rebuild/execute notebook
.venv\Scripts\python.exe scripts\run_pipeline.py
```

Or run the SQL layer step by step:

```powershell
.venv\Scripts\python.exe scripts\download_data.py      # fetch + SHA-256 verify 9 CSVs into data/raw/
.venv\Scripts\python.exe scripts\build_database.py     # runs 01_create_schema.sql, then 02_load_data.sql
.venv\Scripts\python.exe scripts\run_queries.py        # runs 03_business_queries.sql -> reports/tables/*.csv
.venv\Scripts\python.exe scripts\validate_database.py  # runs 04_validation_checks.sql, exits non-zero on failure
.venv\Scripts\python.exe scripts\run_notebook.py       # executes the notebook and refreshes reports/figures/
```

- `scripts/build_database.py --download` fetches data and builds in one step; the raw CSVs are kept in `data/raw/` locally for immediate runs.
- `scripts/run_queries.py` splits `03_business_queries.sql` on `-- @query: <name>` markers, so any DuckDB client can also run the SQL directly from the project root. `sql/02_load_data.sql` uses paths relative to the project root.
- (Optional) open `data/olist.duckdb` in any DuckDB client; schemas are `raw` (source tables), `analytics` (views), and `reporting` (reserved). Query `analytics.delivered_orders` or `analytics.route_performance` for ad hoc analysis.

## Project structure

```text
olist-delivery-risk/
├── README.md                          # this file
├── requirements.txt
├── data/
│   ├── README.md                      # provenance, data dictionary, checksums
│   ├── brazil_state_codes.csv         # state code/name/region reference
│   ├── raw/                           # 9 canonical CSVs (fetched/verified by script)
│   └── olist.duckdb                   # built by scripts/build_database.py
├── sql/                               # 4 SQL scripts listed above
├── scripts/
│   ├── download_data.py               # verified downloader
│   ├── build_database.py              # DDL + load
│   ├── run_queries.py                 # execute Q1–Q8 + export CSVs/manifest
│   ├── validate_database.py           # run checks, fail on any FAIL
│   ├── build_notebook.py              # notebook source template (regenerates .ipynb)
│   ├── run_notebook.py                # execute notebook in place
│   └── run_pipeline.py                # end-to-end orchestrator
├── analysis/
│   └── delivery_risk_analysis.ipynb   # executed notebook with one hero chart and tables
└── reports/
    ├── figures/route_delivery_risk.png
    └── tables/                        # q1–q8 CSVs, validation_checks.csv, query_manifest.json
```

## Limitations

- **Observational, not causal.** Routes are not randomly assigned; carrier identity, refunds, returns and Olist's commission/profit are unavailable. GMV at risk is a transaction-value proxy, not lost profit.
- **Delivered-order scope.** 2,963 non-delivered orders and 8 delivered orders without a delivery timestamp are excluded, understating total service failure.
- **Definition sensitivity.** Calendar-date lateness is 6.77%; counting any delivery timestamp after midnight on the promise date gives 8.11%.
- **Route approximation.** Multi-seller orders (1.3% of delivered orders) are assigned to the seller state with the largest item GMV.
- **Data-quality exclusions.** 189 orders (0.20%) with invalid carrier timestamp sequences are excluded from leg diagnostics only; 646 delivered orders (0.67%) without a review are excluded from review comparisons.
- **Snapshot and sample size.** Purchases span Sep 2016–Aug 2018 (deliveries through Oct 2018); re-validate on current operations. The ≥100-order route threshold controls noise, but small lanes remain volatile and no confidence intervals are reported. Values are nominal BRL.

## Data & license

Data is published by Olist via Kaggle (`olistbr/brazilian-ecommerce`); the Kaggle page lists **CC BY-NC-SA 4.0**. Review the source license before commercial use or redistribution. The downloader verifies the canonical files against SHA-256 checksums from the mirror.
