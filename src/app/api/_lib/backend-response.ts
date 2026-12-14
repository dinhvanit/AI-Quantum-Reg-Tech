import { NextResponse } from "next/server";

/** Keep the browser API contract JSON even when an upstream service returns HTML/text. */
export async function forwardBackendResponse(response: Response) {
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
