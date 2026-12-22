from __future__ import annotations

import asyncio
import csv
import json
import logging
import os
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx
from fastapi import HTTPException

from app.core.config import ALLOW_REMOTE_DATA_REFRESH, ROOT
from app.repositories import market_data
from app.repositories.workbook import load_data_file


logger = logging.getLogger(__name__)


PROVIDER = "VNDirect Finfo API"
BASE_URL = "https://api-finfo.vndirect.com.vn/v4"
PRICE_PATH = Path(os.getenv("MARKET_PRICE_PATH") or ROOT / "data" / "market_prices_monthly.csv")
WEEKLY_PRICE_PATH = Path(os.getenv("MARKET_PRICE_WEEKLY_PATH") or ROOT / "data" / "market_prices_weekly.csv")
DAILY_PRICE_PATH = Path(os.getenv("MARKET_PRICE_DAILY_PATH") or ROOT / "data" / "market_prices_daily.csv")
SNAPSHOT_PATH = Path(os.getenv("LATEST_FINANCIAL_DATA_PATH") or ROOT / "data" / "latest_financial_data.json")
LEGACY_PRICE_COLUMNS = ("VNM", "MCH", "MCM", "SBT", "QNS", "KDC", "PAN", "IDP", "SAB")


def _supported_price_symbols() -> list[str]:
    """Use the current data universe so newly merged tickers work without code edits."""
    try:
        engine = load_data_file("financial_engine.json")
        tickers = [str(ticker).strip().upper() for ticker in engine.get("tickers", []) if str(ticker).strip()]
    except (OSError, ValueError, KeyError):
        tickers = []
    return list(dict.fromkeys([*(tickers or LEGACY_PRICE_COLUMNS), "VNINDEX"]))
HEADERS = {
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0 (compatible; QuantumRegTech/1.0)",
    "Origin": "https://dstock.vndirect.com.vn",
    "Referer": "https://dstock.vndirect.com.vn/",
}


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as target:
            json.dump(payload, target, ensure_ascii=False, indent=2)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _month_end(day: date) -> str:
    next_month = date(day.year + (day.month == 12), day.month % 12 + 1, 1)
    return (next_month - timedelta(days=1)).isoformat()


def _week_key(day: date) -> tuple[int, int, int]:
    """Khóa tuần ISO, tách đôi tuần vắt qua năm mới để luôn giữ phiên cuối năm (31/12) làm mốc."""
    iso = day.isocalendar()
    return day.year, iso[0], iso[1]


def _weekly_rows(prices_by_symbol: dict[str, list[dict[str, Any]]], symbols: list[str], today: date) -> list[dict[str, str]]:
    """Giá phiên cuối mỗi tuần (bỏ tuần hiện tại vì chưa kết thúc), dựng lại toàn bộ từ lịch sử vừa tải
    để mọi giá điều chỉnh cùng một mốc điều chỉnh."""
    this_week = _week_key(today)
    index_days: dict[tuple[int, int, int], str] = {}
    for item in prices_by_symbol.get("VNINDEX", []):
        key = _week_key(date.fromisoformat(item["date"]))
        if key < this_week and item["date"] > index_days.get(key, ""):
            index_days[key] = item["date"]
    rows: dict[tuple[int, int, int], dict[str, str]] = {key: {"date": day, **{symbol: "" for symbol in symbols}} for key, day in index_days.items()}
    for symbol in symbols:
        latest: dict[tuple[int, int, int], tuple[str, float]] = {}
        for item in prices_by_symbol.get(symbol, []):
            key = _week_key(date.fromisoformat(item["date"]))
            if key in rows and item["date"] > latest.get(key, ("", 0.0))[0]:
                latest[key] = (item["date"], item["close"])
        for key, (_, close) in latest.items():
            rows[key][symbol] = f"{close:.8f}".rstrip("0").rstrip(".")
    return [rows[key] for key in sorted(rows)]


