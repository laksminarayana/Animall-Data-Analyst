-- DuckDB
-- Animall Data Analyst Assignment
-- Run from the animall_data_analyst directory.

DROP TABLE IF EXISTS stg_users;
DROP TABLE IF EXISTS stg_events;
DROP TABLE IF EXISTS stg_payments;
DROP TABLE IF EXISTS stg_paywall;
DROP TABLE IF EXISTS stg_marketing;

-- 1. Dataset loading
CREATE TABLE stg_users AS
SELECT * FROM read_csv_auto('data/users.csv', header=true);

CREATE TABLE stg_events AS
SELECT * FROM read_csv_auto('data/events.csv', header=true);

CREATE TABLE stg_payments AS
SELECT * FROM read_csv_auto('data/payments.csv', header=true);

CREATE TABLE stg_paywall AS
SELECT * FROM read_csv_auto('data/paywall_test.csv', header=true);

CREATE TABLE stg_marketing AS
SELECT * FROM read_csv_auto('data/marketing_spend.csv', header=true);

-- 2. Timestamp conversion, state normalization, and internal-account exclusion
CREATE OR REPLACE TABLE users_clean AS
SELECT
    CAST(user_id AS BIGINT) AS user_id,
    TRY_CAST(signup_at AS TIMESTAMP) AS signup_at,
    CASE
        WHEN LOWER(TRIM(state)) IN ('up', 'uttar pradesh') THEN 'Uttar Pradesh'
        WHEN LOWER(TRIM(state)) IN ('mp', 'madhya pradesh') THEN 'Madhya Pradesh'
        WHEN LOWER(TRIM(state)) IN ('haryana') THEN 'Haryana'
        WHEN LOWER(TRIM(state)) IN ('rajasthan') THEN 'Rajasthan'
        WHEN LOWER(TRIM(state)) IN ('bihar') THEN 'Bihar'
        WHEN LOWER(TRIM(state)) IN ('punjab') THEN 'Punjab'
        WHEN LOWER(TRIM(state)) IN ('maharashtra') THEN 'Maharashtra'
        WHEN LOWER(TRIM(state)) IN ('gujarat') THEN 'Gujarat'
        ELSE 'Unknown'
    END AS state,
    LOWER(TRIM(device_ram_tier)) AS device_ram_tier,
    LOWER(TRIM(acquisition_channel)) AS acquisition_channel,
    NULLIF(TRIM(CAST(campaign_id AS VARCHAR)), '') AS campaign_id,
    CAST(is_internal AS INTEGER) AS is_internal
FROM stg_users
WHERE TRY_CAST(signup_at AS TIMESTAMP) IS NOT NULL
  AND CAST(is_internal AS INTEGER) = 0;

-- 3. Duplicate event handling: retain the lowest event_id row for each duplicated event_id
CREATE OR REPLACE TABLE events_clean AS
WITH ranked_events AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY event_id ORDER BY event_id, event_ts) AS rn
    FROM stg_events
)
SELECT
    CAST(event_id AS BIGINT) AS event_id,
    CAST(user_id AS BIGINT) AS user_id,
    TRY_CAST(event_ts AS TIMESTAMP) AS event_ts,
    LOWER(TRIM(event_name)) AS event_name,
    CAST(app_version AS VARCHAR) AS app_version
FROM ranked_events
WHERE rn = 1
  AND TRY_CAST(event_ts AS TIMESTAMP) IS NOT NULL
  AND CAST(user_id AS BIGINT) IN (SELECT user_id FROM users_clean);

