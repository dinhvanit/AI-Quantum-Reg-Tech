import { afterEach, expect, it, vi } from "vitest";
import { GET } from "@/app/api/data-sync/prices/route";
import { getFinancialEngineData } from "@/lib/financial-engine";
import { readDailyPrices } from "@/app/api/data-sync/market-snapshot";

vi.mock("@/app/api/data-sync/market-snapshot", () => ({ readDailyPrices: vi.fn() }));

afterEach(() => {
  vi.unstubAllGlobals();
  vi.resetAllMocks();
});

const request = () => new Request("http://localhost/api/data-sync/prices?tickers=vnm,SAB&start=2025-12-01&end=2026-01-31");

it("loads portfolio and financial engine records without calling FastAPI", async () => {
  const fetch = vi.fn();
  vi.stubGlobal("fetch", fetch);
  const data = await getFinancialEngineData();
  expect(data.records.some((r) => r.ticker === "VNM")).toBe(true);
  expect(fetch).not.toHaveBeenCalled();
});

it("reads daily prices including VNINDEX from Neon when throttled", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 429 })));
  const rows = [{ date: "2025-12-31", prices: { VNM: 60, SAB: 50, VNINDEX: 1500 } }];
  vi.mocked(readDailyPrices).mockResolvedValue({ payload: {}, rows });
  const data = await (await GET(request())).json();
  expect(readDailyPrices).toHaveBeenCalledWith(["VNM", "SAB", "VNINDEX"], "2025-12-01", "2026-01-31");
  expect(data).toMatchObject({ storage: "database", rows });
});

it("uses only requested prices and the benchmark from CSV during a database outage", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new Error("offline")));
  vi.mocked(readDailyPrices).mockRejectedValue(new Error("offline"));
  const data = await (await GET(request())).json();
  expect(data.source).toBe("local_fallback");
  expect(data.rows[0].prices).toEqual({ VNM: expect.any(Number), SAB: expect.any(Number), VNINDEX: expect.any(Number) });
  expect(data.rows.at(-1).date <= "2026-01-31").toBe(true);
});

it("normalizes flat price rows returned by older backend versions", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ rows: [{ date: "2025-12-31", VNM: 60 }] })));
  const data = await (await GET(request())).json();
  expect(data.rows[0]).toEqual({ date: "2025-12-31", prices: { VNM: 60 } });
});
