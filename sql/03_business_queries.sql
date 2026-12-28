-- =============================================================================
-- 03_business_queries.sql
-- Olist Delivery Risk | Business question:
--   "Which delivery routes cause late orders, and how much revenue is at risk?"
-- =============================================================================
-- Each query is tagged with `-- @query: <name>`. `python scripts/run_queries.py`
-- executes each block, writes reports/tables/<name>.csv and records metadata
-- in reports/tables/query_manifest.json. The notebook reads ONLY those CSV
-- outputs, so the SQL layer is the single source of truth for every number.
--
-- Core definitions
--   Late          delivered calendar date > promised calendar date
--   Route         primary seller state -> customer state
--   GMV at risk   item price + freight on late orders (BRL)
--   Excess GMV    late GMV minus what the route would carry at the 6.77%
--                 marketplace late rate
--   Route scope   >= 100 delivered orders (70 routes; 94.6% of orders,
--                 91.5% of GMV) to avoid ranking noise from tiny lanes
-- =============================================================================


-- -----------------------------------------------------------------------------
-- Q1 | What is the size of the problem?
-- One-row marketplace baseline: volume, lateness, value at risk, review scores.
-- -----------------------------------------------------------------------------
-- @query: q1_marketplace_baseline
WITH m AS (
    SELECT
        COUNT(*)                                                  AS delivered_orders,
        SUM(gmv)                                                  AS delivered_gmv,
        COUNT(*) FILTER (WHERE is_late)                           AS late_orders,
        COUNT(*) FILTER (
            WHERE delivered_at > estimated_delivery_at
        )                                                         AS late_orders_timestamp_rule,
        SUM(CASE WHEN is_late THEN gmv ELSE 0 END)                AS late_gmv,
        AVG(is_late::INTEGER)                                     AS late_rate,
        AVG(delivery_days)                                        AS avg_delivery_days,
        AVG(promised_days)                                        AS avg_promised_days,
        AVG(delivery_days) FILTER (WHERE is_late)                 AS late_avg_delivery_days,
        AVG(promised_days) FILTER (WHERE is_late)                 AS late_avg_promised_days,
        AVG(days_late) FILTER (WHERE is_late)                     AS avg_days_late,
        MEDIAN(days_late) FILTER (WHERE is_late)                  AS median_days_late,
        QUANTILE_CONT(days_late, 0.90) FILTER (WHERE is_late)     AS p90_days_late,
        AVG(review_score) FILTER (WHERE is_late)                  AS late_avg_review_score,
        AVG(review_score) FILTER (WHERE NOT is_late)              AS on_time_avg_review_score,
        COUNT(*) FILTER (WHERE is_late AND has_valid_carrier_leg) AS late_orders_with_leg_data,
        COUNT(*) FILTER (
            WHERE is_late AND has_valid_carrier_leg AND missed_seller_handoff
        )                                                         AS late_orders_seller_missed_handoff,
        COUNT(*) FILTER (WHERE NOT has_valid_carrier_leg)         AS invalid_carrier_leg_orders,
        MIN(purchase_date)                                        AS first_purchase_date,
        MAX(purchase_date)                                        AS last_purchase_date,
        MAX(delivered_date)                                       AS last_delivery_date
    FROM analytics.delivered_orders
)
SELECT
    (SELECT COUNT(*) FROM raw.orders)                             AS orders_in_raw,
    (SELECT COUNT(*) FROM raw.orders
      WHERE order_status = 'delivered')                           AS delivered_status_orders,
    m.delivered_orders                                            AS delivered_orders_analyzed,
    m.first_purchase_date,
    m.last_purchase_date,
    m.last_delivery_date,
    ROUND(m.delivered_gmv, 2)                                     AS delivered_gmv,
    m.late_orders,
    ROUND(
        100.0 * m.late_orders / NULLIF(m.delivered_orders, 0), 2
    )                                                             AS late_rate_pct,
    m.late_orders_timestamp_rule                                AS late_orders_timestamp_rule,
    ROUND(
        100.0 * m.late_orders_timestamp_rule / NULLIF(m.delivered_orders, 0), 2
    )                                                             AS late_rate_timestamp_pct,
    ROUND(m.late_gmv, 2)                                          AS late_gmv,
    ROUND(100.0 * m.late_gmv / NULLIF(m.delivered_gmv, 0), 2)     AS late_gmv_share_pct,
    ROUND(m.avg_delivery_days, 2)                                 AS avg_delivery_days,
    ROUND(m.avg_promised_days, 2)                                 AS avg_promised_days,
    ROUND(m.late_avg_delivery_days, 2)                            AS late_avg_delivery_days,
    ROUND(m.late_avg_promised_days, 2)                            AS late_avg_promised_days,
    ROUND(m.avg_days_late, 2)                                     AS avg_days_late,
    ROUND(m.median_days_late, 1)                                  AS median_days_late,
    ROUND(m.p90_days_late, 1)                                     AS p90_days_late,
    ROUND(m.late_avg_review_score, 2)                             AS late_avg_review_score,
    ROUND(m.on_time_avg_review_score, 2)                          AS on_time_avg_review_score,
    m.late_orders_with_leg_data,
    m.late_orders_seller_missed_handoff,
    ROUND(
        100.0 * m.late_orders_seller_missed_handoff
        / NULLIF(m.late_orders_with_leg_data, 0), 2
    )                                                             AS seller_missed_handoff_share_pct,
    m.invalid_carrier_leg_orders