-- 4. Payment timestamp conversion and duplicate gateway transaction handling
CREATE OR REPLACE TABLE payments_clean AS
WITH ranked_payments AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY gateway_txn_id
               ORDER BY payment_id, created_at_utc
           ) AS rn
    FROM stg_payments
)
SELECT
    CAST(payment_id AS BIGINT) AS payment_id,
    TRIM(gateway_txn_id) AS gateway_txn_id,
    CAST(user_id AS BIGINT) AS user_id,
    CAST(created_at_utc AS TIMESTAMP) + INTERVAL '5 hours 30 minutes' AS created_at_ist,
    LOWER(TRIM(plan)) AS plan,
    CAST(amount_inr AS DECIMAL(12,2)) AS amount_inr,
    LOWER(TRIM(status)) AS status,
    CAST(app_version AS VARCHAR) AS app_version
FROM ranked_payments
WHERE rn = 1
  AND TRY_CAST(created_at_utc AS TIMESTAMP) IS NOT NULL
  AND CAST(user_id AS BIGINT) IN (SELECT user_id FROM users_clean);

-- Paywall deduplication: keep the earliest assignment for each repeated user
CREATE OR REPLACE TABLE paywall_clean AS
WITH ranked_paywall AS (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY user_id ORDER BY assigned_at) AS rn
    FROM stg_paywall
)
SELECT
    CAST(user_id AS BIGINT) AS user_id,
    UPPER(TRIM(variant)) AS variant,
    TRY_CAST(assigned_at AS TIMESTAMP) AS assigned_at
FROM ranked_paywall
WHERE rn = 1
  AND TRY_CAST(assigned_at AS TIMESTAMP) IS NOT NULL
  AND CAST(user_id AS BIGINT) IN (SELECT user_id FROM users_clean);

CREATE OR REPLACE TABLE marketing_clean AS
SELECT
    CAST(date AS DATE) AS spend_date,
    LOWER(TRIM(channel)) AS channel,
    TRIM(campaign_id) AS campaign_id,
    CAST(spend_inr AS DECIMAL(12,2)) AS spend_inr,
    CAST(impressions AS BIGINT) AS impressions,
    CAST(clicks AS BIGINT) AS clicks,
    CAST(platform_installs AS BIGINT) AS platform_installs
FROM stg_marketing;

-- 5. Payment status classification and user-level payment aggregation
CREATE OR REPLACE TABLE user_payments AS
SELECT
    u.user_id,
    COUNT(*) FILTER (WHERE p.status IN ('success', 'refunded')) AS successful_attempt_count,
    MAX(CASE WHEN p.status IN ('success', 'refunded') THEN 1 ELSE 0 END) AS is_paid,
    MAX(CASE WHEN p.status = 'refunded' THEN 1 ELSE 0 END) AS has_refund,
    SUM(CASE WHEN p.status IN ('success', 'refunded') THEN p.amount_inr ELSE 0 END) AS gross_revenue,
    SUM(CASE WHEN p.status = 'success' THEN p.amount_inr ELSE 0 END) AS net_revenue,
    MIN(p.created_at_ist) FILTER (WHERE p.status IN ('success', 'refunded')) AS first_paid_at
FROM users_clean u
LEFT JOIN payments_clean p ON p.user_id = u.user_id
GROUP BY u.user_id;

-- Earliest app version seen at a listing/contact/paywall/payment start
CREATE OR REPLACE TABLE user_app_version AS
SELECT u.user_id,
       COALESCE(
           (SELECT app_version FROM events_clean e
            WHERE e.user_id = u.user_id
            ORDER BY e.event_ts LIMIT 1),
           (SELECT app_version FROM payments_clean p
            WHERE p.user_id = u.user_id
            ORDER BY p.created_at_ist LIMIT 1),
           'Unknown'
       ) AS app_version
FROM users_clean u;

-- 6. Weekly signup and conversion analysis (Monday-Sunday)
CREATE OR REPLACE TABLE weekly_conversion AS
WITH weekly AS (
    SELECT
        u.user_id,
        DATE_TRUNC('week', u.signup_at) AS week_start,
        up.is_paid,
        up.net_revenue
    FROM users_clean u
    JOIN user_payments up ON up.user_id = u.user_id
)
SELECT
    week_start,
    COUNT(*) AS signups,
    SUM(is_paid) AS paid_users,
    ROUND(100.0 * SUM(is_paid) / COUNT(*), 2) AS conversion_pct,
    ROUND(SUM(net_revenue), 2) AS net_revenue
