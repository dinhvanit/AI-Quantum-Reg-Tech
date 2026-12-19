"use client";

import Link from "next/link";

/** Lỗi ở layout gốc (không dùng được component/CSS của ứng dụng): trang tối giản có nút về trang chủ. */
export default function GlobalError({ retry }: { error: Error & { digest?: string }; retry: () => void }) {
  return (
    <html lang="vi">
      <body style={{ fontFamily: "system-ui, sans-serif", display: "grid", placeItems: "center", minHeight: "100vh", margin: 0 }}>
        <div style={{ textAlign: "center", padding: 24 }}>
          <p style={{ fontWeight: 600 }}>Ứng dụng gặp lỗi</p>
          <p style={{ fontSize: 13, opacity: 0.7 }}>Thử tải lại trang hoặc quay về trang chủ.</p>
          <div style={{ display: "flex", gap: 8, justifyContent: "center", marginTop: 12 }}>
            <button type="button" onClick={() => retry()} style={{ padding: "6px 12px" }}>Thử lại</button>
            <Link href="/" style={{ padding: "6px 12px" }}>Về trang chủ</Link>
          </div>
        </div>
      </body>
    </html>
  );
}
