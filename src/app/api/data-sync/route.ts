import { readMarketSnapshot } from "./market-snapshot";
import { fetchBackend } from "@/app/api/_lib/backend-fetch";
import { NextResponse } from "next/server";
import { forwardBackendResponse } from "@/app/api/_lib/backend-response";
import localSnapshot from "../../../../data/latest_financial_data.json";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

async function snapshotFallback() {
  try {
    const snapshot = await readMarketSnapshot();
    if (snapshot) {
      return snapshot;
    }
  } catch {
    console.warn("Market DB read failed, using bundled financial snapshot");
  }
  return {
    ...localSnapshot,
    status: "ready",
    storage: "file",
    canRefresh: true,
    source: "local_fallback",
  };
}

export async function GET() {
  try {
    const response = await fetchBackend("/api/v1/data/latest", { cache: "no-store", signal: AbortSignal.timeout(10_000) });
    if (response.status === 429 || response.status >= 500) return NextResponse.json(await snapshotFallback());
    return forwardBackendResponse(response);
  } catch {
    return NextResponse.json(await snapshotFallback());
  }
}

export async function POST() {
  try {
    const response = await fetchBackend("/api/v1/data/refresh", {
      method: "POST",
      cache: "no-store",
      signal: AbortSignal.timeout(180_000),
    });
    if (!response.ok) {
      const error = await forwardBackendResponse(response);
      const snapshot = await snapshotFallback();
      return NextResponse.json(
        { ...await error.json(), snapshot },
        { status: error.status, headers: error.headers },
      );
    }
    return forwardBackendResponse(response);
  } catch {
    return NextResponse.json({
      detail: "Không nhận được xác nhận từ dịch vụ quét dữ liệu.",
      snapshot: await snapshotFallback(),
    }, { status: 503 });
  }
}