FROM weekly
GROUP BY week_start
ORDER BY week_start;

-- Weekly conversion trends by signup acquisition channel
CREATE OR REPLACE TABLE weekly_channel_conversion AS
SELECT
    DATE_TRUNC('week', u.signup_at) AS week_start,
    u.acquisition_channel,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
GROUP BY 1, 2
ORDER BY 1, 2;

-- Weekly conversion trends by device RAM tier
CREATE OR REPLACE TABLE weekly_ram_conversion AS
SELECT
    DATE_TRUNC('week', u.signup_at) AS week_start,
    u.device_ram_tier,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
GROUP BY 1, 2
ORDER BY 1, 2;

-- Weekly conversion trends by earliest observed app version.
-- Unknown is retained to make missing version attribution visible.
CREATE OR REPLACE TABLE weekly_app_conversion AS
SELECT
    DATE_TRUNC('week', u.signup_at) AS week_start,
    uv.app_version,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
JOIN user_app_version uv ON uv.user_id = u.user_id
GROUP BY 1, 2
ORDER BY 1, 2;

-- Symmetric mix/rate decomposition for the early-October week and latest complete week.
CREATE OR REPLACE TABLE conversion_channel_decomposition AS
WITH weekly_segment AS (
    SELECT DATE_TRUNC('week', u.signup_at) AS week_start,
           u.acquisition_channel AS segment,
           COUNT(*) AS signups,
           SUM(up.is_paid) AS paid_users
    FROM users_clean u
    JOIN user_payments up ON up.user_id = u.user_id
    WHERE DATE_TRUNC('week', u.signup_at) IN (
        TIMESTAMP '2026-10-05', TIMESTAMP '2026-11-30'
    )
    GROUP BY 1, 2
),
target_weeks AS (
    SELECT TIMESTAMP '2026-10-05' AS week_start
    UNION ALL SELECT TIMESTAMP '2026-11-30'
),
segments AS (
    SELECT DISTINCT segment FROM weekly_segment
),
expanded AS (
    SELECT w.week_start,
           s.segment,
           COALESCE(a.signups, 0) AS signups,
           COALESCE(a.paid_users, 0) AS paid_users
    FROM target_weeks w
    CROSS JOIN segments s
    LEFT JOIN weekly_segment a
      ON a.week_start = w.week_start AND a.segment = s.segment
),
rates_and_shares AS (
    SELECT *,
           SUM(signups) OVER (PARTITION BY week_start) AS week_signups,
           COALESCE(paid_users::DOUBLE / NULLIF(signups, 0), 0) AS conversion_rate,
           signups::DOUBLE / NULLIF(SUM(signups) OVER (PARTITION BY week_start), 0) AS signup_share
    FROM expanded
),
paired AS (
    SELECT e.segment,
           e.signup_share AS early_share,
           l.signup_share AS late_share,
           e.conversion_rate AS early_rate,
           l.conversion_rate AS late_rate
    FROM rates_and_shares e
    JOIN rates_and_shares l USING (segment)
    WHERE e.week_start = TIMESTAMP '2026-10-05'
      AND l.week_start = TIMESTAMP '2026-11-30'
)
SELECT
    ROUND(100.0 * SUM(early_share * early_rate), 2) AS early_conversion_pct,
    ROUND(100.0 * SUM(late_share * late_rate), 2) AS late_conversion_pct,
    ROUND(100.0 * SUM(late_share * late_rate - early_share * early_rate), 2) AS total_change_pp,
    ROUND(100.0 * SUM((late_share - early_share) * (early_rate + late_rate) / 2), 2) AS mix_effect_pp,
    ROUND(100.0 * SUM((late_rate - early_rate) * (early_share + late_share) / 2), 2) AS within_channel_effect_pp
