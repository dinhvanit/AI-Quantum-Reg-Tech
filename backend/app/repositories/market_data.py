"""Postgres/Neon storage for market prices and latest financial statements.

The local crawler calls ``save_snapshot``; the deployed API calls the read functions.
The module is intentionally optional: when neither ``MARKET_DATABASE_URL`` nor
``DATABASE_URL`` is set, callers fall back to the existing CSV/JSON files. Imports of
psycopg are lazy so unit tests and file-only local setups do not need the driver installed.
"""

from __future__ import annotations

import logging
import re
import threading
from contextlib import contextmanager
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable, Iterator

from app.core.config import MARKET_DATABASE_URL, MARKET_DB_SCHEMA, ROOT

logger = logging.getLogger(__name__)

SCHEMA_FILE = ROOT / "database" / "migrations" / "002_market_data.sql"
SCHEMA = MARKET_DB_SCHEMA
_PRICE_TABLES = {
    "daily": f"{SCHEMA}.market_prices_daily",
    "weekly": f"{SCHEMA}.market_prices_weekly",
    "monthly": f"{SCHEMA}.market_prices_monthly",
}

_pool: Any = None
_pool_lock = threading.Lock()
_schema_ready = False
_schema_lock = threading.Lock()


def enabled() -> bool:
    return bool(MARKET_DATABASE_URL)


def _get_pool():
    global _pool
    if not enabled():
        raise RuntimeError("DATABASE_URL (or MARKET_DATABASE_URL) is not configured.")
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                from psycopg.rows import dict_row
                from psycopg_pool import ConnectionPool

                _pool = ConnectionPool(
                    MARKET_DATABASE_URL,
                    min_size=0,
                    max_size=4,
                    timeout=15,
                    kwargs={"row_factory": dict_row, "connect_timeout": 10},
                )
    return _pool


def close_pool() -> None:
    global _pool
    with _pool_lock:
        if _pool is not None:
            _pool.close()
            _pool = None


@contextmanager
def _connection():
    pool = _get_pool()
    with pool.connection() as conn:
        yield conn


def ensure_schema() -> None:
    """Create the market_data schema/tables (idempotent). Used by the local crawler/import CLI."""
    global _schema_ready
    if _schema_ready:
        return
    if not SCHEMA_FILE.exists():
        raise RuntimeError(f"Market DB migration file is missing: {SCHEMA_FILE}")
    sql = SCHEMA_FILE.read_text(encoding="utf-8")
    if SCHEMA != "market_data":
        sql = sql.replace("market_data", SCHEMA)
    with _schema_lock:
        if not _schema_ready:
            with _connection() as conn:
                conn.execute(sql)
                conn.commit()
            _schema_ready = True


def _jsonb(value: Any):
    from psycopg.types.json import Jsonb

    return Jsonb(value)


def _parse_timestamp(value: Any) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str) and value.strip():
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    return datetime.now(timezone.utc)


def _parse_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text[:10])
    except ValueError:
        match = re.fullmatch(r"(\d{4})-?Q([1-4])", text, flags=re.IGNORECASE)
        if match:
            year, quarter = int(match.group(1)), int(match.group(2))
            return date(year, quarter * 3, 1)
        return None


def _as_number(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float, Decimal)):
        return float(value)
    if isinstance(value, str):
        cleaned = value.strip().replace(",", "")
        if not cleaned:
            return None
        try:
            return float(cleaned)
        except ValueError:
            return None
    return None


def _source_for(ticker: str, price_sources: dict[str, Any], default: str) -> str:
    value = price_sources.get(ticker) or price_sources.get(ticker.upper()) or default
    return str(value or default)


def _iter_wide_rows(rows: Any) -> Iterator[tuple[str, date, float]]:
    """Yield (ticker, trade_date, close) from wide rows keyed by date + ticker columns."""
    values: Iterable[Any]
    if isinstance(rows, dict):
        values = rows.values()
    else:
        values = rows
    for row in values:
        if not isinstance(row, dict):
            continue
        day = _parse_date(row.get("date"))
        if day is None:
            continue
        for key, raw in row.items():
            if key == "date" or raw is None or raw == "":
                continue
            close = _as_number(raw)
            if close is None or close <= 0:
                continue
            ticker = str(key).strip().upper()
            if ticker:
                yield ticker, day, close


