-- =============================================================================
-- 01_create_schema.sql
-- Olist Delivery Risk | DuckDB schema, raw tables and analytics views
-- =============================================================================
-- Run from the project root (or use `python scripts/build_database.py`).
-- This script is destructive: it drops and recreates the `raw`, `analytics`
-- and `reporting` schemas so a rebuild is fully reproducible.
-- =============================================================================

DROP SCHEMA IF EXISTS reporting CASCADE;
DROP SCHEMA IF EXISTS analytics CASCADE;
DROP SCHEMA IF EXISTS raw CASCADE;

CREATE SCHEMA raw;
CREATE SCHEMA analytics;
CREATE SCHEMA reporting;

-- -----------------------------------------------------------------------------
-- RAW LAYER
-- One table per canonical Olist CSV. Types are explicit; money uses DECIMAL
-- so that loads and sums are exact to the cent.
-- -----------------------------------------------------------------------------

CREATE TABLE raw.customers (
    customer_id              VARCHAR PRIMARY KEY,
    customer_unique_id       VARCHAR NOT NULL,
    customer_zip_code_prefix VARCHAR,
    customer_city            VARCHAR,
    customer_state           VARCHAR
);

-- The canonical file has multiple geolocation points per ZIP prefix, so there
-- is no natural primary key.
CREATE TABLE raw.geolocation (
    geolocation_zip_code_prefix VARCHAR,
    geolocation_lat             DOUBLE,
    geolocation_lng             DOUBLE,
    geolocation_city            VARCHAR,
    geolocation_state           VARCHAR
);

CREATE TABLE raw.order_items (
    order_id          VARCHAR,
    order_item_id     INTEGER,
    product_id        VARCHAR,
    seller_id         VARCHAR,
    shipping_limit_date TIMESTAMP,
    price             DECIMAL(12, 2),
    freight_value     DECIMAL(12, 2),
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE raw.order_payments (
    order_id             VARCHAR,
    payment_sequential   INTEGER,
    payment_type         VARCHAR,
    payment_installments INTEGER,
    payment_value        DECIMAL(12, 2),
    PRIMARY KEY (order_id, payment_sequential)
);

-- review_id and order_id are not unique in the canonical file, so raw rows are
-- kept as-is and deduplicated by order in analytics.order_review.
CREATE TABLE raw.order_reviews (
    review_id               VARCHAR,
    order_id                VARCHAR,
    review_score            INTEGER,
    review_comment_title    VARCHAR,
    review_comment_message  VARCHAR,
    review_creation_date    TIMESTAMP,
    review_answer_timestamp TIMESTAMP
);

CREATE TABLE raw.orders (
    order_id                      VARCHAR PRIMARY KEY,
    customer_id                   VARCHAR,
    order_status                  VARCHAR,
    order_purchase_timestamp      TIMESTAMP,
    order_approved_at             TIMESTAMP,
    order_delivered_carrier_date  TIMESTAMP,
    order_delivered_customer_date TIMESTAMP,
    order_estimated_delivery_date TIMESTAMP
);

-- Canonical headers contain typos ("lenght"); they are normalised here.
CREATE TABLE raw.products (
    product_id                 VARCHAR PRIMARY KEY,
    product_category_name      VARCHAR,
    product_name_length        INTEGER,
    product_description_length INTEGER,
    product_photos_qty         INTEGER,
    product_weight_g           INTEGER,
    product_length_cm          INTEGER,
    product_height_cm          INTEGER,
    product_width_cm           INTEGER
);

CREATE TABLE raw.sellers (
    seller_id              VARCHAR PRIMARY KEY,
    seller_zip_code_prefix VARCHAR,
    seller_city            VARCHAR,
    seller_state           VARCHAR
);

CREATE TABLE raw.product_category_translation (
    product_category_name        VARCHAR PRIMARY KEY,
    product_category_name_english VARCHAR
);

-- -----------------------------------------------------------------------------
-- ANALYTICS LAYER
-- Reusable logical models exposed as views. They are defined here, before the
-- load, and materialise on demand once `02_load_data.sql` has populated raw.
-- -----------------------------------------------------------------------------

-- One row per order that has at least one item. `max_shipping_limit_at` is the
-- latest handoff deadline across all items in the order.
CREATE OR REPLACE VIEW analytics.order_item_rollup AS
SELECT
    i.order_id,
    COUNT(*)                                      AS item_count,
    COUNT(DISTINCT i.seller_id)                   AS seller_count,
    COUNT(DISTINCT s.seller_state)                AS seller_state_count,
    SUM(i.price)                                  AS merchandise_value,
    SUM(i.freight_value)                          AS freight_value,
    SUM(i.price + i.freight_value)                AS gmv,
    MAX(i.shipping_limit_date)                    AS max_shipping_limit_at
FROM raw.order_items AS i
JOIN raw.sellers AS s
  ON s.seller_id = i.seller_id
GROUP BY i.order_id;

-- Route attribution: an order is assigned to one origin state, namely the
-- seller state that contributes the largest share of item GMV. Ties break on
-- the state code. This keeps every order (and its GMV) in exactly one route.
CREATE OR REPLACE VIEW analytics.primary_seller AS
WITH seller_state_value AS (
    SELECT
        i.order_id,
        s.seller_state,
        SUM(i.price + i.freight_value) AS state_gmv
    FROM raw.order_items AS i
    JOIN raw.sellers AS s
      ON s.seller_id = i.seller_id
    GROUP BY i.order_id, s.seller_state
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY state_gmv DESC, seller_state
        ) AS rn
    FROM seller_state_value
)
SELECT order_id, seller_state AS primary_seller_state
FROM ranked
WHERE rn = 1;