FROM paired;

-- This version-mix decomposition includes Unknown; its effect is a coverage signal, not release causality.
CREATE OR REPLACE TABLE conversion_app_decomposition AS
WITH weekly_segment AS (
    SELECT DATE_TRUNC('week', u.signup_at) AS week_start,
           uv.app_version AS segment,
           COUNT(*) AS signups,
           SUM(up.is_paid) AS paid_users
    FROM users_clean u
    JOIN user_payments up ON up.user_id = u.user_id
    JOIN user_app_version uv ON uv.user_id = u.user_id
    WHERE DATE_TRUNC('week', u.signup_at) IN (
        TIMESTAMP '2026-10-05', TIMESTAMP '2026-11-30'
    )
    GROUP BY 1, 2
),
target_weeks AS (
    SELECT TIMESTAMP '2026-10-05' AS week_start
    UNION ALL SELECT TIMESTAMP '2026-11-30'
),
segments AS (
    SELECT DISTINCT segment FROM weekly_segment
),
expanded AS (
    SELECT w.week_start,
           s.segment,
           COALESCE(a.signups, 0) AS signups,
           COALESCE(a.paid_users, 0) AS paid_users
    FROM target_weeks w
    CROSS JOIN segments s
    LEFT JOIN weekly_segment a
      ON a.week_start = w.week_start AND a.segment = s.segment
),
rates_and_shares AS (
    SELECT *,
           SUM(signups) OVER (PARTITION BY week_start) AS week_signups,
           COALESCE(paid_users::DOUBLE / NULLIF(signups, 0), 0) AS conversion_rate,
           signups::DOUBLE / NULLIF(SUM(signups) OVER (PARTITION BY week_start), 0) AS signup_share
    FROM expanded
),
paired AS (
    SELECT e.segment,
           e.signup_share AS early_share,
           l.signup_share AS late_share,
           e.conversion_rate AS early_rate,
           l.conversion_rate AS late_rate
    FROM rates_and_shares e
    JOIN rates_and_shares l USING (segment)
    WHERE e.week_start = TIMESTAMP '2026-10-05'
      AND l.week_start = TIMESTAMP '2026-11-30'
)
SELECT
    ROUND(100.0 * SUM(early_share * early_rate), 2) AS early_conversion_pct,
    ROUND(100.0 * SUM(late_share * late_rate), 2) AS late_conversion_pct,
    ROUND(100.0 * SUM(late_share * late_rate - early_share * early_rate), 2) AS total_change_pp,
    ROUND(100.0 * SUM((late_share - early_share) * (early_rate + late_rate) / 2), 2) AS mix_effect_pp,
    ROUND(100.0 * SUM((late_rate - early_rate) * (early_share + late_share) / 2), 2) AS within_version_effect_pp
FROM paired;

-- Weekly conversion trends by signup acquisition channel
CREATE OR REPLACE TABLE weekly_channel_conversion AS
SELECT
    DATE_TRUNC('week', u.signup_at) AS week_start,
    u.acquisition_channel,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
GROUP BY 1, 2
ORDER BY 1, 2;

-- Weekly conversion trends by device RAM tier
CREATE OR REPLACE TABLE weekly_ram_conversion AS
SELECT
    DATE_TRUNC('week', u.signup_at) AS week_start,
    u.device_ram_tier,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
GROUP BY 1, 2
ORDER BY 1, 2;

-- Weekly conversion trends by earliest observed app version.
-- Unknown is retained to make missing version attribution visible.
CREATE OR REPLACE TABLE weekly_app_conversion AS
SELECT
    DATE_TRUNC('week', u.signup_at) AS week_start,
    uv.app_version,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
JOIN user_app_version uv ON uv.user_id = u.user_id
GROUP BY 1, 2
ORDER BY 1, 2;