def _period_date(row: dict[str, Any]) -> str:
    for key in ("fiscalDate", "fiscal_date", "reportDate", "report_date", "date", "periodEnd", "period_end", "fiscalDateEnding"):
        value = row.get(key)
        if not value:
            continue
        raw = str(value)
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).date().isoformat()
        except ValueError:
            for fmt in ("%d/%m/%Y", "%Y%m%d", "%Y"):
                try:
                    return datetime.strptime(raw, fmt).date().isoformat()
                except ValueError:
                    continue
    year = row.get("yearReport", row.get("reportYear", row.get("fiscalYear")))
    quarter = row.get("lengthReport", row.get("reportQuarter", row.get("quarter")))
    try:
        y = int(year)
        q = int(quarter) if quarter is not None else 4
        return date(y, q * 3, 1).replace(day=1).isoformat()
    except (TypeError, ValueError):
        return ""


def _code_text(value: Any) -> str:
    if isinstance(value, (int, float)) and float(value).is_integer():
        return str(int(value))
    return str(value) if value is not None else ""


def _normalize_statement_rows(payload: Any, model_labels: dict[tuple[str, str], str] | None = None) -> dict[str, Any]:
    data = payload.get("data", []) if isinstance(payload, dict) else []
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        data = []
    rows = [row for row in data if isinstance(row, dict)]
    dated = [(period, row) for row in rows if (period := _period_date(row))]
    if not dated:
        return {"period": None, "reportDate": None, "items": [], "recordCount": len(rows)}
    latest_period = max(period for period, _ in dated)
    latest_rows = [row for period, row in dated if period == latest_period]
    items: list[dict[str, Any]] = []
    model_labels = model_labels or {}
    for row in latest_rows:
        code = next((row.get(key) for key in ("normCode", "itemCode", "code") if row.get(key) not in (None, "")), None)
        model_type = row.get("modelType")
        code_key = _code_text(code)
        label = next((row.get(key) for key in ("itemName", "normName", "name", "title", "item") if row.get(key) not in (None, "")), None)
        if label is None and code is not None:
            label = model_labels.get((_code_text(model_type), code_key))
        if label is None:
            label = "Chỉ tiêu chưa có tên" if code is not None else None
        value = next((row.get(key) for key in ("numericValue", "value", "amount", "itemValue", "data") if row.get(key) is not None), None)
        if label is not None and value is not None:
            items.append({"code": code_key if code is not None else None, "label": str(label), "value": value, "unit": row.get("unit")})
        else:
            ignored = {"code", "itemCode", "normCode", "itemName", "normName", "name", "title", "item", "unit", "numericValue", "amount", "itemValue", "data", "symbol", "ticker", "modelType", "reportDate", "report_date", "publishedDate", "publishDate", "announcementDate", "createdDate", "date", "periodEnd", "period_end", "fiscalDateEnding", "fiscalDate", "fiscal_date", "yearReport", "reportYear", "fiscalYear", "lengthReport", "reportQuarter", "quarter", "reportType", "type"}
            for key, item_value in row.items():
                if key not in ignored and isinstance(item_value, (int, float, str)) and item_value != "":
                    items.append({"code": str(code) if code is not None else None, "label": str(key), "value": item_value, "unit": None})
    unique: dict[str, dict[str, Any]] = {}
    for item in items:
        unique[f"{item['code'] or ''}:{item['label']}"] = item
    filed_date = None
    for row in latest_rows:
        filed_date = next((row.get(key) for key in ("publishedDate", "publishDate", "announcementDate", "createdDate") if row.get(key)), None)
        if filed_date:
            break
    return {
        "period": latest_period,
        "reportDate": str(filed_date) if filed_date else None,
        "items": list(unique.values())[:80],
        "recordCount": len(rows),
    }


