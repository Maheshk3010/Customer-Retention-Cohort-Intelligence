-- Clean transaction lines (output of src/clean.py). SQLite syntax.
DROP TABLE IF EXISTS transactions;
CREATE TABLE transactions (
    invoice          TEXT    NOT NULL,   -- starts with 'C' for a cancellation
    stock_code       TEXT    NOT NULL,
    description      TEXT,
    quantity         INTEGER NOT NULL,
    invoice_date     TEXT    NOT NULL,   -- 'YYYY-MM-DD HH:MM:SS'
    price            REAL    NOT NULL,
    country          TEXT    NOT NULL,
    is_cancellation  INTEGER NOT NULL,
    month            TEXT    NOT NULL,   -- 'YYYY-MM'
    customer_id      INTEGER NOT NULL,
    line_revenue     REAL    NOT NULL
);
CREATE INDEX ix_tx_customer_month ON transactions (customer_id, month);