-- Symmetric (Shapley-style) decomposition of the early-Oct to latest-full-week change.
-- Mix effect changes cohort shares while averaging old/new segment conversion.
-- Within-segment effect changes segment conversion while averaging old/new cohort shares.
CREATE OR REPLACE TABLE conversion_channel_decomposition AS
WITH weekly_segment AS (
    SELECT
        DATE_TRUNC('week', u.signup_at) AS week_start,
        u.acquisition_channel AS segment,
        COUNT(*) AS signups,
        SUM(up.is_paid) AS paid_users
    FROM users_clean u
    JOIN user_payments up ON up.user_id = u.user_id
    WHERE DATE_TRUNC('week', u.signup_at) IN (
        TIMESTAMP '2026-10-05', TIMESTAMP '2026-11-30'
    )
    GROUP BY 1, 2
),
target_weeks AS (
    SELECT TIMESTAMP '2026-10-05' AS week_start
    UNION ALL
    SELECT TIMESTAMP '2026-11-30'
),
segments AS (
    SELECT DISTINCT segment FROM weekly_segment
),
expanded AS (
    SELECT
        w.week_start,
        s.segment,
        COALESCE(a.signups, 0) AS signups,
        COALESCE(a.paid_users, 0) AS paid_users
    FROM target_weeks w
    CROSS JOIN segments s
    LEFT JOIN weekly_segment a
        ON a.week_start = w.week_start AND a.segment = s.segment
),
with_totals AS (
    SELECT *,
           SUM(signups) OVER (PARTITION BY week_start) AS week_signups,
           COALESCE(paid_users::DOUBLE / NULLIF(signups, 0), 0) AS conversion_rate
    FROM expanded
),
shares AS (
    SELECT *,
           signups::DOUBLE / NULLIF(week_signups, 0) AS signup_share
    FROM with_totals
),
paired AS (
    SELECT
        e.segment,
        e.signup_share AS early_share,
        l.signup_share AS late_share,
        e.conversion_rate AS early_rate,
        l.conversion_rate AS late_rate
    FROM shares e
    JOIN shares l ON l.segment = e.segment
    WHERE e.week_start = TIMESTAMP '2026-10-05'
      AND l.week_start = TIMESTAMP '2026-11-30'
)
SELECT
    ROUND(100.0 * SUM(early_share * early_rate), 2) AS early_conversion_pct,
    ROUND(100.0 * SUM(late_share * late_rate), 2) AS late_conversion_pct,
    ROUND(100.0 * SUM(late_share * late_rate - early_share * early_rate), 2) AS total_change_pp,
    ROUND(100.0 * SUM((late_share - early_share) * (early_rate + late_rate) / 2), 2) AS mix_effect_pp,
    ROUND(100.0 * SUM((late_rate - early_rate) * (early_share + late_share) / 2), 2) AS within_channel_effect_pp
FROM paired;

