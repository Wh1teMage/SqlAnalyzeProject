-- Данные включают TOAST и служебные страницы. Индексы включают первичный ключ.
SELECT method, pg_table_size(tbl) AS data_bytes, pg_indexes_size(tbl) AS index_bytes,
       pg_total_relation_size(tbl) AS total_bytes
FROM (VALUES ('plain', 'orders_plain'::regclass),
             ('det',   'orders_det'::regclass),
             ('rand',  'orders_rand'::regclass),
             ('tag',   'orders_tag'::regclass)) AS tables(method, tbl)
ORDER BY method;