def _copy_prices(
    cur,
    table: str,
    rows: Any,
    price_sources: dict[str, Any],
    default_source: str,
    fetched_at: datetime,
    *,
    replace: bool,
) -> int:
    temp_name = f"_tmp_{table.rsplit('.', 1)[-1]}"
    cur.execute(
        f"CREATE TEMP TABLE {temp_name} ("
        "ticker TEXT NOT NULL, trade_date DATE NOT NULL, close DOUBLE PRECISION NOT NULL, "
        "source TEXT NOT NULL, fetched_at TIMESTAMPTZ NOT NULL"
        ") ON COMMIT DROP"
    )
    count = 0
    seen_tickers: set[str] = set()
    with cur.copy(f"COPY {temp_name} (ticker, trade_date, close, source, fetched_at) FROM STDIN") as copy:
        for ticker, day, close in _iter_wide_rows(rows):
            source = _source_for(ticker, price_sources, default_source)
            copy.write_row((ticker, day, close, source, fetched_at))
            seen_tickers.add(ticker)
            count += 1
    if count == 0:
        return 0
    if replace and seen_tickers:
        cur.execute(f"DELETE FROM {table} WHERE ticker = ANY(%s)", (sorted(seen_tickers),))
    cur.execute(
        f"INSERT INTO {table} (ticker, trade_date, close, source, fetched_at) "
        f"SELECT ticker, trade_date, close, source, fetched_at FROM {temp_name} "
        "ON CONFLICT (ticker, trade_date) DO UPDATE SET "
        "close = EXCLUDED.close, source = EXCLUDED.source, fetched_at = EXCLUDED.fetched_at"
    )
    return count


def _save_fundamentals(
    cur,
    fundamentals: dict[str, Any],
    default_source: str,
    fetched_at: datetime,
) -> int:
    stored = 0
    for raw_ticker, data in (fundamentals or {}).items():
        if not isinstance(data, dict):
            continue
        ticker = str(raw_ticker).strip().upper()
        period = _parse_date(data.get("period"))
        if not ticker or period is None:
            continue
        report_date = _parse_date(data.get("reportDate"))
        source = str(data.get("source") or default_source)
        cur.execute(
            f"""
            INSERT INTO {SCHEMA}.financial_statement_periods
                (ticker, period, report_date, source, fetched_at, record_count)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (ticker, period) DO UPDATE SET
                report_date = EXCLUDED.report_date,
                source = EXCLUDED.source,
                fetched_at = EXCLUDED.fetched_at,
                record_count = EXCLUDED.record_count,
                updated_at = now()
            RETURNING id
            """,
            (ticker, period, report_date, source, fetched_at, data.get("recordCount")),
        )
        row = cur.fetchone()
        period_id = row["id"] if isinstance(row, dict) else row[0]
        cur.execute(f"DELETE FROM {SCHEMA}.financial_statement_items WHERE period_id = %s", (period_id,))
        item_rows = []
        items = data.get("items") or []
        if isinstance(items, list):
            for position, item in enumerate(items):
                if not isinstance(item, dict):
                    continue
                code = str(item.get("code") or "").strip()
                label = str(item.get("label") or "Chỉ tiêu chưa có tên")
                value = _as_number(item.get("value"))
                unit = item.get("unit")
                item_rows.append((
                    period_id,
                    position,
                    code,
                    label,
                    value,
                    str(unit) if unit not in (None, "") else None,
                    _jsonb(item),
                ))
        if item_rows:
            cur.executemany(
                f"""
                INSERT INTO {SCHEMA}.financial_statement_items
                    (period_id, position, item_code, label, value, unit, raw)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (period_id, item_code, label) DO UPDATE SET
                    position = EXCLUDED.position, value = EXCLUDED.value,
                    unit = EXCLUDED.unit, raw = EXCLUDED.raw
                """,
                item_rows,
            )
        stored += 1
    return stored