-- Version mix effect includes Unknown (no observed app event/payment version).
-- Its contribution is a data coverage signal and must not be interpreted as a release effect.
CREATE OR REPLACE TABLE conversion_app_decomposition AS
WITH weekly_segment AS (
    SELECT
        DATE_TRUNC('week', u.signup_at) AS week_start,
        uv.app_version AS segment,
        COUNT(*) AS signups,
        SUM(up.is_paid) AS paid_users
    FROM users_clean u
    JOIN user_payments up ON up.user_id = u.user_id
    JOIN user_app_version uv ON uv.user_id = u.user_id
    WHERE DATE_TRUNC('week', u.signup_at) IN (
        TIMESTAMP '2026-10-05', TIMESTAMP '2026-11-30'
    )
    GROUP BY 1, 2
),
target_weeks AS (
    SELECT TIMESTAMP '2026-10-05' AS week_start
    UNION ALL
    SELECT TIMESTAMP '2026-11-30'
),
segments AS (
    SELECT DISTINCT segment FROM weekly_segment
),
expanded AS (
    SELECT
        w.week_start,
        s.segment,
        COALESCE(a.signups, 0) AS signups,
        COALESCE(a.paid_users, 0) AS paid_users
    FROM target_weeks w
    CROSS JOIN segments s
    LEFT JOIN weekly_segment a
        ON a.week_start = w.week_start AND a.segment = s.segment
),
with_totals AS (
    SELECT *,
           SUM(signups) OVER (PARTITION BY week_start) AS week_signups,
           COALESCE(paid_users::DOUBLE / NULLIF(signups, 0), 0) AS conversion_rate
    FROM expanded
),
shares AS (
    SELECT *,
           signups::DOUBLE / NULLIF(week_signups, 0) AS signup_share
    FROM with_totals
),
paired AS (
    SELECT
        e.segment,
        e.signup_share AS early_share,
        l.signup_share AS late_share,
        e.conversion_rate AS early_rate,
        l.conversion_rate AS late_rate
    FROM shares e
    JOIN shares l ON l.segment = e.segment
    WHERE e.week_start = TIMESTAMP '2026-10-05'
      AND l.week_start = TIMESTAMP '2026-11-30'
)
SELECT
    ROUND(100.0 * SUM(early_share * early_rate), 2) AS early_conversion_pct,
    ROUND(100.0 * SUM(late_share * late_rate), 2) AS late_conversion_pct,
    ROUND(100.0 * SUM(late_share * late_rate - early_share * early_rate), 2) AS total_change_pp,
    ROUND(100.0 * SUM((late_share - early_share) * (early_rate + late_rate) / 2), 2) AS mix_effect_pp,
    ROUND(100.0 * SUM((late_rate - early_rate) * (early_share + late_share) / 2), 2) AS within_version_effect_pp
FROM paired;

-- Period comparison for root-cause decomposition
CREATE OR REPLACE TABLE period_channel_conversion AS
SELECT
    CASE WHEN u.signup_at >= TIMESTAMP '2026-10-05'
              AND u.signup_at < TIMESTAMP '2026-10-12'
         THEN 'Early October'
         ELSE 'Late November-December'
    END AS period,
    u.acquisition_channel,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
WHERE (u.signup_at >= TIMESTAMP '2026-10-05' AND u.signup_at < TIMESTAMP '2026-10-12')
   OR (u.signup_at >= TIMESTAMP '2026-11-30')
GROUP BY 1, 2
ORDER BY 1, 2;

CREATE OR REPLACE TABLE period_ram_conversion AS
SELECT
    CASE WHEN u.signup_at >= TIMESTAMP '2026-10-05'
              AND u.signup_at < TIMESTAMP '2026-10-12'
         THEN 'Early October'
         ELSE 'Late November-December'
    END AS period,
    u.device_ram_tier,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
WHERE (u.signup_at >= TIMESTAMP '2026-10-05' AND u.signup_at < TIMESTAMP '2026-10-12')
   OR (u.signup_at >= TIMESTAMP '2026-11-30')
GROUP BY 1, 2
ORDER BY 1, 2;

CREATE OR REPLACE TABLE period_app_conversion AS
SELECT
    CASE WHEN u.signup_at >= TIMESTAMP '2026-10-05'
              AND u.signup_at < TIMESTAMP '2026-10-12'
         THEN 'Early October'
         ELSE 'Late November-December'
    END AS period,
    uv.app_version,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
JOIN user_app_version uv ON uv.user_id = u.user_id
WHERE (u.signup_at >= TIMESTAMP '2026-10-05' AND u.signup_at < TIMESTAMP '2026-10-12')
   OR (u.signup_at >= TIMESTAMP '2026-11-30')
GROUP BY 1, 2
ORDER BY 1, 2;

-- 7. Conversion by acquisition channel
CREATE OR REPLACE TABLE channel_conversion AS
SELECT
    u.acquisition_channel,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct,
    ROUND(SUM(up.net_revenue), 2) AS net_revenue
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
GROUP BY u.acquisition_channel
ORDER BY conversion_pct DESC;

