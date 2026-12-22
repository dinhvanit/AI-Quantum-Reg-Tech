import { fetchBackend } from "@/app/api/_lib/backend-fetch";
import { NextResponse } from "next/server";
import { forwardBackendResponse } from "@/app/api/_lib/backend-response";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await request.text();
  try {
    const response = await fetchBackend("/api/v1/portfolio/optimize", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body,
      cache: "no-store",
      signal: AbortSignal.timeout(30_000),
    });
    return forwardBackendResponse(response);
  } catch (error) {
    const detail = error instanceof Error ? error.message : "Backend không phản hồi";
    return NextResponse.json({ detail: `Không kết nối được dịch vụ tối ưu danh mục. (${detail})` }, { status: 503 });
  }
}
