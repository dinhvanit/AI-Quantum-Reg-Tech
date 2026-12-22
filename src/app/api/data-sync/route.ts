import { NextResponse } from "next/server";
import { forwardBackendResponse } from "@/app/api/_lib/backend-response";
import localSnapshot from "../../../../data/latest_financial_data.json";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const API_URL = process.env.QUANTUM_API_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";
const RETRY_DELAYS_MS = [600, 1800];
const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

async function fetchBackend(path: string, init: RequestInit, retryNetworkErrors: boolean) {
  let lastError: unknown;
  for (let attempt = 0; attempt <= RETRY_DELAYS_MS.length; attempt += 1) {
    try {
      const response = await fetch(`${API_URL}${path}`, init);
      if (response.status !== 429 || attempt === RETRY_DELAYS_MS.length) return response;
    } catch (error) {
      lastError = error;
      if (!retryNetworkErrors || attempt === RETRY_DELAYS_MS.length) throw error;
    }
    await sleep(RETRY_DELAYS_MS[attempt] ?? 0);
  }
  throw lastError instanceof Error ? lastError : new Error("Backend không phản hồi");
}

function localSnapshotFallback() {
  return NextResponse.json({
    ...localSnapshot,
    status: "ready",
    storage: "file",
    canRefresh: true,
    source: "local_fallback",
  });
}

export async function GET() {
  try {
    const response = await fetchBackend("/api/v1/data/latest", { cache: "no-store", signal: AbortSignal.timeout(10_000) }, true);
    if (response.status === 429 || response.status >= 500) return localSnapshotFallback();
    return forwardBackendResponse(response);
  } catch {
    return localSnapshotFallback();
  }
}

export async function POST() {
  try {
    const response = await fetchBackend("/api/v1/data/refresh", {
      method: "POST",
      cache: "no-store",
      signal: AbortSignal.timeout(180_000),
    }, false);
    return forwardBackendResponse(response);
  } catch (error) {
    const detail = error instanceof Error ? error.message : "Backend không phản hồi";
    return NextResponse.json({ detail: `Không đồng bộ được dữ liệu tài chính. (${detail})` }, { status: 503 });
  }
}
