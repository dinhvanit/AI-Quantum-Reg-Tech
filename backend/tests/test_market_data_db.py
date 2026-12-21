"""DB-first market data reads with file fallback. No Postgres connection is opened in these tests."""

from __future__ import annotations

import json
from datetime import date

from app.services import financial_data_sync as sync
from app.services import portfolio_optimizer as po


def test_status_reads_database_snapshot(monkeypatch):
    monkeypatch.setattr(sync.market_data, "enabled", lambda: True)
    monkeypatch.setattr(sync, "ALLOW_REMOTE_DATA_REFRESH", False)
    monkeypatch.setattr(sync.market_data, "load_latest_snapshot", lambda: {
        "provider": "VNDirect Finfo API",
        "fetchedAt": "2026-12-21T15:30:00+07:00",
        "priceThrough": {"VNM": "2026-12-21"},
        "prices": {"VNM": {"date": "2026-12-21", "close": 60.0}},
        "fundamentals": {"VNM": {"period": "2026-09-30", "reportDate": None, "items": [], "recordCount": 1}},
    })
    status = sync.get_financial_data_status()
    assert status["status"] == "ready"
    assert status["storage"] == "database"
    assert status["canRefresh"] is False
    assert status["fundamentals"]["VNM"]["period"] == "2026-09-30"


def test_status_falls_back_to_file_when_database_fails(monkeypatch, tmp_path):
    snapshot_path = tmp_path / "latest.json"
    snapshot_path.write_text(json.dumps({
        "provider": "VNDirect Finfo API",
        "fetchedAt": "2026-12-20T15:30:00+07:00",
        "priceThrough": {},
        "prices": {},
        "fundamentals": {},
    }), encoding="utf-8")

    def fail():
        raise RuntimeError("db down")

    monkeypatch.setattr(sync.market_data, "enabled", lambda: True)
    monkeypatch.setattr(sync.market_data, "load_latest_snapshot", fail)
    monkeypatch.setattr(sync, "SNAPSHOT_PATH", snapshot_path)
    monkeypatch.setattr(sync, "ALLOW_REMOTE_DATA_REFRESH", True)
    status = sync.get_financial_data_status()
    assert status["status"] == "ready"
    assert status["storage"] == "file"
    assert status["canRefresh"] is True


def test_daily_price_history_reads_database(monkeypatch):
    monkeypatch.setattr(sync.market_data, "enabled", lambda: True)
    monkeypatch.setattr(sync, "_supported_price_symbols", lambda: ["VNM", "VNINDEX"])
    monkeypatch.setattr(sync.market_data, "load_daily_prices", lambda symbols, start, end: [
        {"date": "2026-12-21", "prices": {"VNM": 60.0, "VNINDEX": 1650.0}},
    ])
    monkeypatch.setattr(sync, "get_financial_data_status", lambda: {
        "provider": "VNDirect Finfo API",
        "fetchedAt": "2026-12-21T15:30:00+07:00",
        "priceThrough": {"VNM": "2026-12-21", "VNINDEX": "2026-12-21"},
        "storage": "database",
    })
    result = sync.get_daily_price_history(["VNM"], date(2026, 12, 1), date(2026, 12, 21))
    assert result["storage"] == "database"
    assert result["rows"][0]["prices"]["VNM"] == 60.0
    assert result["requestedTickers"] == ["VNM", "VNINDEX"]


def test_portfolio_weekly_prices_read_from_database(monkeypatch):
    fake_rows = [{"date": date(2026, 12, 18), "VNM": 52.0, "VNINDEX": 1643.33}]
    monkeypatch.setattr(po.market_data, "enabled", lambda: True)
    monkeypatch.setattr(po.market_data, "load_price_rows", lambda frequency: fake_rows if frequency == "weekly" else [])
    assert po._load_prices() == fake_rows
