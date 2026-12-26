-- =============================================================================
-- 02_load_data.sql
-- Olist Delivery Risk | Load the nine canonical CSVs into the raw layer
-- =============================================================================
-- Prerequisite: run from the project root with files present in data/raw/.
-- `python scripts/download_data.py` fetches and verifies them.
-- Tables are empty after 01_create_schema.sql, so plain COPY is intentional.
-- DuckDB treats empty CSV fields as NULL by default, preserving missing
-- review comments, product attributes and carrier timestamps as NULL.
-- =============================================================================

COPY raw.customers
FROM 'data/raw/olist_customers_dataset.csv'
(FORMAT CSV, HEADER TRUE, DELIMITER ',');

COPY raw.geolocation
FROM 'data/raw/olist_geolocation_dataset.csv'
(FORMAT CSV, HEADER TRUE, DELIMITER ',');

COPY raw.order_items
FROM 'data/raw/olist_order_items_dataset.csv'
(FORMAT CSV, HEADER TRUE, DELIMITER ',');

COPY raw.order_payments
FROM 'data/raw/olist_order_payments_dataset.csv'
(FORMAT CSV, HEADER TRUE, DELIMITER ',');

COPY raw.order_reviews
FROM 'data/raw/olist_order_reviews_dataset.csv'
(FORMAT CSV, HEADER TRUE, DELIMITER ',');

COPY raw.orders
FROM 'data/raw/olist_orders_dataset.csv'
(FORMAT CSV, HEADER TRUE, DELIMITER ',');

COPY raw.products
FROM 'data/raw/olist_products_dataset.csv'
(FORMAT CSV, HEADER TRUE, DELIMITER ',');

COPY raw.sellers
FROM 'data/raw/olist_sellers_dataset.csv'
(FORMAT CSV, HEADER TRUE, DELIMITER ',');

COPY raw.product_category_translation
FROM 'data/raw/product_category_name_translation.csv'
(FORMAT CSV, HEADER TRUE, DELIMITER ',');
