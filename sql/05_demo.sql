-- Запустите run.cmd --explore. Подключитесь к временной БД в pgAdmin.
-- Выделяйте отдельные запросы и выполняйте их по очереди.
-- Соединение четырёх вариантов по ID служит только для демонстрации.
SELECT p.order_id, p.code,
       left(encode(d.ct, 'hex'), 12) AS deterministic_ct,
       left(encode(r.ct, 'hex'), 12) AS random_ct,
       left(encode(t.ct, 'hex'), 12) AS tagged_ct,
       left(encode(t.tag, 'hex'), 12) AS hmac_token
FROM orders_plain p
JOIN orders_det d USING (order_id)
JOIN orders_rand r USING (order_id)
JOIN orders_tag t USING (order_id)
WHERE p.order_id IN (101, 102, 103)
ORDER BY p.order_id;

-- Два одинаковых кода C042. Эти запросы используют полные значения.
SELECT count(*) FROM orders_det WHERE ct = (SELECT ct FROM orders_det WHERE order_id = 101);
SELECT count(*) FROM orders_rand WHERE ct = (SELECT ct FROM orders_rand WHERE order_id = 101);
SELECT count(*) FROM orders_tag WHERE tag = (SELECT tag FROM orders_tag WHERE order_id = 101);

-- Для повторения в SQL берём образец из строки 102. Приложение вычисляет
-- параметр на клиенте, поэтому в его плане нет вспомогательного подзапроса.
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, code FROM orders_plain WHERE code = 'C017';

EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ct FROM orders_det
WHERE ct = (SELECT ct FROM orders_det WHERE order_id = 102);

EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ct, nonce FROM orders_rand;

EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ct, nonce FROM orders_tag
WHERE tag = (SELECT tag FROM orders_tag WHERE order_id = 102);

-- Группировка по метке раскрывает частоты без расшифрования.
SELECT left(encode(tag, 'hex'), 12) AS token_prefix, count(*) AS orders
FROM orders_tag GROUP BY tag ORDER BY orders DESC LIMIT 10;