-- Some orders have more than one review row; use the order-level average.
CREATE OR REPLACE VIEW analytics.order_review AS
SELECT
    order_id,
    AVG(review_score) AS review_score,
    COUNT(*)          AS review_count
FROM raw.order_reviews
GROUP BY order_id;

-- Payments can be split across methods/installments; sum per order.
CREATE OR REPLACE VIEW analytics.order_payment AS
SELECT
    order_id,
    SUM(payment_value) AS payment_value,
    COUNT(*)           AS payment_count
FROM raw.order_payments
GROUP BY order_id;

-- Core analysis table: one row per delivered order with delivery dates,
-- lateness, seller-handoff compliance, route, item economics and review score.
--
-- Definitions
--   * Delivered             : order_status = 'delivered' with purchase,
--                             customer-delivery and estimated dates present.
--   * Late                  : delivery DATE is after the estimated delivery
--                             DATE (the promise is a date, not midnight).
--   * days_late             : delivered date - estimated date, zero if on time.
--   * has_valid_carrier_leg : carrier handoff lies between purchase and
--                             customer delivery. 189 delivered orders fail this
--                             check in the canonical data and are kept for
--                             value/rate metrics but excluded from leg metrics.
--   * missed_seller_handoff : carrier handoff timestamp is after the latest
--                             item shipping_limit_date (NULL if leg invalid).
--   * gmv                   : item price + freight, in BRL. This is the
--                             marketplace transaction value, not Olist net
--                             revenue or profit.
CREATE OR REPLACE VIEW analytics.delivered_orders AS
WITH base AS (
    SELECT
        o.order_id,
        o.customer_id,
        c.customer_unique_id,
        c.customer_city,
        c.customer_state,
        o.order_purchase_timestamp      AS purchased_at,
        o.order_delivered_carrier_date  AS handed_to_carrier_at,
        o.order_delivered_customer_date AS delivered_at,
        o.order_estimated_delivery_date AS estimated_delivery_at,
        CAST(o.order_purchase_timestamp      AS DATE) AS purchase_date,
        CAST(o.order_delivered_carrier_date  AS DATE) AS handoff_date,
        CAST(o.order_delivered_customer_date AS DATE) AS delivered_date,
        CAST(o.order_estimated_delivery_date AS DATE) AS estimated_delivery_date,
        i.item_count,
        i.seller_count,
        i.seller_state_count,
        i.merchandise_value,
        i.freight_value,
        i.gmv,
        i.max_shipping_limit_at,
        ps.primary_seller_state AS seller_state,
        r.review_score,
        p.payment_value
    FROM raw.orders AS o
    JOIN raw.customers AS c
      ON c.customer_id = o.customer_id
    JOIN analytics.order_item_rollup AS i
      ON i.order_id = o.order_id
    JOIN analytics.primary_seller AS ps
      ON ps.order_id = o.order_id
    LEFT JOIN analytics.order_review AS r
      ON r.order_id = o.order_id
    LEFT JOIN analytics.order_payment AS p
      ON p.order_id = o.order_id
    WHERE o.order_status = 'delivered'
      AND o.order_purchase_timestamp      IS NOT NULL
      AND o.order_delivered_customer_date IS NOT NULL
      AND o.order_estimated_delivery_date IS NOT NULL
),
metrics AS (
    SELECT
        *,
        DATE_DIFF('day', purchase_date, delivered_date)          AS delivery_days,
        DATE_DIFF('day', purchase_date, estimated_delivery_date) AS promised_days,
        DATE_DIFF('day', delivered_date, estimated_delivery_date) AS schedule_variance_days,
        (delivered_date > estimated_delivery_date)                AS is_late,
        COALESCE(
            handed_to_carrier_at >= purchased_at
            AND handed_to_carrier_at <= delivered_at,
            FALSE
        ) AS has_valid_carrier_leg
    FROM base
)
SELECT
    m.order_id,
    m.customer_id,
    m.customer_unique_id,
    m.customer_city,
    m.customer_state,
    m.seller_state,
    m.seller_state || ' → ' || m.customer_state AS route,
    m.purchase_date,
    m.handoff_date,
    m.delivered_date,
    m.estimated_delivery_date,
    m.purchased_at,
    m.handed_to_carrier_at,
    m.delivered_at,
    m.estimated_delivery_at,
    m.item_count,
    m.seller_count,
    m.seller_state_count,
    m.merchandise_value,
    m.freight_value,
    m.gmv,
    m.payment_value,
    m.review_score,
    m.max_shipping_limit_at,
    m.delivery_days,
    m.promised_days,
    m.schedule_variance_days,
    m.is_late,
    GREATEST(DATE_DIFF('day', m.estimated_delivery_date, m.delivered_date), 0) AS days_late,
    m.has_valid_carrier_leg,
    CASE
        WHEN m.has_valid_carrier_leg
        THEN DATE_DIFF('day', m.purchase_date, m.handoff_date)
    END AS handling_days,
    CASE
        WHEN m.has_valid_carrier_leg
        THEN DATE_DIFF('day', m.handoff_date, m.delivered_date)
    END AS transit_days,
    CASE
        WHEN m.has_valid_carrier_leg
        THEN m.handed_to_carrier_at > m.max_shipping_limit_at
    END AS missed_seller_handoff
