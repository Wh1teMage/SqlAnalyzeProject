CREATE TABLE orders_plain (
    order_id int PRIMARY KEY,
    code text NOT NULL
);

CREATE TABLE orders_det (
    order_id int PRIMARY KEY,
    cyphered_code bytea NOT NULL
);

CREATE TABLE orders_rand (
    order_id int PRIMARY KEY,
    cyphered_code bytea NOT NULL,
    rand_key bytea NOT NULL CHECK (octet_length(rand_key) = 16)
);

CREATE TABLE orders_tag (
    order_id int PRIMARY KEY,
    cyphered_code bytea NOT NULL,
    rand_key bytea NOT NULL CHECK (octet_length(rand_key) = 16),
    tag bytea NOT NULL CHECK (octet_length(tag) = 32)
);

CREATE INDEX plain_by_code ON orders_plain USING btree (code);
CREATE INDEX det_by_ct ON orders_det USING btree (cyphered_code);
CREATE INDEX tagged_by_hmac ON orders_tag USING btree (tag);