def record_failure(error: str, provider: str | None = None) -> None:
    """Best-effort audit row for a failed local sync (does not raise)."""
    if not enabled():
        return
    started_at = datetime.now(timezone.utc)
    try:
        with _connection() as conn:
            conn.execute(
                f"""
                INSERT INTO {SCHEMA}.sync_runs
                    (started_at, finished_at, status, provider, error, blocked_by_provider)
                VALUES (%s, now(), 'failed', %s, %s, %s)
                """,
                (started_at, provider, error[:1000], "403" in error or "blockedByProvider" in error),
            )
            conn.commit()
    except Exception:  # pragma: no cover - best-effort audit logging
        logger.exception("Could not record failed market_data sync run")


def save_snapshot(
    snapshot: dict[str, Any],
    daily_rows: Any,
    weekly_rows: Any,
    monthly_rows: Any,
    *,
    create_schema: bool = True,
) -> bool:
    """Persist prices, snapshot metadata and normalized statement items in one transaction."""
    if not enabled():
        return False
    if create_schema:
        ensure_schema()
    started_at = datetime.now(timezone.utc)
    fetched_at = _parse_timestamp(snapshot.get("fetchedAt"))
    provider = str(snapshot.get("provider") or "VNDirect Finfo API")
    price_sources = snapshot.get("priceSources") or {}
    if not isinstance(price_sources, dict):
        price_sources = {}
    metadata = {key: value for key, value in snapshot.items() if key != "fundamentals"}
    failures = snapshot.get("fundamentalFailures") or []
    status = "partial" if failures else "success"
    try:
        with _connection() as conn:
            with conn.transaction():
                cur = conn.cursor()
                daily_count = _copy_prices(cur, _PRICE_TABLES["daily"], daily_rows, price_sources, provider, fetched_at, replace=False)
                weekly_count = _copy_prices(cur, _PRICE_TABLES["weekly"], weekly_rows, price_sources, provider, fetched_at, replace=True)
                monthly_count = _copy_prices(cur, _PRICE_TABLES["monthly"], monthly_rows, price_sources, provider, fetched_at, replace=True)
                cur.execute(
                    f"""
                    INSERT INTO {SCHEMA}.market_snapshots (fetched_at, provider, payload)
                    VALUES (%s, %s, %s)
                    """,
                    (fetched_at, provider, _jsonb(metadata)),
                )
                fundamentals_count = _save_fundamentals(cur, snapshot.get("fundamentals") or {}, provider, fetched_at)
                cur.execute(
                    f"""
                    INSERT INTO {SCHEMA}.sync_runs
                        (started_at, finished_at, status, provider, fetched_at,
                         daily_rows, weekly_rows, monthly_rows, fundamentals)
                    VALUES (%s, now(), %s, %s, %s, %s, %s, %s, %s)
                    """,
                    (started_at, status, provider, fetched_at, daily_count, weekly_count, monthly_count, fundamentals_count),
                )
        return True
    except Exception as exc:
        record_failure(str(exc), provider)
        raise


def _item_value(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, Decimal):
        return float(value)
    return _as_number(value)


