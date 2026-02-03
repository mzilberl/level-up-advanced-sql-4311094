-- PostgreSQL
-- SaaS Metrics Database Schema and Sample Data
-- This script creates tables for tracking MRR (Monthly Recurring Revenue),
-- accounts, users, product usage, and forecasts

-- Step 1: Create Tables
-- ============================================================================

CREATE TABLE accounts (
    account_number VARCHAR(50) PRIMARY KEY,
    segment VARCHAR(50),
    industry VARCHAR(100),
    region VARCHAR(50),
    created_date DATE
);

CREATE TABLE users (
    user_id VARCHAR(50) PRIMARY KEY,
    account_number VARCHAR(50),
    user_type VARCHAR(50),
    region VARCHAR(50),
    created_date DATE
);

CREATE TABLE mrr_by_day_account (
    account_number VARCHAR(50),
    date DATE,
    mrr_exit DECIMAL(10,2),
    mrr_entry DECIMAL(10,2),
    mrr_net DECIMAL(10,2),
    mrr_gross DECIMAL(10,2),
    mrr_churn DECIMAL(10,2),
    PRIMARY KEY (account_number, date)
);

CREATE TABLE mrr_by_day_product_account (
    account_number VARCHAR(50),
    date DATE,
    product_name VARCHAR(100),
    mrr_exit DECIMAL(10,2),
    mrr_entry DECIMAL(10,2),
    mrr_net DECIMAL(10,2),
    mrr_gross DECIMAL(10,2),
    mrr_churn DECIMAL(10,2),
    PRIMARY KEY (account_number, date, product_name)
);

CREATE TABLE product_usage (
    date DATE,
    user_id VARCHAR(50),
    account_number VARCHAR(50),
    product_name VARCHAR(100),
    usage_value DECIMAL(10,2),
    is_addon_flag BOOLEAN,
    PRIMARY KEY (date, user_id, product_name)
);

CREATE TABLE forecast_mrr_monthly (
    month DATE PRIMARY KEY,
    forecast_gross DECIMAL(12,2),
    forecast_churn DECIMAL(12,2),
    forecast_net DECIMAL(12,2)
);

-- Step 2: Insert Accounts (200 accounts)
-- ============================================================================

INSERT INTO accounts (account_number, segment, industry, region, created_date)
SELECT
    'ACC-' || LPAD(n::TEXT, 5, '0') AS account_number,
    CASE
        WHEN n % 3 = 0 THEN 'Enterprise'
        WHEN n % 3 = 1 THEN 'Mid-Market'
        ELSE 'SMB'
    END AS segment,
    CASE
        WHEN n % 5 = 0 THEN 'Technology'
        WHEN n % 5 = 1 THEN 'Healthcare'
        WHEN n % 5 = 2 THEN 'Finance'
        WHEN n % 5 = 3 THEN 'Retail'
        ELSE 'Manufacturing'
    END AS industry,
    CASE
        WHEN n % 4 = 0 THEN 'North America'
        WHEN n % 4 = 1 THEN 'Europe'
        WHEN n % 4 = 2 THEN 'Asia Pacific'
        ELSE 'Latin America'
    END AS region,
    CURRENT_DATE - (n * 5 + 365)::INTEGER AS created_date
FROM GENERATE_SERIES(1, 200) AS n;

-- Step 3: Insert Users (600 users, ~3 per account)
-- ============================================================================

INSERT INTO users (user_id, account_number, user_type, region, created_date)
SELECT
    'USER-' || LPAD(n::TEXT, 6, '0') AS user_id,
    'ACC-' || LPAD((((n - 1) / 3) + 1)::TEXT, 5, '0') AS account_number,
    CASE
        WHEN n % 3 = 0 THEN 'Admin'
        WHEN n % 3 = 1 THEN 'Power User'
        ELSE 'Standard User'
    END AS user_type,
    a.region,
    a.created_date + (n % 30)::INTEGER AS created_date
FROM GENERATE_SERIES(1, 600) AS n
JOIN accounts a ON a.account_number = 'ACC-' || LPAD((((n - 1) / 3) + 1)::TEXT, 5, '0');

-- Step 4: Insert MRR Data (365 days of history)
-- ============================================================================

