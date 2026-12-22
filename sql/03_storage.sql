SELECT method,
       pg_table_size(tbl) AS data_bytes,
       pg_indexes_size(tbl) AS index_bytes,
       pg_total_relation_size(tbl) AS total_bytes
FROM (VALUES ('plain', CAST('orders_plain' AS regclass)),
             ('det',   CAST('orders_det' AS regclass)),
             ('rand',  CAST('orders_rand' AS regclass)),
             ('tag',   CAST('orders_tag' AS regclass))) AS tables(method, tbl)
ORDER BY method;
