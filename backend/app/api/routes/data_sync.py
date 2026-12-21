from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query

from app.core.config import ALLOW_REMOTE_DATA_REFRESH, MARKET_DATABASE_URL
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
    if not ALLOW_REMOTE_DATA_REFRESH:
        raise HTTPException(status_code=409, detail={
            "message": "Production đang đọc dữ liệu thị trường từ DB. Không quét VNDirect trực tiếp trên web; hãy chạy tool crawl ở máy local để ghi DB.",
            "blockedByProvider": True,
            "storage": "database" if MARKET_DATABASE_URL else "file",
            "localCommand": "npm run sync:data",
        })
    return await refresh_financial_data()