def load_latest_snapshot() -> dict[str, Any] | None:
    """Return the latest snapshot metadata with fundamentals reconstructed from normalized rows."""
    with _connection() as conn:
        cur = conn.cursor()
        cur.execute(
            f"SELECT payload FROM {SCHEMA}.market_snapshots ORDER BY fetched_at DESC, id DESC LIMIT 1"
        )
        row = cur.fetchone()
        if not row:
            return None
        payload = row["payload"] if isinstance(row, dict) else row[0]
        if not isinstance(payload, dict):
            return None
        cur.execute(
            f"""
            SELECT p.id, p.ticker, p.period, p.report_date, p.record_count
            FROM {SCHEMA}.financial_statement_periods p
            JOIN (
                SELECT ticker, MAX(period) AS period
                FROM {SCHEMA}.financial_statement_periods
                GROUP BY ticker
            ) latest ON latest.ticker = p.ticker AND latest.period = p.period
            ORDER BY p.ticker
            """
        )
        periods = cur.fetchall() or []
        items_by_period: dict[int, list[dict[str, Any]]] = {}
        period_ids = [entry["id"] for entry in periods]
        if period_ids:
            cur.execute(
                f"""
                SELECT period_id, item_code, label, value, unit
                FROM {SCHEMA}.financial_statement_items
                WHERE period_id = ANY(%s)
                ORDER BY period_id, position
                """,
                (period_ids,),
            )
            for item in cur.fetchall() or []:
                items_by_period.setdefault(item["period_id"], []).append({
                    "code": item["item_code"] or None,
                    "label": item["label"],
                    "value": _item_value(item["value"]),
                    "unit": item["unit"],
                })
        fundamentals: dict[str, Any] = {}
        for entry in periods:
            fundamentals[entry["ticker"]] = {
                "period": entry["period"].isoformat() if entry["period"] else None,
                "reportDate": entry["report_date"].isoformat() if entry["report_date"] else None,
                "items": items_by_period.get(entry["id"], []),
                "recordCount": entry["record_count"],
            }
        result = dict(payload)
        result["fundamentals"] = fundamentals
        return result


def load_daily_prices(symbols: list[str], start_date: date, end_date: date) -> list[dict[str, Any]]:
    normalized = list(dict.fromkeys(str(symbol).strip().upper() for symbol in symbols if str(symbol).strip()))
    if not normalized:
        return []
    with _connection() as conn:
        cur = conn.cursor()
        cur.execute(
            f"""
            SELECT trade_date, ticker, close
            FROM {_PRICE_TABLES['daily']}
            WHERE ticker = ANY(%s) AND trade_date >= %s AND trade_date <= %s
            ORDER BY trade_date, ticker
            """,
            (normalized, start_date, end_date),
        )
        records = cur.fetchall() or []
    by_date: dict[str, dict[str, Any]] = {}
    for record in records:
        day = record["trade_date"]
        key = day.isoformat() if isinstance(day, date) else str(day)[:10]
        if key not in by_date:
            by_date[key] = {"date": key, "prices": dict.fromkeys(normalized)}
        by_date[key]["prices"][record["ticker"]] = float(record["close"])
    return [by_date[key] for key in sorted(by_date)]


def load_price_rows(frequency: str) -> list[dict[str, Any]]:
    """Return wide rows (date + every ticker column) for the optimizer/RAG."""
    table = _PRICE_TABLES.get(frequency)
    if not table:
        raise ValueError(f"Unsupported price frequency: {frequency}")
    with _connection() as conn:
        cur = conn.cursor()
        cur.execute(f"SELECT trade_date, ticker, close FROM {table} ORDER BY trade_date, ticker")
        records = cur.fetchall() or []
    tickers = sorted({record["ticker"] for record in records})
    if not tickers:
        return []
    by_date: dict[date, dict[str, Any]] = {}
    for record in records:
        day = record["trade_date"]
        if not isinstance(day, date):
            day = _parse_date(day)
        if day is None:
            continue
        row = by_date.setdefault(day, {"date": day, **{ticker: None for ticker in tickers}})
        row[record["ticker"]] = float(record["close"])
    return [by_date[day] for day in sorted(by_date)]


def latest_snapshot_signature() -> str | None:
    if not enabled():
        return None
    try:
        with _connection() as conn:
            cur = conn.cursor()
            cur.execute(f"SELECT MAX(fetched_at) AS latest FROM {SCHEMA}.market_snapshots")
            row = cur.fetchone()
            value = row["latest"] if isinstance(row, dict) else row[0]
            return value.isoformat() if isinstance(value, datetime) else None
    except Exception:
        return None