async def _fetch_financial_model_labels(client: httpx.AsyncClient) -> dict[tuple[str, str], str]:
    async def fetch_type(model_type: int):
        return await _fetch_json(client, "financial_models", {"q": f"modelType:{model_type}", "size": "1000", "page": "1"})

    payloads = await asyncio.gather(*(fetch_type(model_type) for model_type in (1, 2, 3)), return_exceptions=True)
    labels: dict[tuple[str, str], str] = {}
    for payload in payloads:
        if isinstance(payload, BaseException):
            continue
        rows = payload.get("data", []) if isinstance(payload, dict) else []
        for row in rows if isinstance(rows, list) else []:
            if not isinstance(row, dict) or not row.get("itemVnName") or row.get("itemCode") is None or row.get("modelType") is None:
                continue
            labels[(_code_text(row["modelType"]), _code_text(row["itemCode"]))] = str(row["itemVnName"])
    return labels


def _load_old_prices() -> dict[str, dict[str, str]]:
    if not PRICE_PATH.exists():
        return {}
    with PRICE_PATH.open(encoding="utf-8-sig", newline="") as source:
        return {row["date"]: row for row in csv.DictReader(source) if row.get("date")}


def _daily_price_response(symbols: list[str], start_date: date, end: date, rows: list[dict[str, Any]], snapshot: dict[str, Any]) -> dict[str, Any]:
    return {
        "provider": snapshot.get("provider", PROVIDER),
        "sourceUrl": snapshot.get("sourceUrl", f"{BASE_URL}/stock_prices"),
        "fetchedAt": snapshot.get("fetchedAt"),
        "storage": snapshot.get("storage", "file"),
        "requestedTickers": symbols,
        "startDate": start_date.isoformat(),
        "endDate": end.isoformat(),
        "priceThrough": {symbol: snapshot.get("priceThrough", {}).get(symbol) for symbol in symbols},
        "rows": rows,
    }


