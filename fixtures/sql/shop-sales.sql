WITH recent AS (
  SELECT o.id, o.customer_id, o.coupon_id, o.ordered_at FROM orders o WHERE o.ordered_at >= DATE '2026-01-01' AND o.status = 'paid'
), sales AS (
  SELECT oi.order_id, p.category_id, SUM(oi.qty * oi.price) AS amount
  FROM order_items oi JOIN products p ON p.id = oi.product_id GROUP BY oi.order_id, p.category_id
)
SELECT c.name, g.name AS grade, cat.name AS category, SUM(s.amount) AS total
FROM recent r
JOIN customers c ON c.id = r.customer_id AND c.active
LEFT JOIN grades g ON g.id = c.grade_id
JOIN sales s ON s.order_id = r.id
JOIN categories cat ON cat.id = s.category_id
LEFT JOIN coupons cp ON cp.id = r.coupon_id AND cp.expires_at > r.ordered_at
WHERE NOT EXISTS (SELECT 1 FROM refunds f WHERE f.order_id = r.id) AND c.country IN ('KR','JP')
GROUP BY c.name, g.name, cat.name HAVING SUM(s.amount) > 1000 ORDER BY total DESC;