FROM metrics AS m;

-- Route-level performance, one row per origin state -> destination state.
CREATE OR REPLACE VIEW analytics.route_performance AS
SELECT
    seller_state,
    customer_state,
    route,
    COUNT(*)                                                               AS orders,
    SUM(is_late::INTEGER)                                                  AS late_orders,
    AVG(is_late::INTEGER)                                                  AS late_rate,
    SUM(gmv)                                                               AS gmv,
    SUM(CASE WHEN is_late THEN gmv ELSE 0 END)                             AS late_gmv,
    SUM(merchandise_value)                                                 AS merchandise_value,
    SUM(freight_value)                                                     AS freight_value,
    AVG(delivery_days)                                                     AS avg_delivery_days,
    AVG(promised_days)                                                     AS avg_promised_days,
    AVG(days_late) FILTER (WHERE is_late)                                  AS avg_days_late,
    AVG(review_score)                                                      AS avg_review_score,
    AVG(review_score) FILTER (WHERE is_late)                               AS late_avg_review_score,
    AVG(handling_days) FILTER (WHERE has_valid_carrier_leg)                AS avg_handling_days,
    AVG(transit_days)  FILTER (WHERE has_valid_carrier_leg)                AS avg_transit_days,
    AVG(handling_days) FILTER (WHERE is_late AND has_valid_carrier_leg)    AS late_avg_handling_days,
    AVG(transit_days)  FILTER (WHERE is_late AND has_valid_carrier_leg)    AS late_avg_transit_days,
    COUNT(*) FILTER (WHERE is_late AND has_valid_carrier_leg)              AS late_orders_with_leg_data,
    COUNT(*) FILTER (
        WHERE is_late AND has_valid_carrier_leg AND missed_seller_handoff
    )                                                                      AS late_orders_seller_missed_handoff,
    COUNT(*) FILTER (WHERE NOT has_valid_carrier_leg)                      AS invalid_carrier_leg_orders
FROM analytics.delivered_orders
GROUP BY seller_state, customer_state, route;
