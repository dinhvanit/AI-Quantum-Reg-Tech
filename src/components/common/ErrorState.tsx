"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertTriangle, ArrowLeft, LayoutDashboard, RotateCcw } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";

/**
 * Màn hình lỗi dùng chung: luôn có đường thoát (thử lại, quay lại trang trước, về Tổng quan)
 * để người dùng không bị kẹt khi một lớp dữ liệu lỗi.
 */
export function ErrorState({ error, retry }: { error: Error & { digest?: string }; retry?: () => void }) {
  const router = useRouter();
  const offline = typeof navigator !== "undefined" && !navigator.onLine;
  return (
    <div role="alert" className="flex min-h-[50vh] flex-col items-center justify-center gap-3 px-4 py-16 text-center">
      <AlertTriangle className="size-8 text-risk-distress" />
      <p className="text-sm font-semibold">Không tải được dữ liệu</p>
      <p className="max-w-md text-xs text-muted-foreground">
        {offline
          ? "Thiết bị đang mất kết nối mạng. Kiểm tra mạng rồi thử lại."
          : "Đã xảy ra lỗi khi gọi lớp dữ liệu (máy chủ phân tích có thể đang khởi động lại, mất khoảng 1 phút). Thử lại hoặc quay về trang khác."}
      </p>
      {error.digest && <p className="font-mono text-[10px] text-muted-foreground">Mã lỗi: {error.digest}</p>}
      <div className="mt-2 flex flex-wrap items-center justify-center gap-2">
        {retry && <Button size="sm" onClick={() => retry()}><RotateCcw /> Thử lại</Button>}
        <Button size="sm" variant="outline" onClick={() => router.back()}><ArrowLeft /> Quay lại</Button>
        <Link href="/tong-quan" className={buttonVariants({ size: "sm", variant: "outline" })}><LayoutDashboard /> Về Tổng quan</Link>
      </div>
    </div>
  );
}