FROM m;


-- -----------------------------------------------------------------------------
-- Q2 | When does lateness happen?
-- Monthly trend across full trading months (Jan 2017 - Aug 2018).
-- -----------------------------------------------------------------------------
-- @query: q2_monthly_delivery_risk
SELECT
    strftime(purchase_date, '%Y-%m')                                  AS purchase_month,
    COUNT(*)                                                          AS orders,
    COUNT(*) FILTER (WHERE is_late)                                             AS late_orders,
    ROUND(AVG(is_late::INTEGER) * 100, 2)                             AS late_rate_pct,
    ROUND(SUM(gmv), 2)                                                AS gmv,
    ROUND(SUM(CASE WHEN is_late THEN gmv ELSE 0 END), 2)              AS late_gmv,
    ROUND(
        100.0 * SUM(CASE WHEN is_late THEN gmv ELSE 0 END) / NULLIF(SUM(gmv), 0),
        2
    )                                                                 AS late_gmv_share_pct,
    ROUND(AVG(days_late) FILTER (WHERE is_late), 2)                   AS avg_days_late,
    ROUND(AVG(handling_days) FILTER (
        WHERE is_late AND has_valid_carrier_leg), 2)                  AS late_avg_handling_days,
    ROUND(AVG(transit_days) FILTER (
        WHERE is_late AND has_valid_carrier_leg), 2)                  AS late_avg_transit_days,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE is_late AND has_valid_carrier_leg AND missed_seller_handoff
        ) / NULLIF(COUNT(*) FILTER (
            WHERE is_late AND has_valid_carrier_leg
        ), 0),
        2
    )                                                                 AS late_seller_missed_handoff_pct,
    ROUND(AVG(review_score) FILTER (WHERE is_late), 2)                AS late_avg_review_score
FROM analytics.delivered_orders
WHERE purchase_date >= DATE '2017-01-01'
  AND purchase_date <  DATE '2018-09-01'
GROUP BY 1
ORDER BY 1;


