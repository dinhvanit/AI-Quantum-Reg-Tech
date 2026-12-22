"""Refresh prices and latest financial statements from VNDirect on a machine VNDirect does not block.

VNDirect returns HTTP 403 to many cloud/datacenter IPs (the Render backend included), so the
"Cập nhật dữ liệu" button cannot refresh data in production. Run this locally instead:

    npm run sync:data          # from the repository root (fetch + write files + DB if configured)
    npm run sync:data:import   # import existing CSV/JSON files into DB (no VNDirect call)

When DATABASE_URL (or MARKET_DATABASE_URL override) is set, the same snapshot is written to
Postgres in addition to the CSV/JSON files. The deployed API reads from the DB and never calls
VNDirect itself.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from app.repositories import market_data
from app.services import financial_data_sync as sync


def _read_wide_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def _snapshot_from_files(daily_rows: list[dict[str, str]], weekly_rows: list[dict[str, str]]) -> dict[str, Any]:
    prices: dict[str, dict[str, Any]] = {}
    price_through: dict[str, str] = {}
    price_sources: dict[str, str] = {}
    for row in daily_rows:
        day = str(row.get("date") or "").strip()
        if not day:
            continue
        for ticker, raw in row.items():
            if ticker == "date" or raw in (None, ""):
                continue
            symbol = str(ticker).strip().upper()
            if not symbol:
                continue
            if day >= price_through.get(symbol, ""):
                try:
                    close = float(raw)
                except (TypeError, ValueError):
                    continue
                if close <= 0:
                    continue
                price_through[symbol] = day
                prices[symbol] = {"date": day, "close": close}
                price_sources[symbol] = "Local files"
    return {
        "provider": "Local files",
        "priceSources": price_sources,
        "priceFallback": None,
        "sourceUrl": "local-files",
        "fetchedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
        "priceThrough": price_through,
        "dailyPriceRows": len(daily_rows),
        "weeklyPriceRows": len(weekly_rows),
        "prices": prices,
        "fundamentals": {},
        "fundamentalFailures": [],
        "notes": "Nhập từ file local (không gọi VNDirect trong bước này).",
    }


def import_files() -> dict[str, Any]:
    if not market_data.enabled():
        raise RuntimeError("DATABASE_URL (or MARKET_DATABASE_URL) is not configured; cannot import files into DB.")
    daily = _read_wide_csv(sync.DAILY_PRICE_PATH)
    weekly = _read_wide_csv(sync.WEEKLY_PRICE_PATH)
    monthly = _read_wide_csv(sync.PRICE_PATH)
    if not daily:
        raise RuntimeError(f"No daily price rows found at {sync.DAILY_PRICE_PATH}")
    if sync.SNAPSHOT_PATH.exists():
        snapshot = json.loads(sync.SNAPSHOT_PATH.read_text(encoding="utf-8"))
        snapshot.setdefault("fundamentals", {})
    else:
        snapshot = _snapshot_from_files(daily, weekly)
    snapshot.setdefault("dailyPriceRows", len(daily))
    snapshot.setdefault("weeklyPriceRows", len(weekly))
    market_data.ensure_schema()
    market_data.save_snapshot(snapshot, daily, weekly, monthly, create_schema=False)
    return {
        "storage": "database",
        "fetchedAt": snapshot.get("fetchedAt"),
        "provider": snapshot.get("provider"),
        "dailyRows": len(daily),
        "weeklyRows": len(weekly),
        "monthlyRows": len(monthly),
        "fundamentals": len(snapshot.get("fundamentals") or {}),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--import-files", action="store_true", help="Import data/*.csv + latest_financial_data.json into the market DB without calling VNDirect.")
    parser.add_argument("--schema-only", action="store_true", help="Create/verify the market_data schema and exit.")
    args = parser.parse_args()

    try:
        if args.schema_only:
            if not market_data.enabled():
                print("DATABASE_URL (or MARKET_DATABASE_URL) is not configured.", file=sys.stderr)
                return 1
            market_data.ensure_schema()
            print(json.dumps({"storage": "database", "schema": "ready"}, ensure_ascii=False, indent=2))
            return 0
        if args.import_files:
            print(json.dumps(import_files(), ensure_ascii=False, indent=2))
            return 0
        result = asyncio.run(sync.refresh_financial_data())
    except HTTPException as exc:
        if market_data.enabled():
            market_data.record_failure(str(exc.detail), None)
        print(json.dumps({"status": exc.status_code, "detail": exc.detail}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    except Exception as exc:
        print(json.dumps({"status": "error", "detail": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    summary = {key: result.get(key) for key in ("fetchedAt", "provider", "storage") if key in result}
    summary["tickers"] = len(result.get("priceThrough", {}) or {})
    summary["fundamentalFailures"] = len(result.get("fundamentalFailures", []) or [])
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
