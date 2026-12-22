"use client";

import { useEffect, useMemo, useState } from "react";
import ReactEChartsCore from "echarts-for-react/lib/core";
import * as echarts from "echarts/core";
import { LineChart } from "echarts/charts";
import { GridComponent, LegendComponent, TooltipComponent } from "echarts/components";
import { CanvasRenderer } from "echarts/renderers";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatPct } from "@/lib/format";
import { apiErrorDetail } from "@/lib/api-error";
import { useCssVars } from "@/lib/use-css-vars";
import { SERIES_VARS, TOOLTIP_VARS, tooltipBase } from "@/components/charts/echarts-base";

echarts.use([LineChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer]);

const VARS = [...TOOLTIP_VARS, ...SERIES_VARS, "--muted-foreground", "--border"] as const;
const YTD_START = "2026-01-01";

type DailyPriceRow = { date: string; prices: Record<string, number | null> };
type DailyPriceResponse = {
  provider: string;
  source?: string;
  fetchedAt: string | null;
  priceThrough: Record<string, string | null>;
  rows: DailyPriceRow[];
};
type GrowthResult = {
  labels: string[];
  portfolio: number[];
  benchmark: number[];
  portfolioReturn: number;
  benchmarkReturn: number;
  pnl: number;
  maxDrawdown: number;
  baselineDate: string;
  throughDate: string;
  sessions: number;
};

const money = (amount: number) => new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 }).format(amount);
const shortDate = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString("vi-VN", { day: "2-digit", month: "2-digit" });

function calculateGrowth(rows: DailyPriceRow[], tickers: string[], weights: Record<string, number>, capital: number): GrowthResult {
  const commonRows = rows
    .filter((row) => tickers.every((ticker) => typeof row.prices[ticker] === "number" && (row.prices[ticker] as number) > 0)
      && typeof row.prices.VNINDEX === "number" && (row.prices.VNINDEX as number) > 0)
    .sort((a, b) => a.date.localeCompare(b.date));
  const baseline = commonRows.filter((row) => row.date < YTD_START).at(-1);
  if (!baseline) throw new Error("Thiếu phiên giá cuối năm 2025 đồng thời cho các mã đã chọn và VN-Index.");
  const ytdRows = commonRows.filter((row) => row.date >= YTD_START);
  if (!ytdRows.length) throw new Error("Chưa có phiên giá nào trong năm 2026 cho danh mục đã chọn.");

  const totalWeight = tickers.reduce((sum, ticker) => sum + (weights[ticker] ?? 0), 0);
  if (totalWeight <= 0) throw new Error("Danh mục chưa có tỷ trọng hợp lệ.");
  const normalized = Object.fromEntries(tickers.map((ticker) => [ticker, (weights[ticker] ?? 0) / totalWeight]));
  const chartRows = [baseline, ...ytdRows];
  const portfolio = chartRows.map((row) => 100 * tickers.reduce((sum, ticker) => {
    const start = baseline.prices[ticker] as number;
    const current = row.prices[ticker] as number;
    return sum + normalized[ticker] * current / start;
  }, 0));
  const benchmark = chartRows.map((row) => 100 * (row.prices.VNINDEX as number) / (baseline.prices.VNINDEX as number));
  let peak = portfolio[0];
  let maxDrawdown = 0;
  for (const value of portfolio) {
    peak = Math.max(peak, value);
    maxDrawdown = Math.min(maxDrawdown, value / peak - 1);
  }
  const lastPortfolioReturn = portfolio.at(-1)! / 100 - 1;
  const lastBenchmarkReturn = benchmark.at(-1)! / 100 - 1;
  return {
    labels: chartRows.map((row) => shortDate(row.date)),
    portfolio,
    benchmark,
    portfolioReturn: lastPortfolioReturn,
    benchmarkReturn: lastBenchmarkReturn,
    pnl: capital * lastPortfolioReturn,
    maxDrawdown,
    baselineDate: baseline.date,
    throughDate: ytdRows.at(-1)!.date,
    sessions: ytdRows.length,
  };
}