-- 8. Conversion by state
CREATE OR REPLACE TABLE state_conversion AS
SELECT
    u.state,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
GROUP BY u.state
ORDER BY signups DESC;

-- 9. Conversion by device RAM tier
CREATE OR REPLACE TABLE ram_conversion AS
SELECT
    u.device_ram_tier,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
GROUP BY u.device_ram_tier
ORDER BY conversion_pct DESC;

-- 10. Conversion by app version
CREATE OR REPLACE TABLE app_version_conversion AS
SELECT
    uv.app_version,
    COUNT(*) AS signups,
    SUM(up.is_paid) AS paid_users,
    ROUND(100.0 * SUM(up.is_paid) / COUNT(*), 2) AS conversion_pct
FROM users_clean u
JOIN user_payments up ON up.user_id = u.user_id
JOIN user_app_version uv ON uv.user_id = u.user_id
GROUP BY uv.app_version
ORDER BY uv.app_version;

-- 11. Full funnel
CREATE OR REPLACE TABLE funnel AS
SELECT
    'Signups' AS step, 1 AS step_order, COUNT(*) AS users
FROM users_clean
UNION ALL
SELECT 'Listing views', 2, COUNT(DISTINCT user_id)
FROM events_clean WHERE event_name = 'view_listing'
UNION ALL
SELECT 'Seller contacts', 3, COUNT(DISTINCT user_id)
FROM events_clean WHERE event_name = 'contact_seller'
UNION ALL
SELECT 'Paywall views', 4, COUNT(DISTINCT user_id)
FROM events_clean WHERE event_name = 'paywall_view'
UNION ALL
SELECT 'Payment starts', 5, COUNT(DISTINCT user_id)
FROM events_clean WHERE event_name = 'payment_start'
UNION ALL
SELECT 'Successful paid users', 6, SUM(is_paid)
FROM user_payments;

-- 12. Marketing channel analysis
CREATE OR REPLACE TABLE marketing_channel AS
WITH spend AS (
    SELECT channel,
           SUM(spend_inr) AS spend,
           SUM(impressions) AS impressions,
           SUM(clicks) AS clicks,
           SUM(platform_installs) AS platform_installs
    FROM marketing_clean
    GROUP BY channel
    UNION ALL
    SELECT 'organic', 0.00, 0, 0, 0
),
users_by_channel AS (
    SELECT u.acquisition_channel AS channel,
           COUNT(*) AS actual_signups,
           SUM(up.is_paid) AS paid_users,
           SUM(up.net_revenue) AS net_revenue
    FROM users_clean u
    JOIN user_payments up ON up.user_id = u.user_id
    GROUP BY u.acquisition_channel
)
SELECT
    s.channel,
    s.spend,
    s.impressions,
    s.clicks,
    s.platform_installs,
    u.actual_signups,
    ROUND(s.spend / NULLIF(s.platform_installs, 0), 2) AS cost_per_platform_install,
    ROUND(s.spend / NULLIF(u.actual_signups, 0), 2) AS cost_per_actual_signup,
    u.paid_users,
    ROUND(100.0 * u.paid_users / NULLIF(u.actual_signups, 0), 2) AS paid_conversion_pct,
    ROUND(s.spend / NULLIF(u.paid_users, 0), 2) AS customer_acquisition_cost,
    u.net_revenue,
    ROUND(u.net_revenue / NULLIF(u.actual_signups, 0), 2) AS revenue_per_signup,
    ROUND(u.net_revenue / NULLIF(s.spend, 0), 2) AS roas
FROM spend s
LEFT JOIN users_by_channel u ON u.channel = s.channel
ORDER BY roas DESC;

