-- Все варианты получают одинаковые order_id. Открытая таблица только для контроля.
CREATE TABLE orders_plain (
    order_id bigint PRIMARY KEY,
    code text COLLATE "C" NOT NULL
);
CREATE TABLE orders_det (
    order_id bigint PRIMARY KEY,
    ct bytea NOT NULL
);
CREATE TABLE orders_rand (
    order_id bigint PRIMARY KEY,
    ct bytea NOT NULL,
    nonce bytea NOT NULL CHECK (octet_length(nonce) = 16)
);
CREATE TABLE orders_tag (
    order_id bigint PRIMARY KEY,
    ct bytea NOT NULL,
    nonce bytea NOT NULL CHECK (octet_length(nonce) = 16),
    tag bytea NOT NULL CHECK (octet_length(tag) = 32)
);

-- Для каждой таблицы индекс существует до COPY. По случайному шифротексту
-- нельзя искать исходный код через равенство, поэтому такого индекса нет.
CREATE INDEX plain_by_code ON orders_plain USING btree (code);
CREATE INDEX det_by_ct ON orders_det USING btree (ct);
CREATE INDEX tagged_by_hmac ON orders_tag USING btree (tag);