def get_daily_price_history(tickers: list[str], start_date: date, end_date: date | None = None) -> dict[str, Any]:
    symbols = list(dict.fromkeys([ticker.strip().upper() for ticker in tickers] + ["VNINDEX"]))
    unknown = sorted(set(symbols) - set(_supported_price_symbols()))
    if unknown:
        raise HTTPException(status_code=422, detail=f"Mã không có trong dữ liệu giá: {', '.join(unknown)}")
    end = end_date or date.today()
    if start_date > end:
        raise HTTPException(status_code=422, detail="Ngày bắt đầu phải trước hoặc bằng ngày kết thúc.")
    if market_data.enabled():
        try:
            rows = market_data.load_daily_prices(symbols, start_date, end)
            if rows:
                return _daily_price_response(symbols, start_date, end, rows, get_financial_data_status())
        except Exception:
            logger.exception("Could not read daily prices from market DB; falling back to files")
    if not DAILY_PRICE_PATH.exists():
        raise HTTPException(status_code=503, detail="Chưa có chuỗi giá ngày trong DB hoặc file. Hãy chạy đồng bộ dữ liệu ở máy local.")
    rows: list[dict[str, Any]] = []
    try:
        with DAILY_PRICE_PATH.open(encoding="utf-8-sig", newline="") as source:
            for row in csv.DictReader(source):
                raw_day = row.get("date")
                if not raw_day:
                    continue
                day = date.fromisoformat(raw_day)
                if not start_date <= day <= end:
                    continue
                prices: dict[str, float | None] = {}
                for symbol in symbols:
                    try:
                        value = float(row.get(symbol, ""))
                        prices[symbol] = value if value > 0 else None
                    except (TypeError, ValueError):
                        prices[symbol] = None
                rows.append({"date": day.isoformat(), "prices": prices})
    except (OSError, csv.Error, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Không đọc được chuỗi giá ngày đã đồng bộ.") from exc
    return _daily_price_response(symbols, start_date, end, rows, get_financial_data_status())


async def _fetch_json(client: httpx.AsyncClient, endpoint: str, params: dict[str, str]) -> Any:
    response = await client.get(f"{BASE_URL}/{endpoint}", params=params, headers=HEADERS)
    response.raise_for_status()
    return response.json()


async def _fetch_ticker(client: httpx.AsyncClient, ticker: str, start: str, end: str) -> tuple[str, Any, Any]:
    escaped = quote(ticker, safe="")
    price_task = _fetch_json(client, "stock_prices", {
        "sort": "date",
        "q": f"code:{escaped}~date:gte:{start}~date:lte:{end}",
        "size": "9999",
        "page": "1",
    })
    statement_task = _fetch_json(client, "financial_statements", {
        "sort": "fiscalDate:desc",
        "q": f"code:{escaped}~fiscalDate:lte:{end}~reportType:QUARTER",
        "size": "500",
        "page": "1",
    })
    prices, statements = await asyncio.gather(price_task, statement_task, return_exceptions=True)
    return ticker, prices, statements


# Backup price source. VNDirect blocks many cloud IPs (HTTP 403); Simplize's public OHLCV endpoint returns adjusted
# daily closes (VND for stocks, points for VN-Index) without login. Its financial statements require login, so
# fundamentals keep the last VNDirect snapshot. Unofficial endpoint: no SLA, may change or block at any time.
SIMPLIZE_PROVIDER = "Simplize"
SIMPLIZE_OHLCV_URL = "https://api.simplize.vn/api/historical/prices/ohlcv"
SIMPLIZE_HEADERS = {
    "Accept": "application/json",
    "User-Agent": HEADERS["User-Agent"],
    "Origin": "https://simplize.vn",
    "Referer": "https://simplize.vn/",
}


async def _fetch_simplize_prices(client: httpx.AsyncClient, symbol: str, start: date) -> list[dict[str, Any]]:
    """Adjusted daily closes from Simplize, in the same units as VNDirect (thousand VND; VN-Index in points)."""
    is_index = symbol == "VNINDEX"
    # One row per trading day: calendar days since `start` is an upper bound on the rows needed.
    size = min(max((date.today() - start).days, 30), 6000)
    response = await client.get(SIMPLIZE_OHLCV_URL, params={"ticker": symbol, "size": str(size), "type": "index" if is_index else "stock"}, headers=SIMPLIZE_HEADERS)
    response.raise_for_status()
    payload = response.json()
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        raise ValueError(f"Simplize trả dữ liệu không hợp lệ cho {symbol}.")
    prices = []
    for row in rows:
        # [timestamp (00:00 UTC of the trading day), open, high, low, close, volume]
        if not isinstance(row, list) or len(row) < 5:
            continue
        try:
            day = datetime.fromtimestamp(float(row[0]), timezone.utc).date()
            close = float(row[4])
        except (TypeError, ValueError, OverflowError):
            continue
        if day < start or close <= 0:
            continue
        prices.append({"date": day.isoformat(), "close": close if is_index else close / 1000})
    return sorted(prices, key=lambda item: item["date"])


async def refresh_financial_data() -> dict[str, Any]:
    engine = load_data_file("financial_engine.json")
    tickers = [str(ticker).upper() for ticker in engine.get("tickers", [])]
    if not tickers:
        raise HTTPException(status_code=503, detail="Không tìm thấy danh sách mã cần đồng bộ.")
    today = date.today()
    start = date(2018, 11, 1)
    end = today
    all_symbols = [*tickers, "VNINDEX"]
    sem = asyncio.Semaphore(4)

    async def guarded(client: httpx.AsyncClient, symbol: str) -> tuple[str, Any, Any | None]:
        async with sem:
            if symbol == "VNINDEX":
                prices = await _fetch_json(client, "vnmarket_prices", {
                    "sort": "date", "q": f"code:{symbol}~date:gte:{start.isoformat()}~date:lte:{end.isoformat()}", "size": "9999", "page": "1",
                })
                return symbol, prices, None
            return await _fetch_ticker(client, symbol, start.isoformat(), end.isoformat())

    timeout = httpx.Timeout(25.0, connect=10.0)
    try:
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            try:
                model_labels = await _fetch_financial_model_labels(client)
            except httpx.HTTPError:
                model_labels = {}
            results = await asyncio.gather(*(guarded(client, symbol) for symbol in all_symbols), return_exceptions=True)
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"Không kết nối được nguồn dữ liệu {PROVIDER}: {exc}") from exc

    price_failures: list[dict[str, str]] = []
    fundamental_failures: list[dict[str, str]] = []
    prices_by_symbol: dict[str, list[dict[str, Any]]] = {}
    fundamentals: dict[str, dict[str, Any]] = {}
    previous_snapshot = get_financial_data_status()
    fundamentals.update(previous_snapshot.get("fundamentals", {}))
    for symbol, result in zip(all_symbols, results):
        if isinstance(result, BaseException):
            price_failures.append({"ticker": symbol, "error": str(result)[:240]})
            continue
        _, price_payload, statement_payload = result
        if isinstance(price_payload, BaseException):
            price_failures.append({"ticker": symbol, "error": str(price_payload)[:240]})
            continue
        price_data = price_payload.get("data", []) if isinstance(price_payload, dict) else []
        normalized_prices = []
        for row in price_data if isinstance(price_data, list) else []:
            if not isinstance(row, dict) or not row.get("date"):
                continue
            close = row.get("adClose") if symbol != "VNINDEX" else row.get("close")
            close = close if close is not None else row.get("close")
            try:
                parsed = float(close)
                day = date.fromisoformat(str(row["date"])[:10])
            except (TypeError, ValueError):
                continue
            if parsed > 0:
                normalized_prices.append({"date": day.isoformat(), "close": parsed})
        if not normalized_prices:
            price_failures.append({"ticker": symbol, "error": "Nguồn không trả dữ liệu giá hợp lệ."})
            continue
        prices_by_symbol[symbol] = normalized_prices
        if symbol != "VNINDEX" and isinstance(statement_payload, BaseException):
            fundamental_failures.append({"ticker": symbol, "error": str(statement_payload)[:240]})
        elif symbol != "VNINDEX" and statement_payload is not None:
            normalized = _normalize_statement_rows(statement_payload, model_labels)
            if normalized["period"]:
                fundamentals[symbol] = normalized
            else:
                fundamental_failures.append({"ticker": symbol, "error": "Không nhận diện được kỳ báo cáo trong dữ liệu tài chính."})

    price_sources = {symbol: PROVIDER for symbol in prices_by_symbol}
    vndirect_missing = [symbol for symbol in all_symbols if symbol not in prices_by_symbol]
    fallback_failures: list[dict[str, str]] = []
    if vndirect_missing:
        fallback_sem = asyncio.Semaphore(4)

        async def from_simplize(client: httpx.AsyncClient, symbol: str) -> tuple[str, Any]:
            async with fallback_sem:
                try:
                    return symbol, await _fetch_simplize_prices(client, symbol, start)
                except (httpx.HTTPError, ValueError) as exc:
                    return symbol, exc

        async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
            fallback_results = await asyncio.gather(*(from_simplize(client, symbol) for symbol in vndirect_missing))
        for symbol, result in fallback_results:
            if isinstance(result, BaseException) or not result:
                fallback_failures.append({"ticker": symbol, "error": str(result)[:240] if result else "Simplize không trả dữ liệu giá."})
                continue
            prices_by_symbol[symbol] = result
            price_sources[symbol] = SIMPLIZE_PROVIDER
            if symbol != "VNINDEX" and symbol not in fundamentals:
                fundamental_failures.append({"ticker": symbol, "error": "VNDirect không truy cập được; Simplize cần đăng nhập để lấy BCTC."})

    missing_prices = sorted(set(all_symbols) - set(prices_by_symbol))
    forbidden = [failure for failure in price_failures if "403" in failure["error"]]
    if missing_prices and len(forbidden) == len(all_symbols):
        # VNDirect blocks requests from many cloud/datacenter IPs (seen on Render): every symbol returns 403,
        # and the Simplize backup could not fill the gap either. Keep the committed data and explain how to refresh it.
        raise HTTPException(status_code=503, detail={
            "message": "VNDirect từ chối truy cập (HTTP 403) từ máy chủ đang chạy backend và nguồn dự phòng Simplize cũng không "
                       "trả đủ giá, nên không tải được giá mới. Dữ liệu trước đó được giữ nguyên. Cách cập nhật: chạy "
                       "`npm run sync:data` trên máy cá nhân, commit các file giá trong data/ rồi deploy lại.",
            "blockedByProvider": True,
            "missingPrices": missing_prices,
            "fallbackFailures": fallback_failures,
        })
    if missing_prices:
        raise HTTPException(status_code=502, detail={
            "message": "Thiếu chuỗi giá của một số mã; dữ liệu trước đó được giữ nguyên.",
            "missingPrices": missing_prices,
            "priceFailures": price_failures,
            "fallbackFailures": fallback_failures,
        })

    daily_by_date: dict[str, dict[str, str]] = {}
    for symbol, history in prices_by_symbol.items():
        for item in history:
            day = item["date"]
            row = daily_by_date.setdefault(day, {"date": day, **{column: "" for column in all_symbols}})
            row[symbol] = f"{item['close']:.8f}".rstrip("0").rstrip(".")
    DAILY_PRICE_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".market_prices_daily.", dir=DAILY_PRICE_PATH.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as target:
            writer = csv.DictWriter(target, fieldnames=("date", *all_symbols), lineterminator="\n")
            writer.writeheader()
            for day in sorted(daily_by_date):
                writer.writerow(daily_by_date[day])
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, DAILY_PRICE_PATH)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

    current_month = date(today.year, today.month, 1)
    monthly = {period: row for period, row in _load_old_prices().items() if date.fromisoformat(period) < current_month}
    for symbol, rows in prices_by_symbol.items():
        grouped: dict[str, tuple[str, float]] = {}
        for item in rows:
            day = date.fromisoformat(item["date"])
            if day >= current_month:
                continue
            month_key = _month_end(day)
            # Retain the latest trading row in each calendar month.
            current = grouped.get(month_key)
            if current is None or item["date"] > current[0]:
                grouped[month_key] = (item["date"], item["close"])
        for month_key, (_, close) in grouped.items():
            row = monthly.setdefault(month_key, {"date": month_key, **{column: "" for column in all_symbols}})
            row[symbol] = f"{close:.8f}".rstrip("0").rstrip(".")

    PRICE_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".market_prices_monthly.", dir=PRICE_PATH.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as target:
            writer = csv.DictWriter(target, fieldnames=("date", *all_symbols), lineterminator="\n")
            writer.writeheader()
            for day in sorted(monthly):
                writer.writerow({"date": day, **{ticker: monthly[day].get(ticker, "") for ticker in all_symbols}})
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, PRICE_PATH)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

    weekly_columns = [*tickers, "VNINDEX"]
    weekly = _weekly_rows(prices_by_symbol, weekly_columns, today)
    WEEKLY_PRICE_PATH.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".market_prices_weekly.", dir=WEEKLY_PRICE_PATH.parent, text=True)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as target:
            writer = csv.DictWriter(target, fieldnames=("date", *weekly_columns), lineterminator="\n")
            writer.writeheader()
            writer.writerows(weekly)
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, WEEKLY_PRICE_PATH)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

    fallback_used = sorted(symbol for symbol, source in price_sources.items() if source == SIMPLIZE_PROVIDER)
    snapshot = {
        "provider": PROVIDER if not fallback_used else f"{PROVIDER} + {SIMPLIZE_PROVIDER} (dự phòng giá)",
        "priceSources": price_sources,
        "priceFallback": {"provider": SIMPLIZE_PROVIDER, "tickers": fallback_used} if fallback_used else None,
        "sourceUrl": "https://api-finfo.vndirect.com.vn/v4",
        "fetchedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "priceThrough": {ticker: max(row["date"] for row in rows) for ticker, rows in prices_by_symbol.items()},
        "dailyPriceRows": len(daily_by_date),
        "weeklyPriceRows": len(weekly),
        "prices": {ticker: max(rows, key=lambda row: row["date"]) for ticker, rows in prices_by_symbol.items()},
        "fundamentals": fundamentals,
        "fundamentalFailures": fundamental_failures,
        "notes": "Giá cổ phiếu là giá đóng cửa điều chỉnh; VN-Index dùng giá đóng cửa. Mã lấy giá từ Simplize (dự phòng khi VNDirect không truy cập được) có thể lệch mức giá vài % so với VNDirect do cách điều chỉnh cổ tức khác nhau, nhưng lợi suất trong cùng một chuỗi vẫn nhất quán. Báo cáo tài chính được giữ nguyên nguồn, chưa ghi đè điểm Z/ESG cho tới khi kiểm tra ánh xạ chỉ tiêu.",
    }
    _atomic_json(SNAPSHOT_PATH, snapshot)
    saved_to_db = False
    if market_data.enabled():
        try:
            await asyncio.to_thread(
                market_data.save_snapshot,
                snapshot,
                list(daily_by_date.values()),
                weekly,
                monthly,
            )
            saved_to_db = True
        except Exception as exc:
            logger.exception("Could not save market snapshot to DB")
            raise HTTPException(status_code=503, detail={
                "message": "Đã ghi dữ liệu vào file local nhưng không ghi được vào DB (DATABASE_URL/MARKET_DATABASE_URL). Kiểm tra kết nối/migration 002_market_data.sql.",
                "storage": "file",
                "error": str(exc)[:240],
            }) from exc
    return {key: value for key, value in snapshot.items() if key != "fundamentals"} | {
        "tickersUpdated": len(fundamentals),
        "latestReportPeriods": {ticker: item["period"] for ticker, item in fundamentals.items()},
        "fundamentalFailures": fundamental_failures,
        "storage": "database+file" if saved_to_db else "file",
    }


