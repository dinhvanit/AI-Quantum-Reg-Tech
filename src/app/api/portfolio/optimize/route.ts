import { fetchBackend } from "@/app/api/_lib/backend-fetch";
import { NextResponse } from "next/server";
import { forwardBackendResponse } from "@/app/api/_lib/backend-response";

export const maxDuration = 100;
export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function POST(request: Request) {
  const body = await request.text();
  const timeout = AbortSignal.timeout(90_000);
  try {
    const response = await fetchBackend("/api/v1/portfolio/optimize", {
      method: "POST",
      headers: { "content-type": "application/json" },
      body,
      cache: "no-store",
      signal: AbortSignal.any([request.signal, timeout]),
    }, { retryOn429: false });
    return forwardBackendResponse(response);
  } catch (error) {
    if (timeout.aborted || (error instanceof Error && error.name === "TimeoutError")) {
      return NextResponse.json({ detail: "Dịch vụ tối ưu chưa phản hồi sau 90 giây. Hãy thử lại hoặc giảm số mã ứng viên." }, { status: 504 });
    }
    const detail = error instanceof Error ? error.message : "Backend không phản hồi";
    return NextResponse.json({ detail: `Không kết nối được dịch vụ tối ưu danh mục. (${detail})` }, { status: 503 });
  }
}