-- -----------------------------------------------------------------------------
-- Q3 | Which routes are the hotspots, and how much value is at risk?
-- Every route with >= 100 delivered orders, ranked by late GMV ABOVE the
-- marketplace baseline ("excess late GMV"). This separates true route defects
-- from high-volume routes that simply carry more orders.
-- -----------------------------------------------------------------------------
-- @query: q3_route_priority_ranking
WITH baseline AS (
    SELECT AVG(is_late::INTEGER) AS baseline_late_rate
    FROM analytics.delivered_orders
),
total AS (
    SELECT SUM(CASE WHEN is_late THEN gmv ELSE 0 END) AS total_late_gmv
    FROM analytics.delivered_orders
),
route_metrics AS (
    SELECT
        seller_state,
        customer_state,
        route,
        COUNT(*)                                                       AS orders,
        COUNT(*) FILTER (WHERE is_late)                                          AS late_orders,
        AVG(is_late::INTEGER)                                          AS late_rate,
        SUM(gmv)                                                       AS gmv,
        SUM(CASE WHEN is_late THEN gmv ELSE 0 END)                     AS late_gmv,
        AVG(days_late) FILTER (WHERE is_late)                          AS avg_days_late,
        AVG(handling_days) FILTER (
            WHERE is_late AND has_valid_carrier_leg)                   AS late_avg_handling_days,
        AVG(transit_days) FILTER (
            WHERE is_late AND has_valid_carrier_leg)                   AS late_avg_transit_days,
        AVG(promised_days) FILTER (WHERE is_late)                      AS late_avg_promised_days,
        AVG(review_score) FILTER (WHERE is_late)                       AS late_avg_review_score,
        COUNT(*) FILTER (
            WHERE is_late AND has_valid_carrier_leg
        )                                                              AS late_orders_with_leg_data,
        COUNT(*) FILTER (
            WHERE is_late AND has_valid_carrier_leg AND missed_seller_handoff
        )                                                              AS late_seller_missed_orders
    FROM analytics.delivered_orders
    GROUP BY seller_state, customer_state, route
    HAVING COUNT(*) >= 100
),
scored AS (
    SELECT
        rm.*,
        b.baseline_late_rate,
        rm.late_gmv - rm.gmv * b.baseline_late_rate                 AS excess_late_gmv,
        rm.late_orders - rm.orders * b.baseline_late_rate           AS excess_late_orders,
        100.0 * rm.late_gmv / NULLIF(t.total_late_gmv, 0)           AS late_gmv_share_pct
    FROM route_metrics AS rm
    CROSS JOIN baseline AS b
    CROSS JOIN total AS t
)
SELECT
    ROW_NUMBER() OVER (
        ORDER BY excess_late_gmv DESC, late_gmv DESC, orders DESC, route
    )                                                                  AS priority_rank,
    seller_state,
    customer_state,
    route,
    orders,
    late_orders,
    ROUND(late_rate * 100, 2)                                          AS late_rate_pct,
    ROUND(baseline_late_rate * 100, 2)                                 AS baseline_late_rate_pct,
    ROUND(late_rate * 100 - baseline_late_rate * 100, 1)               AS late_rate_gap_pp,
    ROUND(gmv, 2)                                                      AS gmv,
    ROUND(late_gmv, 2)                                                 AS late_gmv,
    ROUND(late_gmv_share_pct, 2)                                       AS late_gmv_share_pct,
    ROUND(gmv * baseline_late_rate, 2)                                 AS expected_late_gmv_at_baseline,
    ROUND(excess_late_gmv, 2)                                          AS excess_late_gmv,
    ROUND(excess_late_orders, 1)                                       AS excess_late_orders,
    ROUND(
        100.0 * late_seller_missed_orders / NULLIF(late_orders_with_leg_data, 0), 1
    )                                                                  AS seller_missed_handoff_share_pct,
    ROUND(100.0 - 100.0 * late_seller_missed_orders
        / NULLIF(late_orders_with_leg_data, 0), 1)                     AS carrier_leg_share_pct,
    ROUND(avg_days_late, 1)                                            AS avg_days_late,
    ROUND(late_avg_handling_days, 1)                                   AS late_avg_handling_days,
    ROUND(late_avg_transit_days, 1)                                    AS late_avg_transit_days,
    ROUND(late_avg_promised_days, 1)                                   AS late_avg_promised_days,
    ROUND(late_avg_review_score, 2)                                    AS late_avg_review_score
FROM scored
ORDER BY priority_rank;


-- -----------------------------------------------------------------------------
-- Q4 | Where in the delivery journey does lateness happen?
-- Late orders with valid carrier timestamps split by whether the seller missed
-- the handoff deadline (shipping_limit_date) or the carrier leg ran late.
-- -----------------------------------------------------------------------------
-- @query: q4_failure_stage
WITH late_leg AS (
    SELECT
        CASE
            WHEN missed_seller_handoff THEN 'Seller missed handoff deadline'
            ELSE 'Handed off on time; carrier leg late'
        END                 AS failure_stage,
        gmv,
        days_late,
        handling_days,
        transit_days,
        promised_days,
        review_score
    FROM analytics.delivered_orders
    WHERE is_late
      AND has_valid_carrier_leg
),
grouped AS (
    SELECT
        failure_stage,
        COUNT(*)              AS late_orders,
        SUM(gmv)              AS late_gmv,
        AVG(days_late)        AS avg_days_late,
        AVG(handling_days)    AS avg_handling_days,
        AVG(transit_days)     AS avg_transit_days,
        AVG(promised_days)    AS avg_promised_days,
        AVG(review_score)     AS avg_review_score
    FROM late_leg
    GROUP BY failure_stage
)
SELECT
    failure_stage,
    late_orders,
    ROUND(100.0 * late_orders / SUM(late_orders) OVER (), 2) AS share_of_late_orders_pct,
    ROUND(late_gmv, 2)                                      AS late_gmv,
    ROUND(avg_days_late, 2)                                 AS avg_days_late,
    ROUND(avg_handling_days, 2)                             AS avg_handling_days,
    ROUND(avg_transit_days, 2)                              AS avg_transit_days,
    ROUND(avg_promised_days, 2)                             AS avg_promised_days,
    ROUND(avg_review_score, 2)                              AS avg_review_score