def _parse_fetched_at(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _snapshot_is_newer(candidate: dict[str, Any], current: dict[str, Any]) -> bool:
    candidate_time = _parse_fetched_at(candidate.get("fetchedAt"))
    current_time = _parse_fetched_at(current.get("fetchedAt"))
    if candidate_time and current_time:
        return candidate_time > current_time
    if candidate_time:
        return True
    return False


def get_financial_data_status() -> dict[str, Any]:
    db_payload: dict[str, Any] | None = None
    db_error = False
    if market_data.enabled():
        try:
            loaded = market_data.load_latest_snapshot()
            if isinstance(loaded, dict):
                db_payload = loaded
        except Exception:
            db_error = True
            logger.exception("Could not read market snapshot from DB; checking local file")

    file_payload: dict[str, Any] | None = None
    file_error = False
    if SNAPSHOT_PATH.exists():
        try:
            loaded = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                file_payload = loaded
        except (OSError, json.JSONDecodeError):
            file_error = True

    # Prefer the newest snapshot. DB wins on equal timestamps so local crawl writes and
    # remote refresh persists in DB take precedence, while a newer committed file still works.
    if db_payload is not None and (file_payload is None or not _snapshot_is_newer(file_payload, db_payload)):
        return {**db_payload, "status": "ready", "storage": "database", "canRefresh": ALLOW_REMOTE_DATA_REFRESH}
    if file_payload is not None:
        return {**file_payload, "status": "ready", "storage": "file", "canRefresh": ALLOW_REMOTE_DATA_REFRESH}

    status = "unavailable" if db_error or file_error else "not_synced"
    return {
        "provider": PROVIDER,
        "fetchedAt": None,
        "prices": {},
        "priceThrough": {},
        "fundamentals": {},
        "status": status,
        "storage": "database" if market_data.enabled() else "file",
        "canRefresh": ALLOW_REMOTE_DATA_REFRESH,
    }
