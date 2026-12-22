# Демонстрация в pgAdmin

Запустите `run.cmd --quick --explore` и подключитесь к временной базе по [инструкции](../README.md). В Query Tool выполняйте запросы по одному.

## Сравнение заказов 101, 102 и 103

```sql
SELECT plain.order_id, plain.code,
       LEFT(ENCODE(det.cyphered_code, 'hex'), 12) AS deterministic_ct,
       LEFT(ENCODE(rand.cyphered_code, 'hex'), 12) AS random_ct,
       LEFT(ENCODE(tag.cyphered_code, 'hex'), 12) AS tagged_ct,
       LEFT(ENCODE(tag.tag, 'hex'), 12) AS hmac_token
FROM orders_plain plain
JOIN orders_det det USING (order_id)
JOIN orders_rand rand USING (order_id)
JOIN orders_tag tag USING (order_id)
WHERE plain.order_id IN (101, 102, 103)
ORDER BY plain.order_id;
```

## Число совпадений с заказом 101

```sql
SELECT COUNT(cyphered_code) FROM orders_det
WHERE cyphered_code = (SELECT cyphered_code FROM orders_det
WHERE order_id = 101);

SELECT COUNT(cyphered_code) FROM orders_rand
WHERE cyphered_code = (SELECT cyphered_code FROM orders_rand
WHERE order_id = 101);

SELECT COUNT(tag) FROM orders_tag
WHERE tag = (SELECT tag FROM orders_tag
WHERE order_id = 101);
```

## Планы поиска

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, code FROM orders_plain WHERE code = 'C017';

EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, cyphered_code FROM orders_det
WHERE cyphered_code = (SELECT cyphered_code FROM orders_det WHERE order_id = 102);

EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, cyphered_code, rand_key FROM orders_rand;

EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, cyphered_code, rand_key FROM orders_tag
WHERE tag = (SELECT tag FROM orders_tag WHERE order_id = 102);
```

## Самые частые метки

```sql
SELECT LEFT(ENCODE(tag, 'hex'), 12) AS token_prefix, COUNT(tag) AS orders
FROM orders_tag GROUP BY tag ORDER BY orders DESC LIMIT 10;
```
