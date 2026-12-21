-- Market data written by the local VNDirect crawler and read by the deployed API.
-- Run this migration against the Neon/Postgres database before enabling MARKET_DATABASE_URL.

CREATE SCHEMA IF NOT EXISTS market_data;

CREATE TABLE IF NOT EXISTS market_data.market_prices_daily (
    ticker      TEXT NOT NULL,
    trade_date  DATE NOT NULL,
    close       DOUBLE PRECISION NOT NULL,
    source      TEXT NOT NULL,
    fetched_at  TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (ticker, trade_date)
);
CREATE INDEX IF NOT EXISTS market_prices_daily_date_idx
    ON market_data.market_prices_daily (trade_date);

CREATE TABLE IF NOT EXISTS market_data.market_prices_weekly (
    ticker      TEXT NOT NULL,
    trade_date  DATE NOT NULL,
    close       DOUBLE PRECISION NOT NULL,
    source      TEXT NOT NULL,
    fetched_at  TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (ticker, trade_date)
);
CREATE INDEX IF NOT EXISTS market_prices_weekly_date_idx
    ON market_data.market_prices_weekly (trade_date);

CREATE TABLE IF NOT EXISTS market_data.market_prices_monthly (
    ticker      TEXT NOT NULL,
    trade_date  DATE NOT NULL,
    close       DOUBLE PRECISION NOT NULL,
    source      TEXT NOT NULL,
    fetched_at  TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (ticker, trade_date)
);
CREATE INDEX IF NOT EXISTS market_prices_monthly_date_idx
    ON market_data.market_prices_monthly (trade_date);

-- Snapshot metadata: latest prices, priceThrough, source info, failures, notes.
-- Fundamentals (80 statement items per ticker) are stored in the normalized tables below.
CREATE TABLE IF NOT EXISTS market_data.market_snapshots (
    id          BIGSERIAL PRIMARY KEY,
    fetched_at  TIMESTAMPTZ NOT NULL,
    provider    TEXT NOT NULL,
    payload     JSONB NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS market_snapshots_fetched_at_idx
    ON market_data.market_snapshots (fetched_at DESC, id DESC);

CREATE TABLE IF NOT EXISTS market_data.financial_statement_periods (
    id            BIGSERIAL PRIMARY KEY,
    ticker        TEXT NOT NULL,
    period        DATE NOT NULL,
    report_date   DATE,
    source        TEXT NOT NULL,
    fetched_at    TIMESTAMPTZ NOT NULL,
    record_count  INTEGER,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (ticker, period)
);
CREATE INDEX IF NOT EXISTS financial_statement_periods_ticker_period_idx
    ON market_data.financial_statement_periods (ticker, period DESC);

CREATE TABLE IF NOT EXISTS market_data.financial_statement_items (
    id         BIGSERIAL PRIMARY KEY,
    period_id  BIGINT NOT NULL REFERENCES market_data.financial_statement_periods(id) ON DELETE CASCADE,
    position   INTEGER NOT NULL,
    item_code  TEXT NOT NULL DEFAULT '',
    label      TEXT NOT NULL,
    value      NUMERIC,
    unit       TEXT,
    raw        JSONB,
    UNIQUE (period_id, item_code, label)
);
CREATE INDEX IF NOT EXISTS financial_statement_items_period_idx
    ON market_data.financial_statement_items (period_id, position);

CREATE TABLE IF NOT EXISTS market_data.sync_runs (
    id                   BIGSERIAL PRIMARY KEY,
    started_at           TIMESTAMPTZ NOT NULL,
    finished_at          TIMESTAMPTZ,
    status               TEXT NOT NULL,
    provider             TEXT,
    fetched_at           TIMESTAMPTZ,
    daily_rows           INTEGER,
    weekly_rows          INTEGER,
    monthly_rows         INTEGER,
    fundamentals         INTEGER,
    error                TEXT,
    blocked_by_provider  BOOLEAN NOT NULL DEFAULT false
);
CREATE INDEX IF NOT EXISTS sync_runs_started_at_idx
    ON market_data.sync_runs (started_at DESC);
