"use client";

import dynamic from "next/dynamic";
import { Skeleton } from "@/components/ui/skeleton";

/*
 * ECharts là thư viện nặng: chỉ tải mã biểu đồ khi trang cần, sau khi phần nội dung chính đã hiển thị.
 * Khung chờ có đúng chiều cao biểu đồ để không gây nhảy bố cục (CLS).
 */
export const ZScoreGauge = dynamic(() => import("./ZScoreGauge").then((m) => m.ZScoreGauge), {
  ssr: false,
  loading: () => <Skeleton className="mx-auto h-[220px] w-full max-w-sm rounded-2xl" />,
});

export const EsgRadar = dynamic(() => import("./EsgRadar").then((m) => m.EsgRadar), {
  ssr: false,
  loading: () => <Skeleton className="h-[240px] w-full rounded-2xl" />,
});

export const PortfolioGrowth = dynamic(() => import("@/components/portfolio/PortfolioGrowth").then((m) => m.PortfolioGrowth), {
  ssr: false,
  loading: () => <Skeleton className="h-[420px] w-full rounded-2xl" />,
});
