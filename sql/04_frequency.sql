WITH groups AS (
    SELECT 'plain' AS field, COUNT(order_id) AS n FROM orders_plain GROUP BY code
    UNION ALL
    SELECT 'det', COUNT(order_id) FROM orders_det GROUP BY cyphered_code
    UNION ALL
    SELECT 'rand', COUNT(order_id) FROM orders_rand GROUP BY cyphered_code
    UNION ALL
    SELECT 'tag_ct', COUNT(order_id) FROM orders_tag GROUP BY cyphered_code
    UNION ALL
    SELECT 'tag', COUNT(order_id) FROM orders_tag GROUP BY tag
)
SELECT field,
       COUNT(n) AS distinct_values,
       MAX(n) AS largest_group,
       CAST(SUM(CASE WHEN n > 1 THEN n ELSE 0 END) AS int) AS rows_in_groups,
       CAST(SUM(n) AS int) AS total_rows
FROM groups
GROUP BY field
ORDER BY field;
