import { auth } from "@/auth";
import { NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const API_URL = process.env.QUANTUM_API_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";

export async function POST(request: Request) {
  const session = await auth();
  if (!session?.user) return NextResponse.json({ detail: "Vui lòng đăng nhập để dùng trợ lý." }, { status: 401 });

  const body = await request.json().catch(() => null) as {
    provider?: unknown;
    messages?: unknown;
  } | null;
  if (!body || !["auto", "gemini", "groq"].includes(String(body.provider)) || !Array.isArray(body.messages)) {
    return NextResponse.json({ detail: "Yêu cầu trò chuyện không hợp lệ." }, { status: 400 });
  }
  if (body.messages.length < 1 || body.messages.length > 20) {
    return NextResponse.json({ detail: "Lịch sử hội thoại vượt giới hạn cho phép." }, { status: 413 });
  }

  try {
    const response = await fetch(`${API_URL}/api/v1/chatbot/chat`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
      signal: AbortSignal.timeout(45_000),
    });
    const payload = await response.json().catch(() => ({ detail: "Trợ lý không trả về nội dung hợp lệ." }));
    return NextResponse.json(payload, { status: response.status, headers: { "Cache-Control": "no-store" } });
  } catch {
    return NextResponse.json({ detail: "Không kết nối được dịch vụ trợ lý. Kiểm tra backend rồi thử lại." }, { status: 503 });
  }
}
