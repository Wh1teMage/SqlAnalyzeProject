-- Наблюдатель группирует только значения из одного столбца без доступа к ключам.
-- Для orders_tag считаем частоты случайного шифротекста и метки раздельно.
WITH groups AS (
    SELECT 'plain' AS field, count(*) AS n FROM orders_plain GROUP BY code
    UNION ALL SELECT 'det', count(*) FROM orders_det GROUP BY ct
    UNION ALL SELECT 'rand', count(*) FROM orders_rand GROUP BY ct
    UNION ALL SELECT 'tag_ct', count(*) FROM orders_tag GROUP BY ct
    UNION ALL SELECT 'tag', count(*) FROM orders_tag GROUP BY tag
)
SELECT field, count(*) AS distinct_values, max(n) AS largest_group,
       coalesce(sum(n) FILTER (WHERE n > 1), 0)::bigint AS rows_in_groups,
       sum(n)::bigint AS total_rows
FROM groups
GROUP BY field ORDER BY field;
