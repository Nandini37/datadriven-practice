WITH customer_spend AS (
    SELECT
        user_id,
        SUM(total_amount) AS total_spend
    FROM transactions
    WHERE transaction_date >= '2026-06-14'
    GROUP BY user_id
),
ranked AS (
    SELECT
        user_id,
        total_spend,
        NTILE(3) OVER (ORDER BY total_spend DESC, user_id ASC) AS bucket
    FROM customer_spend
)
SELECT
    user_id,
    total_spend
FROM ranked
WHERE bucket = 1
ORDER BY total_spend DESC, user_id ASC;
