import { retrySeconds } from "./backend-fetch";
import { NextResponse } from "next/server";

/** Keep the browser API contract JSON even when an upstream service returns HTML/text. */
export async function forwardBackendResponse(response: Response) {
  if (response.status === 429) {
    const seconds = retrySeconds(response);
    const wait = seconds ? `Vui lòng thử lại sau ${seconds} giây.` : "Vui lòng thử lại sau.";
    return NextResponse.json(
      { detail: `Dịch vụ đang giới hạn số lượt yêu cầu. ${wait}` },
      { status: 429, headers: seconds === null ? {} : { "Retry-After": String(seconds) } },
    );
  }
  const body = await response.text();
  const contentType = response.headers.get("content-type") ?? "";
  if (!body) return NextResponse.json({}, { status: response.status });

  try {
    const payload: unknown = JSON.parse(body);
    return NextResponse.json(payload, { status: response.status });
  } catch {
    const message = response.ok
      ? "Dịch vụ backend trả về dữ liệu không hợp lệ."
      : `Dịch vụ backend gặp lỗi HTTP ${response.status}${contentType.includes("text/html") ? "." : ". Vui lòng thử lại sau."}`;
    return NextResponse.json({ detail: message }, { status: response.ok ? 502 : response.status });
  }
}