-- Paid-channel ROAS excludes organic revenue to avoid crediting unpaid signups to media.
CREATE OR REPLACE TABLE paid_media_summary AS
SELECT
    SUM(spend) FILTER (WHERE channel <> 'organic') AS paid_media_spend,
    SUM(net_revenue) FILTER (WHERE channel <> 'organic') AS attributed_paid_channel_net_revenue,
    ROUND(
        SUM(net_revenue) FILTER (WHERE channel <> 'organic')
        / NULLIF(SUM(spend) FILTER (WHERE channel <> 'organic'), 0),
        2
    ) AS paid_channel_roas
FROM marketing_channel;

-- 13. Campaign-level performance
CREATE OR REPLACE TABLE campaign_performance AS
WITH spend AS (
    SELECT campaign_id,
           SUM(spend_inr) AS spend,
           SUM(impressions) AS impressions,
           SUM(clicks) AS clicks,
           SUM(platform_installs) AS platform_installs
    FROM marketing_clean
    GROUP BY campaign_id
),
users_by_campaign AS (
    SELECT u.campaign_id,
           COUNT(*) AS actual_signups,
           SUM(up.is_paid) AS paid_users,
           SUM(up.net_revenue) AS net_revenue
    FROM users_clean u
    JOIN user_payments up ON up.user_id = u.user_id
    WHERE u.campaign_id IS NOT NULL
    GROUP BY u.campaign_id
)
SELECT
    s.campaign_id,
    s.spend,
    s.impressions,
    s.clicks,
    s.platform_installs,
    u.actual_signups,
    ROUND(s.spend / NULLIF(u.actual_signups, 0), 2) AS cost_per_signup,
    u.paid_users,
    ROUND(100.0 * u.paid_users / NULLIF(u.actual_signups, 0), 2) AS paid_conversion_pct,
    ROUND(s.spend / NULLIF(u.paid_users, 0), 2) AS cac,
    u.net_revenue,
    ROUND(u.net_revenue / NULLIF(s.spend, 0), 2) AS roas
FROM spend s
LEFT JOIN users_by_campaign u ON u.campaign_id = s.campaign_id
ORDER BY roas DESC;

-- 14. Paywall A/B experiment
CREATE OR REPLACE TABLE paywall_experiment AS
WITH exp AS (
    SELECT
        p.variant,
        p.user_id,
        up.is_paid,
        up.has_refund,
        up.net_revenue
    FROM paywall_clean p
    JOIN user_payments up ON up.user_id = p.user_id
)
SELECT
    variant,
    COUNT(*) AS assigned_users,
    SUM(is_paid) AS paid_users,
    ROUND(100.0 * SUM(is_paid) / COUNT(*), 2) AS conversion_pct,
    ROUND(SUM(net_revenue) / COUNT(*), 2) AS net_revenue_per_assigned,
    ROUND(100.0 * SUM(has_refund) / COUNT(*), 2) AS refund_rate_pct
FROM exp
GROUP BY variant
ORDER BY variant;

CREATE OR REPLACE TABLE paywall_randomization_balance AS
SELECT
    p.variant,
    u.acquisition_channel,
    u.device_ram_tier,
    u.state,
    COUNT(*) AS assigned_users
FROM paywall_clean p
JOIN users_clean u ON u.user_id = p.user_id
GROUP BY p.variant, u.acquisition_channel, u.device_ram_tier, u.state
ORDER BY p.variant, u.acquisition_channel, u.device_ram_tier, u.state;

-- Data quality and reconciliation outputs
CREATE OR REPLACE TABLE executive_summary AS
SELECT
    (SELECT COUNT(*) FROM users_clean) AS total_signups,
    (SELECT SUM(is_paid) FROM user_payments) AS paid_users,
    ROUND(100.0 * (SELECT SUM(is_paid) FROM user_payments) /
          NULLIF((SELECT COUNT(*) FROM users_clean), 0), 2) AS conversion_pct,
    (SELECT ROUND(SUM(net_revenue), 2) FROM user_payments) AS net_revenue,
    (SELECT ROUND(SUM(spend_inr), 2) FROM marketing_clean) AS marketing_spend;

