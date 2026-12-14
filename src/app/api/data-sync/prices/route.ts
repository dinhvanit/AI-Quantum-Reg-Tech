import { backendUnavailable, forwardBackendResponse } from "@/app/api/_lib/backend-response";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";
export const maxDuration = 60;

const API_URL = process.env.QUANTUM_API_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export async function GET(request: Request) {
  try {
    const query = new URL(request.url).searchParams.toString();
    const response = await fetch(`${API_URL}/api/v1/data/prices/daily?${query}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(55_000),
    });
    return forwardBackendResponse(response);
  } catch (error) {
    return backendUnavailable(error, "Không tải được chuỗi giá.");
  }
}