export function PortfolioGrowth({ tickers, weights, capital, usesEqualWeights, optimizerLabel = "Markowitz + ESG" }: { tickers: string[]; weights: Record<string, number>; capital: number; usesEqualWeights: boolean; optimizerLabel?: string }) {
  const colors = useCssVars(VARS);
  const [history, setHistory] = useState<{ key: string; data: DailyPriceResponse | null; error: string } | null>(null);
  const tickerKey = [...new Set(tickers)].sort().join(",");
  const current = history?.key === tickerKey ? history : null;
  const data = current?.data;
  const error = current?.error;
  const loading = Boolean(tickerKey && !current);

  useEffect(() => {
    if (!tickerKey) return;
    const controller = new AbortController();
    const query = new URLSearchParams({ tickers: tickerKey, start: "2025-12-01" });
    void fetch(`/api/data-sync/prices?${query}`, { cache: "no-store", signal: controller.signal })
      .then(async (response) => {
        const payload = await response.json();
        if (!response.ok) throw new Error(apiErrorDetail(payload.detail, "Không tải được dữ liệu giá ngày."));
        return payload as DailyPriceResponse;
      })
      .then((payload) => {
        if (!controller.signal.aborted) setHistory({ key: tickerKey, data: payload, error: "" });
      })
      .catch((reason: unknown) => {
        if (!controller.signal.aborted) {
          setHistory({ key: tickerKey, data: null, error: reason instanceof Error ? reason.message : "Không tải được dữ liệu giá ngày." });
        }
      });
    return () => controller.abort();
  }, [tickerKey]);

  const growth = useMemo(() => {
    if (!data || !tickerKey) return null;
    try {
      return { result: calculateGrowth(data.rows, tickerKey.split(","), weights, capital), error: "" };
    } catch (reason) {
      return { result: null, error: reason instanceof Error ? reason.message : "Không tính được đường tăng trưởng." };
    }
  }, [data, tickerKey, weights, capital]);

  const option = useMemo(() => {
    if (!colors || !growth?.result) return null;
    const result = growth.result;
    return {
      color: [colors["--chart-1"], colors["--chart-2"]],
      animation: false,
      grid: { left: 52, right: 18, top: 42, bottom: 34, containLabel: false },
      legend: { top: 4, textStyle: { color: colors["--muted-foreground"], fontSize: 11 } },
      tooltip: { ...tooltipBase(colors), trigger: "axis", axisPointer: { type: "line" } },
      xAxis: {
        type: "category", boundaryGap: false, data: result.labels,
        axisLabel: { color: colors["--muted-foreground"], hideOverlap: true, fontSize: 10 },
        axisLine: { lineStyle: { color: colors["--border"] } },
      },
      yAxis: {
        type: "value", scale: false, name: "Mốc 100",
        axisLabel: { color: colors["--muted-foreground"], fontSize: 10, formatter: (value: number) => value.toFixed(0) },
        splitLine: { lineStyle: { color: colors["--border"], opacity: 0.55 } },
      },
      series: [
        { name: usesEqualWeights ? "Danh mục chia đều (buy-and-hold)" : `Danh mục tối ưu ${optimizerLabel} (buy-and-hold)`, type: "line", data: result.portfolio, showSymbol: false, smooth: 0.16, lineStyle: { width: 2.5 } },
        { name: "VN-Index", type: "line", data: result.benchmark, showSymbol: false, smooth: 0.12, lineStyle: { width: 1.8, type: "dashed" } },
      ],
    };
  }, [colors, growth, usesEqualWeights, optimizerLabel]);

  const result = growth?.result;
  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div className="space-y-1">
            <CardTitle>Đường tăng trưởng danh mục · 2026 YTD</CardTitle>
            <CardDescription>{usesEqualWeights ? "Chưa có kết quả tối ưu; biểu đồ tạm chia đều vốn trên các mã đang chọn." : `Biểu đồ tự dùng tỷ trọng tối ưu ${optimizerLabel} đã tính cho các mã đang chọn.`} Mô phỏng buy-and-hold so với VN-Index; cả hai chỉ số chuẩn hóa về 100 tại phiên cuối năm 2025.</CardDescription>
          </div>
          {result && <Badge variant="outline">Giá đến {new Date(`${result.throughDate}T00:00:00`).toLocaleDateString("vi-VN")}</Badge>}
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {error && <p role="status" className="rounded-md border border-dashed px-3 py-5 text-center text-sm text-muted-foreground">{error} Vào trang Danh sách mã và bấm “Cập nhật dữ liệu” để tải chuỗi giá ngày.</p>}
        {loading && <p role="status" className="py-12 text-center text-sm text-muted-foreground">Đang tải giá cổ phiếu và VN-Index…</p>}
        {!loading && !error && growth?.error && <p role="status" className="rounded-md border border-dashed px-3 py-5 text-center text-sm text-muted-foreground">{growth.error}</p>}
        {!loading && !error && result && <>
          <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            <GrowthMetric label="Lợi suất mô phỏng" value={formatPct(result.portfolioReturn, 2)} positive={result.portfolioReturn >= 0} />
            <GrowthMetric label="Lãi/lỗ trên vốn nhập" value={`${result.pnl >= 0 ? "+" : "−"}${money(Math.abs(result.pnl))} ₫`} positive={result.pnl >= 0} />
            <GrowthMetric label="VN-Index cùng kỳ" value={formatPct(result.benchmarkReturn, 2)} positive={result.benchmarkReturn >= 0} />
            <GrowthMetric label="Sụt giảm tối đa" value={formatPct(result.maxDrawdown, 2)} positive={false} />
          </div>
          {option && <ReactEChartsCore echarts={echarts} option={option} notMerge style={{ height: 340, width: "100%" }} opts={{ renderer: "canvas" }} aria-label="Đường tăng trưởng mô phỏng của danh mục so với VN-Index từ đầu năm 2026" />}
          <p className="text-[11px] text-muted-foreground">
            Mốc giá {new Date(`${result.baselineDate}T00:00:00`).toLocaleDateString("vi-VN")} · {result.sessions} phiên 2026 · {data?.provider ?? "VNDirect"}{data?.source === "local_fallback" ? " (bản dự phòng)" : ""}. Đây là mô phỏng {usesEqualWeights ? "chia đều các mã đang chọn do chưa có kết quả tối ưu" : `theo tỷ trọng tối ưu ${optimizerLabel} được tự áp dụng`}, giữ nguyên số lượng cổ phiếu từ đầu kỳ; chưa bao gồm phí/thuế và không phải lợi nhuận tài khoản thực.
          </p>
        </>}
        {!colors && !loading && !error && <div className="h-[340px]" />}
      </CardContent>
    </Card>
  );
}

function GrowthMetric({ label, value, positive }: { label: string; value: string; positive: boolean }) {
  return <div className="rounded-lg border p-3">
    <p className="text-xs text-muted-foreground">{label}</p>
    <p className={`mt-1 font-mono text-lg font-semibold tabular-nums ${positive ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600 dark:text-rose-400"}`}>{value}</p>
  </div>;
}
