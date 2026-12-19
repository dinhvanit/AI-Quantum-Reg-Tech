"""VNDirect blocks many cloud IPs with HTTP 403: the sync must keep old data and explain how to refresh locally."""

from __future__ import annotations

import asyncio

import httpx
import pytest
from fastapi import HTTPException

from app.services import financial_data_sync as sync


def test_all_symbols_forbidden_returns_actionable_503(monkeypatch):
    monkeypatch.setattr(sync, "load_data_file", lambda name: {"tickers": ["VNM", "PAN"]})

    async def forbidden(client, endpoint, params):
        request = httpx.Request("GET", f"{sync.BASE_URL}/{endpoint}")
        raise httpx.HTTPStatusError("Client error '403 Forbidden'", request=request, response=httpx.Response(403, request=request))

    monkeypatch.setattr(sync, "_fetch_json", forbidden)
    with pytest.raises(HTTPException) as caught:
        asyncio.run(sync.refresh_financial_data())
    assert caught.value.status_code == 503
    assert caught.value.detail["blockedByProvider"] is True
    assert "npm run sync:data" in caught.value.detail["message"]
    assert caught.value.detail["missingPrices"] == ["PAN", "VNINDEX", "VNM"]
