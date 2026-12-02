from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query

from app.services.financial_data_sync import get_daily_price_history, get_financial_data_status, refresh_financial_data


router = APIRouter(prefix="/api/v1/data", tags=["data-sync"])


@router.get("/latest")
def latest_financial_data() -> dict:
    return get_financial_data_status()


@router.get("/prices/daily")
def daily_market_prices(
    tickers: str = Query(..., description="Danh sách mã phân tách bằng dấu phẩy"),
    start: date = Query(...),
    end: date | None = Query(default=None),
) -> dict:
    return get_daily_price_history(tickers.split(","), start, end)


@router.post("/refresh")
async def refresh_latest_financial_data() -> dict:
    return await refresh_financial_data()