FROM grouped
ORDER BY late_orders DESC;


-- -----------------------------------------------------------------------------
-- Q5 | Which destination states absorb the risk?
-- Customer-state view (all origins combined), sorted by late GMV.
-- -----------------------------------------------------------------------------
-- @query: q5_destination_state_risk
SELECT
    customer_state,
    COUNT(*)                                                       AS orders,
    COUNT(*) FILTER (WHERE is_late)                                          AS late_orders,
    ROUND(AVG(is_late::INTEGER) * 100, 2)                          AS late_rate_pct,
    ROUND(SUM(gmv), 2)                                             AS gmv,
    ROUND(SUM(CASE WHEN is_late THEN gmv ELSE 0 END), 2)           AS late_gmv,
    ROUND(
        100.0 * SUM(CASE WHEN is_late THEN gmv ELSE 0 END) / NULLIF(SUM(gmv), 0),
        2
    )                                                              AS late_gmv_share_pct,
    ROUND(AVG(handling_days) FILTER (WHERE has_valid_carrier_leg), 2) AS avg_handling_days,
    ROUND(AVG(transit_days)  FILTER (WHERE has_valid_carrier_leg), 2) AS avg_transit_days,
    ROUND(AVG(promised_days), 2)                                   AS avg_promised_days,
    ROUND(AVG(days_late) FILTER (WHERE is_late), 2)                AS avg_days_late,
    ROUND(AVG(review_score) FILTER (WHERE is_late), 2)             AS late_avg_review_score
FROM analytics.delivered_orders
GROUP BY customer_state
ORDER BY late_gmv DESC, customer_state;


-- -----------------------------------------------------------------------------
-- Q6 | What does lateness cost in customer sentiment?
-- Compare review outcomes for late vs on-time orders.
-- -----------------------------------------------------------------------------
-- @query: q6_review_impact
WITH reviewed AS (
    SELECT
        CASE WHEN is_late THEN 'Late' ELSE 'On time' END AS delivery_status,
        review_score
    FROM analytics.delivered_orders
    WHERE review_score IS NOT NULL
)
SELECT
    delivery_status,
    COUNT(*)                                                          AS reviewed_orders,
    ROUND(AVG(review_score), 2)                                       AS avg_review_score,
    ROUND(100.0 * COUNT(*) FILTER (WHERE review_score <= 2) / COUNT(*), 1) AS pct_1_or_2_star,
    ROUND(100.0 * COUNT(*) FILTER (WHERE review_score = 1)   / COUNT(*), 1) AS pct_1_star,
    ROUND(100.0 * COUNT(*) FILTER (WHERE review_score <= 3) / COUNT(*), 1) AS pct_1_to_3_star,
    ROUND(100.0 * COUNT(*) FILTER (WHERE review_score = 5)   / COUNT(*), 1) AS pct_5_star
FROM reviewed
GROUP BY delivery_status
ORDER BY delivery_status;


