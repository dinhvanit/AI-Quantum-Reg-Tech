import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { NextResponse } from "next/server";
import { fetchBackend } from "@/app/api/_lib/backend-fetch";
import { forwardBackendResponse } from "@/app/api/_lib/backend-response";
import snapshot from "../../../../../data/latest_financial_data.json";
import { readDailyPrices } from "../market-snapshot";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

function validDate(value: string) {
  return /^\d{4}-\d{2}-\d{2}$/.test(value) && Number.isFinite(Date.parse(value))
    && new Date(value).toISOString().slice(0, 10) === value;
}

type PriceRow = { date: string; prices: Record<string, number | null> };

async function filePrices(symbols: string[], start: string, end: string) {
  const csv = await readFile(join(process.cwd(), "data/market_prices_daily.csv"), "utf8");
  const [header, ...lines] = csv.split(/\r?\n/);
  const columns = header.split(",");
  const indexes = symbols.map((ticker) => columns.indexOf(ticker));
  const rows: PriceRow[] = [];
  for (const line of lines) {
    const date = line.slice(0, 10);
    if (date < start || date > end) continue;
    const cells = line.split(",");
    const prices = Object.fromEntries(symbols.map((ticker, i) => {
      const value = Number(cells[indexes[i]]);
      return [ticker, value > 0 ? value : null];
    }));
    rows.push({ date, prices });
  }
  return rows;
}

export async function GET(request: Request) {
  const query = new URL(request.url).searchParams;
  const tickers = (query.get("tickers") ?? "").split(",").map((s) => s.trim().toUpperCase());
  const symbols = [...new Set([...tickers, "VNINDEX"])];
  const start = query.get("start") ?? "";
  const end = query.get("end") ?? new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Ho_Chi_Minh" }).format(new Date());
  if (!validDate(start) || !validDate(end) || start > end) {
    return NextResponse.json({ detail: "Khoảng ngày không hợp lệ." }, { status: 422 });
  }
  const supported = new Set([...Object.keys(snapshot.priceThrough), "VNINDEX"]);
  if (symbols.some((ticker) => !supported.has(ticker))) {
    return NextResponse.json({ detail: "Mã không có trong dữ liệu giá." }, { status: 422 });
  }

  try {
    const response = await fetchBackend(`/api/v1/data/prices/daily?${query}`, { signal: AbortSignal.timeout(15_000) });
    if (response.ok) {
      const data = await response.json();
      // Older FastAPI versions return flat database rows.
      data.rows = data.rows.map((row: PriceRow) => {
        if (row.prices) return row;
        const { date, ...prices } = row;
        return { date, prices };
      });
      return NextResponse.json(data);
    }
    if (response.status !== 429 && response.status < 500) return forwardBackendResponse(response);
  } catch {
    // Continue with the shared database if the service is unreachable.
  }

  const db = await readDailyPrices(symbols, start, end).catch(() => null);
  const metadata = db?.payload ?? snapshot;
  const rows: PriceRow[] | null = db?.rows ?? await filePrices(symbols, start, end).catch(() => null);
  if (!rows) return NextResponse.json({ detail: "Không tải được chuỗi giá ngày." }, { status: 503 });
  return NextResponse.json({
    provider: metadata.provider, fetchedAt: metadata.fetchedAt, sourceUrl: metadata.sourceUrl,
    storage: db ? "database" : "file", source: db ? "direct_db" : "local_fallback",
    requestedTickers: symbols, startDate: start, endDate: end,
    priceThrough: Object.fromEntries(symbols.map((ticker) => [ticker, metadata.priceThrough?.[ticker] ?? null])),
    rows,
  });
}
