import { afterEach, describe, expect, it, vi } from "vitest";
import { readMarketSnapshot } from "@/app/api/data-sync/market-snapshot";
import { NextRequest } from "next/server";
import { GET as universe } from "@/app/api/universe/route";
import { GET as latest, POST as refresh } from "@/app/api/data-sync/route";
import { POST as optimize } from "@/app/api/portfolio/optimize/route";

vi.mock("@/app/api/data-sync/market-snapshot", () => ({ readMarketSnapshot: vi.fn(async () => null) }));

afterEach(() => {
  vi.mocked(readMarketSnapshot).mockReset();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

const limited = (seconds = "30") => new Response("Too Many Requests", {
  status: 429, headers: { "Retry-After": seconds },
});

describe("backend throttling", () => {
  it("uses marked snapshots without retrying automatic reads", async () => {
    const fetch = vi.fn(() => Promise.resolve(limited()));
    vi.stubGlobal("fetch", fetch);
    const page = await universe(new NextRequest("http://localhost/api/universe?limit=200"));
    expect(await page.json()).toMatchObject({ source: "local_fallback", items: expect.any(Array) });
    expect(await (await latest()).json()).toMatchObject({ source: "local_fallback" });
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it("returns the shared DB snapshot on 429 without claiming a fresh scan", async () => {
    vi.stubGlobal("fetch", vi.fn(() => Promise.resolve(limited())));
    const snapshot = { fetchedAt: "2099-12-22T17:51:26+07:00", storage: "database", prices: {}, fundamentals: {} };
    vi.mocked(readMarketSnapshot).mockResolvedValue(snapshot);
    expect(await (await latest()).json()).toEqual(snapshot);
    const response = await refresh();
    expect(response.status).toBe(429);
    expect(response.headers.get("retry-after")).toBe("30");
    expect((await response.json()).snapshot).toEqual(snapshot);
  });

  it("preserves a long retry delay and never reports a successful refresh or filtered page", async () => {
    const fetch = vi.fn(() => Promise.resolve(limited()));
    vi.stubGlobal("fetch", fetch);
    for (const response of [await refresh(), await universe(new NextRequest("http://localhost/api/universe?limit=200&q=VNM"))]) {
      expect(response.status).toBe(429);
      expect(response.headers.get("retry-after")).toBe("30");
      expect((await response.json()).detail).toContain("30 giây");
    }
    expect(fetch).toHaveBeenCalledTimes(2);
  });

  it("never replays an optimization without another button click", async () => {
    const fetch = vi.fn().mockResolvedValue(limited("2"));
    vi.stubGlobal("fetch", fetch);
    const result = await optimize(new Request("http://localhost/api/portfolio/optimize", { method: "POST", body: "{}" }));
    expect(result.status).toBe(429);
    expect(result.headers.get("retry-after")).toBe("2");
    expect(fetch).toHaveBeenCalledTimes(1);
  });

  it("distinguishes optimizer timeout from backend unavailability", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new DOMException("timeout", "TimeoutError")));
    const result = await optimize(new Request("http://localhost/api/portfolio/optimize", { method: "POST", body: "{}" }));
    expect(result.status).toBe(504);
    expect((await result.json()).detail).toContain("90 giây");
  });

  it.each([502, 503])("shows the last DB snapshot on refresh failure %i", async (status) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(Response.json({ detail: { message: "Thiếu giá" } }, { status })));
    const snapshot = { fetchedAt: "2026-01-01T00:00:00Z", storage: "database" };
    vi.mocked(readMarketSnapshot).mockResolvedValue(snapshot);
    const response = await refresh();
    expect(response.status).toBe(status);
    expect(await response.json()).toEqual({ detail: { message: "Thiếu giá" }, snapshot });
  });

  it("does not repeat a refresh on network failure", async () => {
    const fetch = vi.fn().mockRejectedValue(new Error("offline"));
    vi.stubGlobal("fetch", fetch);
    expect((await refresh()).status).toBe(503);
    expect(fetch).toHaveBeenCalledTimes(1);
  });
});