WITH date_series AS (
    SELECT date_val::DATE AS date
    FROM GENERATE_SERIES(
        CURRENT_DATE - INTERVAL '365 days',
        CURRENT_DATE - INTERVAL '1 day',
        '1 day'::INTERVAL
    ) AS date_val
),
account_lifecycle AS (
    SELECT
        a.account_number,
        a.created_date,
        -- 20% of accounts will churn
        CASE
            WHEN (ASCII(SUBSTRING(a.account_number FROM 5 FOR 1)) % 5) = 0
            THEN a.created_date + ((ASCII(SUBSTRING(a.account_number FROM 6 FOR 1)) % 180) + 60)::INTEGER
            ELSE NULL
        END AS churn_date,
        -- Base MRR varies by segment
        CASE
            WHEN a.segment = 'Enterprise' THEN 5000 + ((ASCII(SUBSTRING(a.account_number FROM 7 FOR 1)) % 100) * 100)
            WHEN a.segment = 'Mid-Market' THEN 1000 + ((ASCII(SUBSTRING(a.account_number FROM 7 FOR 1)) % 40) * 100)
            ELSE 200 + ((ASCII(SUBSTRING(a.account_number FROM 7 FOR 1)) % 8) * 100)
        END AS base_mrr
    FROM accounts a
)
INSERT INTO mrr_by_day_account (account_number, date, mrr_exit, mrr_entry, mrr_net, mrr_gross, mrr_churn)
SELECT
    al.account_number,
    ds.date,
    -- mrr_exit: Only on churn date
    CASE
        WHEN ds.date = al.churn_date THEN al.base_mrr
        ELSE 0
    END AS mrr_exit,
    -- mrr_entry: On first day and occasional expansions
    CASE
        WHEN ds.date = al.created_date THEN al.base_mrr
        WHEN ds.date > al.created_date
             AND (ds.date - al.created_date) % 90 = 0
             AND (al.churn_date IS NULL OR ds.date < al.churn_date)
        THEN al.base_mrr * 0.25
        ELSE 0
    END AS mrr_entry,
    -- mrr_net: Sum of movements
    CASE
        WHEN ds.date = al.created_date THEN al.base_mrr
        WHEN ds.date = al.churn_date THEN -al.base_mrr
        WHEN ds.date > al.created_date
             AND (ds.date - al.created_date) % 90 = 0
             AND (al.churn_date IS NULL OR ds.date < al.churn_date)
        THEN al.base_mrr * 0.25
        WHEN ds.date > al.created_date
             AND (ds.date - al.created_date) % 120 = 0
             AND (al.churn_date IS NULL OR ds.date < al.churn_date)
        THEN -al.base_mrr * 0.15
        ELSE 0
    END AS mrr_net,
    -- mrr_gross: Active if between created and churn
    CASE
        WHEN ds.date >= al.created_date
        AND (al.churn_date IS NULL OR ds.date < al.churn_date)
        THEN al.base_mrr + (
            -- Add any expansions that happened
            SELECT COALESCE(SUM(
                CASE
                    WHEN expansion_date <= ds.date THEN al.base_mrr * 0.25
                    ELSE 0
                END
            ), 0)
            FROM GENERATE_SERIES(1, 4) AS exp_num
            CROSS JOIN LATERAL (
                SELECT al.created_date + (exp_num * 90)::INTEGER AS expansion_date
            ) expansions
            WHERE expansion_date >= al.created_date
              AND (al.churn_date IS NULL OR expansion_date < al.churn_date)
        )
        ELSE 0
    END AS mrr_gross,
    -- mrr_churn
    CASE
        WHEN ds.date = al.churn_date THEN al.base_mrr
        WHEN ds.date > al.created_date
             AND (ds.date - al.created_date) % 120 = 0
             AND (al.churn_date IS NULL OR ds.date < al.churn_date)
        THEN al.base_mrr * 0.15
        ELSE 0
    END AS mrr_churn
FROM date_series ds
CROSS JOIN account_lifecycle al
WHERE ds.date >= al.created_date - INTERVAL '10 days'
ORDER BY al.account_number, ds.date;

-- Step 5: Insert Product-Level MRR (6 products)
-- ============================================================================

