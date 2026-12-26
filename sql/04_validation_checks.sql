-- =============================================================================
-- 04_validation_checks.sql
-- Olist Delivery Risk | Automated data-quality and reconciliation checks
-- =============================================================================
-- Returns one row per check: check_name, expected, actual, passed.
-- Executed by `python scripts/validate_database.py`, which fails (exit 1) if
-- any check is false.
-- =============================================================================

WITH checks AS (
    -- Canonical source row counts (snapshot fingerprint) ---------------------
    SELECT 'raw.customers row count' AS check_name, '99441' AS expected,
           CAST(COUNT(*) AS VARCHAR) AS actual, COUNT(*) = 99441 AS passed
    FROM raw.customers
    UNION ALL
    SELECT 'raw.geolocation row count', '1000163', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 1000163
    FROM raw.geolocation
    UNION ALL
    SELECT 'raw.order_items row count', '112650', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 112650
    FROM raw.order_items
    UNION ALL
    SELECT 'raw.order_payments row count', '103886', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 103886
    FROM raw.order_payments
    UNION ALL
    SELECT 'raw.order_reviews row count', '99224', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 99224
    FROM raw.order_reviews
    UNION ALL
    SELECT 'raw.orders row count', '99441', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 99441
    FROM raw.orders
    UNION ALL
    SELECT 'raw.products row count', '32951', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 32951
    FROM raw.products
    UNION ALL
    SELECT 'raw.sellers row count', '3095', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 3095
    FROM raw.sellers
    UNION ALL
    SELECT 'raw.product_category_translation row count', '71', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 71
    FROM raw.product_category_translation

    -- Delivered-order population ---------------------------------------------
    UNION ALL
    SELECT 'analytics delivered orders', '96470', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 96470
    FROM analytics.delivered_orders
    UNION ALL
    SELECT 'analytics late orders', '6534', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 6534
    FROM analytics.delivered_orders WHERE is_late
    UNION ALL
    SELECT 'timestamp-rule late orders (sensitivity)', '7826', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 7826
    FROM analytics.delivered_orders WHERE delivered_at > estimated_delivery_at
    UNION ALL
    SELECT 'duplicate order_id in delivered_orders', '0',
           CAST(COUNT(*) - COUNT(DISTINCT order_id) AS VARCHAR),
           COUNT(*) - COUNT(DISTINCT order_id) = 0
    FROM analytics.delivered_orders
    UNION ALL
    SELECT 'delivered orders missing a route', '0', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 0
    FROM analytics.delivered_orders WHERE route IS NULL OR seller_state IS NULL OR customer_state IS NULL
    UNION ALL
    SELECT 'delivered orders without a review score', '<= 1.000%',
           CAST(ROUND(100.0 * COUNT(*) FILTER (WHERE review_score IS NULL) / COUNT(*), 3) AS VARCHAR) || '%',
           100.0 * COUNT(*) FILTER (WHERE review_score IS NULL) / COUNT(*) <= 1.0
    FROM analytics.delivered_orders

    -- Definition and range checks --------------------------------------------
    UNION ALL
    SELECT 'negative delivery or promised days', '0', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 0
    FROM analytics.delivered_orders WHERE delivery_days < 0 OR promised_days < 0
    UNION ALL
    SELECT 'late flag disagrees with dates', '0', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 0
    FROM analytics.delivered_orders
    WHERE is_late <> (delivered_date > estimated_delivery_date)
    UNION ALL
    SELECT 'zero or negative GMV orders', '0', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 0
    FROM analytics.delivered_orders WHERE gmv <= 0 OR merchandise_value < 0 OR freight_value < 0
    UNION ALL
    SELECT 'invalid review scores (outside 1-5)', '0', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 0
    FROM analytics.delivered_orders WHERE review_score NOT BETWEEN 1 AND 5
    UNION ALL
    SELECT 'handoff flag set on an invalid carrier leg', '0', CAST(COUNT(*) AS VARCHAR), COUNT(*) = 0
    FROM analytics.delivered_orders
    WHERE NOT has_valid_carrier_leg AND missed_seller_handoff IS NOT NULL
    UNION ALL
    SELECT 'sales date coverage is 2016-09-15 to 2018-08-29', '2016-09-15..2018-08-29',
           CAST(MIN(purchase_date) AS VARCHAR) || '..' || CAST(MAX(purchase_date) AS VARCHAR),
           MIN(purchase_date) = DATE '2016-09-15' AND MAX(purchase_date) = DATE '2018-08-29'
    FROM analytics.delivered_orders

    -- Reconciliation across models -------------------------------------------
    UNION ALL
    SELECT 'route_performance order count vs delivered_orders', '96470',
           CAST((SELECT SUM(orders) FROM analytics.route_performance) AS VARCHAR),
           (SELECT SUM(orders) FROM analytics.route_performance) = (SELECT COUNT(*) FROM analytics.delivered_orders)
    UNION ALL
    SELECT 'route_performance late orders vs delivered_orders', '6534',
           CAST((SELECT SUM(late_orders) FROM analytics.route_performance) AS VARCHAR),
           (SELECT SUM(late_orders) FROM analytics.route_performance) = (SELECT COUNT(*) FROM analytics.delivered_orders WHERE is_late)
    UNION ALL
    SELECT 'route_performance GMV difference', '0.00',
           printf('%.2f', ABS((SELECT SUM(gmv) FROM analytics.route_performance) - (SELECT SUM(gmv) FROM analytics.delivered_orders))),
           ABS((SELECT SUM(gmv) FROM analytics.route_performance) - (SELECT SUM(gmv) FROM analytics.delivered_orders)) < 0.01
    UNION ALL
    SELECT 'route_performance late GMV difference', '0.00',
           printf('%.2f', ABS(
               (SELECT SUM(late_gmv) FROM analytics.route_performance)
               - (SELECT SUM(gmv) FROM analytics.delivered_orders WHERE is_late)
           )),
           ABS(
               (SELECT SUM(late_gmv) FROM analytics.route_performance)
               - (SELECT SUM(gmv) FROM analytics.delivered_orders WHERE is_late)
           ) < 0.01
    UNION ALL
    SELECT 'invalid carrier-leg orders share', '<= 1.000%',
           CAST(ROUND(100.0 * COUNT(*) FILTER (WHERE NOT has_valid_carrier_leg) / COUNT(*), 3) AS VARCHAR) || '%',
           100.0 * COUNT(*) FILTER (WHERE NOT has_valid_carrier_leg) / COUNT(*) <= 1.0
    FROM analytics.delivered_orders
    UNION ALL
    SELECT 'item GMV vs payment value difference', '<= 0.100%',
           CAST(ROUND(100.0 * ABS(SUM(gmv) - SUM(payment_value)) / SUM(payment_value), 3) AS VARCHAR) || '%',
           100.0 * ABS(SUM(gmv) - SUM(payment_value)) / SUM(payment_value) <= 0.1
    FROM analytics.delivered_orders
    WHERE payment_value IS NOT NULL
)
SELECT check_name, expected, actual, passed
FROM checks
ORDER BY passed, check_name;
