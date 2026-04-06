-- Demo schema: customers, products, orders, order_items

PRAGMA foreign_keys = ON;

CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    country TEXT NOT NULL
);

CREATE TABLE products (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    category TEXT NOT NULL,
    unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents >= 0)
);

CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers (id),
    ordered_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'paid', 'shipped', 'cancelled'))
);

CREATE TABLE order_items (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders (id),
    product_id INTEGER NOT NULL REFERENCES products (id),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_cents INTEGER NOT NULL CHECK (unit_price_cents >= 0)
);

INSERT INTO customers (id, name, email, country) VALUES
    (1, 'Ada Lovelace', 'ada@example.com', 'UK'),
    (2, 'Alan Turing', 'alan@example.com', 'UK'),
    (3, 'Grace Hopper', 'grace@example.com', 'US');

INSERT INTO products (id, name, category, unit_price_cents) VALUES
    (1, 'Notebook', 'stationery', 499),
    (2, 'Mechanical Keyboard', 'electronics', 12999),
    (3, 'USB-C Cable', 'electronics', 799);

INSERT INTO orders (id, customer_id, ordered_at, status) VALUES
    (1, 1, '2025-12-01T10:00:00', 'paid'),
    (2, 2, '2025-11-28T15:30:00', 'shipped'),
    (3, 3, '2025-12-03T09:15:00', 'pending');

INSERT INTO order_items (id, order_id, product_id, quantity, unit_price_cents) VALUES
    (1, 1, 1, 2, 499),
    (2, 1, 3, 1, 799),
    (3, 2, 2, 1, 12999),
    (4, 3, 3, 3, 799);