-- -----------------------------------------------------------------------------
-- Q7 | How big is the in-sample pilot excess (an upper bound)?
-- Top 10 routes by excess late GMV, selected on the same data used to size
-- them. The "excess" column is late GMV / orders above the marketplace
-- baseline; because the routes are picked as the worst, the 10-route total is
-- an optimistic upper bound. The 95% bootstrap interval is produced by
-- scripts/bootstrap_pilot.py -> reports/tables/q7_pilot_bootstrap.csv.
-- Cumulative columns show the in-sample case for a focused 10-route pilot.
-- -----------------------------------------------------------------------------
-- @query: q7_pilot_opportunity
WITH baseline AS (
    SELECT AVG(is_late::INTEGER) AS baseline_late_rate
    FROM analytics.delivered_orders
),
total AS (
    SELECT SUM(CASE WHEN is_late THEN gmv ELSE 0 END) AS total_late_gmv
    FROM analytics.delivered_orders
),
route_metrics AS (
    SELECT
        seller_state,
        customer_state,
        route,
        COUNT(*)                                          AS orders,
        COUNT(*) FILTER (WHERE is_late)                             AS late_orders,
        AVG(is_late::INTEGER)                             AS late_rate,
        SUM(gmv)                                          AS gmv,
        SUM(CASE WHEN is_late THEN gmv ELSE 0 END)        AS late_gmv
    FROM analytics.delivered_orders
    GROUP BY seller_state, customer_state, route
    HAVING COUNT(*) >= 100
),
positive AS (
    SELECT
        rm.*,
        rm.late_gmv - rm.gmv * b.baseline_late_rate    AS excess_late_gmv,
        rm.late_orders - rm.orders * b.baseline_late_rate AS excess_late_orders
    FROM route_metrics AS rm
    CROSS JOIN baseline AS b
    WHERE rm.late_gmv - rm.gmv * b.baseline_late_rate > 0
),
ranked AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            ORDER BY excess_late_gmv DESC, late_gmv DESC, route
        ) AS priority_rank
    FROM positive
),
cumulative AS (
    SELECT
        r.*,
        SUM(excess_late_gmv) OVER (
            ORDER BY priority_rank ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_excess_late_gmv,
        SUM(excess_late_orders) OVER (
            ORDER BY priority_rank ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS cumulative_excess_late_orders
    FROM ranked AS r
)
SELECT
    priority_rank,
    route,
    seller_state,
    customer_state,
    orders,
    late_orders,
    ROUND(late_rate * 100, 2)                                             AS late_rate_pct,
    ROUND(late_gmv, 2)                                                    AS late_gmv,
    ROUND(excess_late_gmv, 2)                                             AS excess_late_gmv,
    ROUND(excess_late_orders, 1)                                          AS excess_late_orders,
    ROUND(cumulative_excess_late_gmv, 2)                                  AS cumulative_excess_late_gmv,
    ROUND(cumulative_excess_late_orders, 1)                               AS cumulative_excess_late_orders,
    ROUND(
        100.0 * cumulative_excess_late_gmv / NULLIF(t.total_late_gmv, 0), 2
    )                                                                     AS cumulative_share_of_total_late_gmv_pct
FROM cumulative
CROSS JOIN total AS t
WHERE priority_rank <= 10
ORDER BY priority_rank;


-- -----------------------------------------------------------------------------
-- Q8 | Are the hotspot routes chronically late or shock-prone?
-- Monthly drill-down for the eight routes with the largest late GMV
-- (full trading months only). Used in the notebook to inspect SP -> RJ.
-- -----------------------------------------------------------------------------
-- @query: q8_route_monthly_drilldown
WITH top_routes AS (
    SELECT seller_state, customer_state, route
    FROM analytics.route_performance
    WHERE orders >= 100
    ORDER BY late_gmv DESC, orders DESC, route
    LIMIT 8
),
monthly AS (
    SELECT
        d.route,
        strftime(d.purchase_date, '%Y-%m') AS purchase_month,
        COUNT(*)                           AS orders,
        COUNT(*) FILTER (WHERE d.is_late)  AS late_orders,
        AVG(d.is_late::INTEGER)            AS late_rate,
        SUM(CASE WHEN d.is_late THEN d.gmv ELSE 0 END) AS late_gmv,
        AVG(d.days_late) FILTER (WHERE d.is_late)       AS avg_days_late
    FROM analytics.delivered_orders AS d
    JOIN top_routes AS t
      ON t.seller_state = d.seller_state
     AND t.customer_state = d.customer_state
    WHERE d.purchase_date >= DATE '2017-01-01'
      AND d.purchase_date <  DATE '2018-09-01'
    GROUP BY d.route, strftime(d.purchase_date, '%Y-%m')
)
SELECT
    route,
    purchase_month,
    orders,
    late_orders,
    ROUND(late_rate * 100, 2)    AS late_rate_pct,
    ROUND(late_gmv, 2)           AS late_gmv,
    ROUND(avg_days_late, 2)      AS avg_days_late
FROM monthly
ORDER BY route, purchase_month;