WITH products AS (
    SELECT product_name FROM (VALUES
        ('Platform Core'),
        ('Analytics Pro'),
        ('Collaboration Suite'),
        ('Security Add-on'),
        ('API Access'),
        ('Custom Integration')
    ) AS p(product_name)
),
date_series AS (
    SELECT date_val::DATE AS date
    FROM GENERATE_SERIES(
        CURRENT_DATE - INTERVAL '365 days',
        CURRENT_DATE - INTERVAL '1 day',
        '1 day'::INTERVAL
    ) AS date_val
),
account_products AS (
    SELECT
        a.account_number,
        p.product_name,
        a.created_date + ((ASCII(SUBSTRING(a.account_number FROM 8 FOR 1)) + ASCII(SUBSTRING(p.product_name FROM 1 FOR 1))) % 30)::INTEGER AS product_start_date,
        CASE
            WHEN (ASCII(SUBSTRING(a.account_number FROM 5 FOR 1)) + ASCII(SUBSTRING(p.product_name FROM 1 FOR 1))) % 10 = 0
            THEN a.created_date + ((ASCII(SUBSTRING(a.account_number FROM 6 FOR 1)) % 150) + 60)::INTEGER
            ELSE NULL
        END AS product_churn_date,
        CASE
            WHEN a.segment = 'Enterprise' THEN 800 + ((ASCII(SUBSTRING(p.product_name FROM 2 FOR 1)) % 30) * 100)
            WHEN a.segment = 'Mid-Market' THEN 250 + ((ASCII(SUBSTRING(p.product_name FROM 2 FOR 1)) % 15) * 50)
            ELSE 40 + ((ASCII(SUBSTRING(p.product_name FROM 2 FOR 1)) % 5) * 20)
        END AS product_base_mrr
    FROM accounts a
    CROSS JOIN products p
    WHERE (ASCII(SUBSTRING(a.account_number FROM 7 FOR 1)) + ASCII(SUBSTRING(p.product_name FROM 1 FOR 1))) % 3 != 0
)
INSERT INTO mrr_by_day_product_account (account_number, date, product_name, mrr_exit, mrr_entry, mrr_net, mrr_gross, mrr_churn)
SELECT
    ap.account_number,
    ds.date,
    ap.product_name,
    CASE WHEN ds.date = ap.product_churn_date THEN ap.product_base_mrr ELSE 0 END AS mrr_exit,
    CASE WHEN ds.date = ap.product_start_date THEN ap.product_base_mrr ELSE 0 END AS mrr_entry,
    CASE
        WHEN ds.date = ap.product_start_date THEN ap.product_base_mrr
        WHEN ds.date = ap.product_churn_date THEN -ap.product_base_mrr
        ELSE 0
    END AS mrr_net,
    CASE
        WHEN ds.date >= ap.product_start_date
        AND (ap.product_churn_date IS NULL OR ds.date < ap.product_churn_date)
        THEN ap.product_base_mrr
        ELSE 0
    END AS mrr_gross,
    CASE WHEN ds.date = ap.product_churn_date THEN ap.product_base_mrr ELSE 0 END AS mrr_churn
FROM date_series ds
CROSS JOIN account_products ap
WHERE ds.date >= ap.product_start_date - INTERVAL '5 days'
ORDER BY ap.account_number, ds.date, ap.product_name;

-- Step 6: Insert Product Usage (Last 180 days)
-- ============================================================================

WITH date_series AS (
    SELECT date_val::DATE AS date
    FROM GENERATE_SERIES(
        CURRENT_DATE - INTERVAL '180 days',
        CURRENT_DATE - INTERVAL '1 day',
        '1 day'::INTERVAL
    ) AS date_val
),
user_products AS (
    SELECT DISTINCT
        u.user_id,
        u.account_number,
        mp.product_name,
        u.created_date,
        mp.product_name IN ('Security Add-on', 'API Access', 'Custom Integration') AS is_addon
    FROM users u
    JOIN mrr_by_day_product_account mp
        ON u.account_number = mp.account_number
    WHERE mp.mrr_gross > 0
        AND (ASCII(SUBSTRING(u.user_id FROM 6 FOR 1)) + ASCII(SUBSTRING(mp.product_name FROM 1 FOR 1))) % 3 != 0
)
INSERT INTO product_usage (date, user_id, account_number, product_name, usage_value, is_addon_flag)
SELECT
    ds.date,
    up.user_id,
    up.account_number,
    up.product_name,
    -- Usage varies by day of week and has randomness
    CASE
        WHEN EXTRACT(DOW FROM ds.date) IN (0, 6) THEN
            8 + ((ASCII(SUBSTRING(up.user_id FROM 7 FOR 1)) + EXTRACT(DAY FROM ds.date)::INTEGER) % 25)
        ELSE
            35 + ((ASCII(SUBSTRING(up.user_id FROM 8 FOR 1)) + EXTRACT(DAY FROM ds.date)::INTEGER) % 120)
    END AS usage_value,
    up.is_addon AS is_addon_flag
FROM date_series ds
CROSS JOIN user_products up
WHERE ds.date >= up.created_date
    -- Users don't use product every day
    AND (ASCII(SUBSTRING(up.user_id FROM 9 FOR 1)) + EXTRACT(DAY FROM ds.date)::INTEGER) % 4 != 0
ORDER BY ds.date, up.user_id, up.product_name;

-- Step 7: Insert Forecast Data (Next 12 months)
-- ============================================================================

INSERT INTO forecast_mrr_monthly (month, forecast_gross, forecast_churn, forecast_net)
SELECT
    (DATE_TRUNC('month', CURRENT_DATE) + (n || ' months')::INTERVAL)::DATE AS month,
    650000 + (n * 52000) + ((n * 123) % 95000) AS forecast_gross,
    55000 + (n * 2200) + ((n * 456) % 8500) AS forecast_churn,
    595000 + (n * 49800) + ((n * 789) % 86500) AS forecast_net
FROM GENERATE_SERIES(1, 12) AS n;
