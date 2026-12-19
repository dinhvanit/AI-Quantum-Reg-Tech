"use client";

import { useEffect } from "react";
import { ErrorState } from "@/components/common/ErrorState";

/** Lỗi trong ứng dụng: giữ thanh bên/đầu trang, chỉ thay vùng nội dung. */
export default function AppError({ error, retry }: { error: Error & { digest?: string }; retry: () => void }) {
  useEffect(() => {
    console.error(error);
  }, [error]);
  return <ErrorState error={error} retry={retry} inApp />;
}
