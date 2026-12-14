CREATE TABLE IF NOT EXISTS ingestion_batches (
 batch_id TEXT PRIMARY KEY,
 source_name TEXT NOT NULL,
 row_count INTEGER NOT NULL,
 total_minor BIGINT NOT NULL,
 loaded_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS orders (
 order_id TEXT PRIMARY KEY,
 order_date DATE NOT NULL,
 amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
 batch_id TEXT NOT NULL REFERENCES ingestion_batches(batch_id)
);
