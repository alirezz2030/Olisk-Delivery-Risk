# Data Dictionary & Provenance

## Source

- **Dataset:** [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) on Kaggle (`olistbr/brazilian-ecommerce`).
- **Primary download route:** the official Kaggle CLI — `kaggle datasets download olistbr/brazilian-ecommerce` — used by `scripts/download_data.py` when credentials are available. Configure Kaggle credentials with either token route: (1) export `KAGGLE_API_TOKEN` with an API token created in Kaggle account settings (API → Create New Token), or (2) use the legacy API key via `KAGGLE_USERNAME` + `KAGGLE_KEY` environment variables or `~/.kaggle/kaggle.json`; interactive `kaggle auth login` also works. See [kaggle.com/docs/api](https://www.kaggle.com/docs/api). The `kaggle` package is in `requirements.txt`.
- **Fallback route:** [bulutttt/olist-raw-data](https://huggingface.co/datasets/bulutttt/olist-raw-data) on Hugging Face, which serves the nine canonical CSVs byte-for-byte. `scripts/download_data.py` falls back to it automatically if the Kaggle CLI is missing, unauthenticated, fails, or produces files that fail verification. Use `--source kaggle` or `--source mirror` to force one route.
- **Attribution / license:** data is published by Olist. Kaggle lists the dataset under **CC BY-NC-SA 4.0**; review the source page before commercial use or redistribution. Raw files are kept untracked in Git and fetched on demand.
- **Coverage:** orders purchased 2016-09-15 through 2018-08-29; delivered orders in the analysis through 2018-10-17. Currency: nominal Brazilian real (BRL, R$).

## Files in `data/raw/`

| File | Rows | Grain | Key fields used | SHA-256 |
|---|---:|---|---|---|
| `olist_customers_dataset.csv` | 99,441 | One row per `customer_id` (order-level customer key) | `customer_id`, `customer_unique_id`, `customer_state`, `customer_city` | `983a4222…883d2` |
| `olist_geolocation_dataset.csv` | 1,000,163 | One row per geolocation point per ZIP prefix (not unique) | latitude/longitude, city, state | `b514f6fc…6d88d6` |
| `olist_order_items_dataset.csv` | 112,650 | One row per item in an order | `order_id`, `order_item_id`, `seller_id`, `shipping_limit_date`, `price`, `freight_value` | `0bc4d068…e279` |
| `olist_order_payments_dataset.csv` | 103,886 | One row per payment installment/sequence | `order_id`, `payment_sequential`, `payment_value` | `4f713964…3cc0` |
| `olist_order_reviews_dataset.csv` | 99,224 | One row per review (not unique per order) | `order_id`, `review_score` | `012b61c7…97d7` |
| `olist_orders_dataset.csv` | 99,441 | One row per order | `order_status`, purchase/carrier/customer-delivery/estimated timestamps | `8df58ef3…9ecf` |
| `olist_products_dataset.csv` | 32,951 | One row per product | `product_id`, `product_category_name` | `3e656962…a9cc` |
| `olist_sellers_dataset.csv` | 3,095 | One row per seller | `seller_id`, `seller_state`, `seller_city` | `1f643d2b…6a0e` |
| `product_category_name_translation.csv` | 71 | One row per category | Portuguese → English category name | `a81f0d1f…6278` |
| **Total** | **1,550,922** | | | |

Canonical byte sizes and full SHA-256 values are embedded in `scripts/download_data.py` and are re-verified on every download, whether the files come from the Kaggle CLI or the mirror.

## Reference

- `data/brazil_state_codes.csv` — 27 Brazilian state codes, names and regions. Used for chart labels/README context; not loaded into DuckDB.

## Analysis population

| Step | Orders | Notes |
|---|---:|---|
| Raw orders | 99,441 | All statuses |
| `order_status = 'delivered'` | 96,478 | 2,963 non-delivered orders excluded |
| Delivered with purchase, customer-delivery and estimated dates | **96,470** | 8 delivered orders lack a customer-delivery timestamp; all have items |

Key data-quality observations handled in `sql/01_create_schema.sql`:

- `order_reviews` has 99,224 rows for 98,673 distinct orders and 98,410 distinct `review_id`s → reviews are averaged to order grain.
- 1,275 delivered orders (1.3%) contain items from more than one seller; the route uses the seller state with the largest item GMV.
- 189 delivered orders (0.196%) have a carrier timestamp before purchase or after customer delivery → retained for late-rate and GMV metrics, excluded from seller-vs-carrier leg diagnostics.
- 646 delivered orders (0.67%) have no review score → excluded from review comparisons only.
- Item GMV (price + freight) differs from summed payment value by 0.018% → item GMV is used as the at-risk value; payment value is retained in `analytics.delivered_orders` for reconciliation.

## Query output tables

`python scripts/run_queries.py` writes one CSV per business query plus a manifest to `reports/tables/`:

| CSV | Rows | Question answered |
|---|---:|---|
| `q1_marketplace_baseline.csv` | 1 | Size of the problem: orders, GMV, late rate, value at risk, severity, review scores, definition sensitivity |
| `q2_monthly_delivery_risk.csv` | 20 | When lateness happens (full months Jan 2017 – Aug 2018) |
| `q3_route_priority_ranking.csv` | 70 | Every route with ≥100 orders, ranked by excess late GMV vs the 6.77% baseline |
| `q4_failure_stage.csv` | 2 | Late orders split into seller handoff miss vs carrier-leg lateness |
| `q5_destination_state_risk.csv` | 27 | Destination-state exposure and transit times |
| `q6_review_impact.csv` | 2 | Review score distribution for late vs on-time orders |
| `q7_pilot_opportunity.csv` | 10 | Top-10 route pilot sizing with cumulative excess late GMV and orders |
| `q8_route_monthly_drilldown.csv` | 160 | Monthly trend for the eight routes with the largest late GMV |
| `q7_pilot_bootstrap.csv` | 1 | 95% order-level bootstrap interval for the 10-route pilot excess late GMV/orders, produced by `scripts/bootstrap_pilot.py` |
| `validation_checks.csv` | 27 | Automated data-quality/reconciliation checks produced by `scripts/validate_database.py` |
