SELECT
  p.category,
  count(distinct t.product_id) AS products_sold,
  SUM(t.total_amount) as total_revenue
FROM transactions AS t
LEFT JOIN products AS p
  ON t.product_id = p.product_id
WHERE p.in_stock = '1'
GROUP BY p.category
ORDER BY SUM(t.total_amount) desc
