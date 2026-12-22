"""VNDirect blocks many cloud IPs with HTTP 403. Simplize fills prices as a backup; if it also fails, the sync keeps
old data and explains how to refresh locally. No network: both providers are faked."""

from __future__ import annotations

import asyncio
import csv
import json

import httpx
import pytest
from fastapi import HTTPException

from app.services import financial_data_sync as sync


async def _forbidden(client, endpoint, params):
    request = httpx.Request("GET", f"{sync.BASE_URL}/{endpoint}")
    raise httpx.HTTPStatusError("Client error '403 Forbidden'", request=request, response=httpx.Response(403, request=request))


@pytest.fixture()
def blocked_vndirect(monkeypatch, tmp_path):
    monkeypatch.setattr(sync, "load_data_file", lambda name: {"tickers": ["VNM", "PAN"]})
    monkeypatch.setattr(sync, "_fetch_json", _forbidden)
    for name, filename in (("PRICE_PATH", "monthly.csv"), ("WEEKLY_PRICE_PATH", "weekly.csv"), ("DAILY_PRICE_PATH", "daily.csv"), ("SNAPSHOT_PATH", "latest.json")):
        monkeypatch.setattr(sync, name, tmp_path / filename)
    return tmp_path


def test_all_sources_fail_returns_actionable_503(monkeypatch, blocked_vndirect):
    async def simplize_down(client, symbol, start):
        raise httpx.ConnectError("simplize unreachable")

    monkeypatch.setattr(sync, "_fetch_simplize_prices", simplize_down)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(sync.refresh_financial_data())
    assert caught.value.status_code == 503
    assert caught.value.detail["blockedByProvider"] is True
    assert "npm run sync:data" in caught.value.detail["message"]
    assert caught.value.detail["missingPrices"] == ["PAN", "VNINDEX", "VNM"]
    assert not (blocked_vndirect / "weekly.csv").exists()  # nothing overwritten


def test_simplize_backfills_prices_when_vndirect_is_blocked(monkeypatch, blocked_vndirect):
    async def simplize(client, symbol, start):
        base = 1200.0 if symbol == "VNINDEX" else 50.0
        return [{"date": "2026-11-27", "close": base}, {"date": "2026-12-04", "close": base * 1.01}]

    monkeypatch.setattr(sync, "_fetch_simplize_prices", simplize)
    result = asyncio.run(sync.refresh_financial_data())
    snapshot = json.loads((blocked_vndirect / "latest.json").read_text(encoding="utf-8"))
    assert snapshot["priceSources"] == {"VNM": "Simplize", "PAN": "Simplize", "VNINDEX": "Simplize"}
    assert snapshot["priceFallback"]["tickers"] == ["PAN", "VNINDEX", "VNM"]
    assert "Simplize" in result["provider"]
    daily = list(csv.DictReader((blocked_vndirect / "daily.csv").open(encoding="utf-8")))
    assert [row["date"] for row in daily] == ["2026-11-27", "2026-12-04"]
    assert daily[-1]["VNINDEX"] == "1212"


def test_simplize_rows_are_converted_to_thousand_vnd(monkeypatch):
    payload = {"status": 200, "data": [[1764547200, 19950.0, 20100.0, 19800.0, 19800.0, 1.1e7], [1500000000, 1, 1, 1, 1, 1]]}

    async def run():
        transport = httpx.MockTransport(lambda request: httpx.Response(200, json=payload))
        async with httpx.AsyncClient(transport=transport) as client:
            stock = await sync._fetch_simplize_prices(client, "HPG", sync.date(2018, 11, 1))
            index = await sync._fetch_simplize_prices(client, "VNINDEX", sync.date(2018, 11, 1))
        return stock, index

    stock, index = asyncio.run(run())
    assert stock == [{"date": "2025-12-01", "close": 19.8}]  # VND → thousand VND; rows before start dropped
    assert index == [{"date": "2025-12-01", "close": 19800.0}]  # index points unchanged


@pytest.mark.parametrize("db_failure", [False, True])
def test_simplize_refresh_writes_db_before_publishing_snapshot(monkeypatch, blocked_vndirect, db_failure):
    old = {"fetchedAt": "2026-11-01T00:00:00Z", "fundamentals": {"VNM": {"period": "2026-09-30"}}}
    sync.SNAPSHOT_PATH.write_text(json.dumps(old), encoding="utf-8")
    monkeypatch.setattr(sync.market_data, "enabled", lambda: True)
    monkeypatch.setattr(sync.market_data, "load_latest_snapshot", lambda: old)

    async def simplize(client, symbol, start):
        return [{"date": "2026-12-04", "close": 50.0}]

    saved = []

    def save(snapshot, daily, weekly, monthly):
        saved.append(snapshot)
        if db_failure:
            raise RuntimeError("unavailable")
        return True

    monkeypatch.setattr(sync, "_fetch_simplize_prices", simplize)
    monkeypatch.setattr(sync.market_data, "save_snapshot", save)
    if db_failure:
        with pytest.raises(HTTPException) as caught:
            asyncio.run(sync.refresh_financial_data())
        assert caught.value.status_code == 503
        assert json.loads(sync.SNAPSHOT_PATH.read_text()) == old
    else:
        result = asyncio.run(sync.refresh_financial_data())
        assert result["storage"] == "database+file"
        assert json.loads(sync.SNAPSHOT_PATH.read_text()) == saved[0]
    assert saved[0]["priceSources"]["VNM"] == "Simplize"
    assert saved[0]["fundamentals"] == old["fundamentals"]
