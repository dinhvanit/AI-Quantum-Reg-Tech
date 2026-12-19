"""Refresh prices and latest financial statements from VNDirect on a machine VNDirect does not block.

VNDirect returns HTTP 403 to many cloud/datacenter IPs (the Render backend included), so the
"Cập nhật dữ liệu" button cannot refresh data in production. Run this locally instead:

    npm run sync:data          # from the repository root

It writes data/market_prices_{monthly,weekly,daily}.csv and data/latest_financial_data.json
(the same files the backend serves). Commit them and redeploy.
"""

from __future__ import annotations

import asyncio
import json
import sys

from fastapi import HTTPException

from app.services.financial_data_sync import refresh_financial_data


def main() -> int:
    try:
        result = asyncio.run(refresh_financial_data())
    except HTTPException as exc:
        print(json.dumps({"status": exc.status_code, "detail": exc.detail}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    summary = {key: result.get(key) for key in ("fetchedAt", "provider") if key in result}
    summary["tickers"] = len(result.get("priceThrough", {}) or {})
    summary["fundamentalFailures"] = len(result.get("fundamentalFailures", []) or [])
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
