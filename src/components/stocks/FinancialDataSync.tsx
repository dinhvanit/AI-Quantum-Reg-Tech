"use client";

import { useEffect, useRef, useState } from "react";
import { ExternalLink, LoaderCircle, RefreshCw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { formatNumber } from "@/lib/format";
import { apiErrorDetail } from "@/lib/api-error";

type FinancialItem = { code?: string | null; label: string; value: string | number; unit?: string | null };
type TickerFinancials = { period: string | null; reportDate: string | null; items: FinancialItem[]; recordCount: number };
type SyncSnapshot = {
  source?: string;
  status?: string;
  provider?: string;
  fetchedAt?: string | null;
  storage?: string;
  canRefresh?: boolean;
  sourceUrl?: string;
  prices?: Record<string, { date: string; close: number }>;
  fundamentals?: Record<string, TickerFinancials>;
  fundamentalFailures?: { ticker: string; error: string }[];
  /** Mã lấy giá từ nguồn dự phòng Simplize khi VNDirect không truy cập được. */
  priceFallback?: { provider: string; tickers: string[] } | null;
};

const dateLabel = (value?: string | null) => value ? new Date(value).toLocaleDateString("vi-VN") : "—";
const dateTimeLabel = (value?: string | null) => value ? new Date(value).toLocaleString("vi-VN") : "—";
const periodLabel = (value?: string | null) => {
  if (!value) return "Chưa có báo cáo";
  const date = new Date(`${value}T00:00:00`);
  const quarter = Math.ceil((date.getMonth() + 1) / 3);
  return `Q${quarter}/${date.getFullYear()}`;
};
const amountLabel = (value: string | number, unit?: string | null) => {
  const parsed = typeof value === "number" ? value : Number(value);
  return Number.isFinite(parsed) ? `${formatNumber(parsed, 2)}${unit ? ` ${unit}` : ""}` : `${value}${unit ? ` ${unit}` : ""}`;
};

const ITEM_DESCRIPTIONS: [RegExp, string][] = [
  [/tien va tuong duong tien|cash and cash equivalents/, "Tiền sẵn có hoặc gần như tiền; chỉ báo thanh khoản tức thời."],
  [/tai san ngan han|current assets/, "Tài sản dự kiến chuyển thành tiền hoặc sử dụng trong chu kỳ kinh doanh/ngắn hạn; dùng trong tỷ số thanh khoản."],
  [/tong cong tai san|tong tai san|total assets/, "Tổng nguồn lực kế toán của doanh nghiệp; thường là mẫu số ROA và các tỷ số quy mô."],
  [/no ngan han|current liabilities/, "Nghĩa vụ đến hạn trong ngắn hạn; so với tài sản ngắn hạn để đánh giá khả năng thanh toán."],
  [/no phai tra|tong no|total liabilities/, "Tổng nghĩa vụ nợ; dùng đánh giá đòn bẩy và trong biến X4 của Altman Z hiện tại."],
  [/von chu so huu|owners equity|shareholders equity/, "Phần tài sản còn lại sau khi trừ nợ phải trả; là mẫu số của ROE khi dương và đủ lớn."],
  [/loi nhuan.*chua phan phoi|retained earnings/, "Lợi nhuận tích lũy chưa phân phối; là biến X2 trong Altman Z hiện tại."],
  [/doanh thu thuan|net revenue/, "Doanh thu sau giảm trừ; dùng tính tăng trưởng doanh thu, biên lợi nhuận và vòng quay tài sản."],
  [/gia von hang ban|cost of goods sold|cost of sales/, "Chi phí trực tiếp của hàng hóa/dịch vụ đã bán; kết hợp doanh thu để tính lợi nhuận gộp."],
  [/loi nhuan gop|gross profit/, "Doanh thu còn lại sau giá vốn; dùng tính biên lợi nhuận gộp."],
  [/chi phi lai vay|interest expense/, "Chi phí lãi của nợ vay; dùng tính khả năng trả lãi nếu kỳ và định nghĩa phù hợp."],
  [/loi nhuan truoc thue|profit before tax|income before tax/, "Lợi nhuận trước thuế; kết hợp lãi vay có thể làm proxy EBIT, nhưng cần ghi rõ giới hạn."],
  [/loi nhuan sau thue|net income|profit after tax/, "Lợi nhuận sau thuế; dùng trong ROA/ROE và phân tích khả năng sinh lời."],
  [/dong tien.*kinh doanh|cash flow from operating|net cash.*operating/, "Dòng tiền từ hoạt động kinh doanh; giúp kiểm tra lợi nhuận có chuyển thành tiền hay không."],
  [/dong tien.*dau tu|cash flow from investing/, "Dòng tiền đầu tư; cần tách mua tài sản, thoái vốn và các khoản đầu tư khác trước khi diễn giải."],
  [/dong tien.*tai chinh|cash flow from financing/, "Dòng tiền từ vay/trả nợ, phát hành vốn và cổ tức; cho thấy cách doanh nghiệp tài trợ hoạt động."],
  [/hang ton kho|inventories/, "Giá trị hàng tồn kho tại ngày chốt kỳ; có thể dùng theo dõi thanh khoản và vòng quay hàng tồn."],
  [/phai thu|accounts receivable|trade receivables/, "Khoản khách hàng còn nợ doanh nghiệp; cần xem tuổi nợ và dự phòng trước khi coi là tài sản thanh khoản."],
  [/khau hao|depreciation|amortization/, "Phân bổ giá trị tài sản theo thời gian; thường dùng khi tính EBITDA hoặc kiểm tra capex."],
  [/chi mua sam.*tai san|capital expenditure|capex/, "Tiền chi mua/xây dựng tài sản dài hạn; cần xác nhận dấu và mã dòng trước khi tính dòng tiền tự do."],
];

function normalizeLabel(label: string) {
  return label.toLocaleLowerCase("vi").normalize("NFD").replace(/\p{Diacritic}/gu, "").replace(/đ/g, "d");
}

const FINANCIAL_GROUPS = [
  { id: "balance", label: "Bảng cân đối kế toán", test: /tai san|asset|no phai tra|liabilit|von chu so huu|von gop|paid-in capital|shareholders? equity|owners equity|hang ton kho|inventor|phai thu|receivable|tien va tuong duong tien|cash and cash equivalents|ty gia|exchange differences/ },
  { id: "income", label: "Kết quả kinh doanh", test: /doanh thu|revenue|sales|gia von|cost of|loi nhuan|profit|income|lai.?lo|chi phi|expense|thu nhap|tax|thue|eps|earnings per share/ },
  { id: "cashflow", label: "Lưu chuyển tiền tệ", test: /dong tien|cash flow|cashflow|luu chuyen tien/ },
] as const;

function groupFinancialItems(items: FinancialItem[]) {
  const grouped = new Map<string, FinancialItem[]>([
    ...FINANCIAL_GROUPS.map(({ id }) => [id, []] as [string, FinancialItem[]]),
    ["other", []],
  ]);
  for (const item of items) {
    const normalized = normalizeLabel(item.label);
    const group = FINANCIAL_GROUPS.find(({ test }) => test.test(normalized));
    grouped.get(group?.id ?? "other")?.push(item);
  }
  return [
    ...FINANCIAL_GROUPS.map(({ id, label }) => ({ id, label, items: grouped.get(id) ?? [] })),
    { id: "other", label: "Chỉ tiêu khác", items: grouped.get("other") ?? [] },
  ].filter((group) => group.items.length > 0);
}

function describeFinancialItem(label: string) {
  const normalized = normalizeLabel(label);
  return ITEM_DESCRIPTIONS.find(([pattern]) => pattern.test(normalized))?.[1];
}

async function loadSnapshot(signal?: AbortSignal): Promise<SyncSnapshot> {
  const response = await fetch("/api/data-sync", { cache: "no-store", signal });
  const payload = await response.json();
  if (!response.ok) throw new Error(apiErrorDetail(payload.detail, "Không tải được dữ liệu cập nhật."));
  return payload;
}

export function FinancialDataSync({ tickers }: { tickers: string[] }) {
  const [snapshot, setSnapshot] = useState<SyncSnapshot | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const initialRequest = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    initialRequest.current = controller;
    void loadSnapshot(controller.signal)
      .then((data) => { if (!controller.signal.aborted) setSnapshot(data); })
      .catch((reason) => {
        if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : "Không tải được dữ liệu cập nhật.");
      });
    return () => controller.abort();
  }, []);

  async function refresh() {
    initialRequest.current?.abort();
    setLoading(true);
    setError("");
    try {
      const response = await fetch("/api/data-sync", { method: "POST" });
      const payload = await response.json();
      if (!response.ok && payload.snapshot) {
        const latest = payload.snapshot as SyncSnapshot;
        setSnapshot((current) => current?.storage === "database" && latest.storage !== "database" ? current : latest);
        throw new Error(`Chưa xác nhận được lần cập nhật mới. ${apiErrorDetail(payload.detail, "Vui lòng thử lại sau.")}`);
      }
      if (!response.ok) throw new Error(apiErrorDetail(payload.detail, "Không đồng bộ được dữ liệu mới."));
      setSnapshot(await loadSnapshot());
      if (payload.storage === "file") setError("Dữ liệu mới chỉ được lưu vào file. Máy chủ chưa bật ghi vào DB.");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Không đồng bộ được dữ liệu mới.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <Card>
      <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <CardTitle>Dữ liệu tài chính mới nhất</CardTitle>
          <CardDescription>Giá điều chỉnh và báo cáo doanh nghiệp từ VNDirect; giá dự phòng từ Simplize khi VNDirect không truy cập được.</CardDescription>
        </div>
        <Button onClick={refresh} disabled={loading || snapshot?.canRefresh === false} title={snapshot?.canRefresh === false ? "Dữ liệu được đồng bộ từ tool crawl local vào DB" : undefined}>
          {loading ? <LoaderCircle className="mr-2 size-4 animate-spin" /> : <RefreshCw className="mr-2 size-4" />}
          {snapshot?.canRefresh === false ? "Đồng bộ từ tool local" : loading ? "Đang cập nhật…" : "Cập nhật dữ liệu"}
        </Button>
      </CardHeader>
      <CardContent className="space-y-3">
        {snapshot?.source === "local_fallback" && <p role="status" className="text-xs text-muted-foreground">Đang hiển thị bản dự phòng. Chưa xác nhận được dữ liệu mới nhất từ máy chủ.</p>}
        {snapshot?.fetchedAt && <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
          <Badge variant="outline">Đã cập nhật {dateTimeLabel(snapshot.fetchedAt)}</Badge>
          {snapshot.storage === "database" && <Badge variant="outline">Đọc từ DB</Badge>}
          {snapshot.priceFallback?.tickers.length ? <Badge variant="outline" title={snapshot.priceFallback.tickers.join(", ")}>Giá dự phòng {snapshot.priceFallback.provider}: {snapshot.priceFallback.tickers.length} mã</Badge> : null}
          {snapshot.sourceUrl && <a className="inline-flex items-center gap-1 underline underline-offset-2" href={snapshot.sourceUrl} target="_blank" rel="noreferrer">Nguồn dữ liệu <ExternalLink className="size-3" /></a>}
        </div>}
        {error && <p role="alert" className="rounded-md bg-destructive/10 px-3 py-2 text-sm text-destructive">{error}</p>}
        {snapshot?.canRefresh === false && <p className="text-xs text-muted-foreground">Dữ liệu giá và báo cáo được ghi vào DB bởi tool crawl local; production chỉ đọc, không quét VNDirect trực tiếp.</p>}
        {!snapshot?.fetchedAt && !loading && !error && <p className="text-sm text-muted-foreground">{snapshot?.canRefresh === false ? "Chưa có dữ liệu trong DB. Hãy chạy tool crawl local để ghi dữ liệu." : "Chưa có dữ liệu đồng bộ. Bấm “Cập nhật dữ liệu” để tải giá và báo cáo mới nhất."}</p>}
        {snapshot?.fetchedAt && <div className="overflow-x-auto rounded-lg border">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead><tr className="border-b bg-muted/30 text-xs text-muted-foreground"><th className="p-3">Mã</th><th className="p-3">Giá đóng cửa điều chỉnh</th><th className="p-3">Ngày giá</th><th className="p-3">Kỳ báo cáo mới nhất</th><th className="p-3">Số chỉ tiêu</th></tr></thead>
            <tbody>{tickers.map((ticker) => {
              const price = snapshot.prices?.[ticker];
              const financials = snapshot.fundamentals?.[ticker];
              return <tr key={ticker} className="border-b last:border-0">
                <td className="p-3 font-semibold">{ticker}</td>
                <td className="p-3 font-mono">{price ? `${formatNumber(price.close * 1000, 0)} ₫` : "—"}</td>
                <td className="p-3">{dateLabel(price?.date)}</td>
                <td className="p-3">{periodLabel(financials?.period)}</td>
                <td className="p-3">{financials?.items.length ? <details>
                  <summary className="cursor-pointer text-primary">{financials.items.length} chỉ tiêu</summary>
                  <div className="mt-2 min-w-[300px] space-y-2">
                    {groupFinancialItems(financials.items).map((group) => <details key={group.id} className="rounded-md border bg-muted/10">
                      <summary className="cursor-pointer px-3 py-2 text-xs font-semibold">{group.label}<span className="ml-2 font-normal text-muted-foreground">{group.items.length}</span></summary>
                      <div className="border-t px-3">
                        <div className="flex justify-between gap-4 border-b py-1.5 text-[10px] font-medium text-muted-foreground"><span>Tên chỉ tiêu · mã VNDirect</span><span>Giá trị</span></div>
                        {group.items.map((item) => {
                          const description = describeFinancialItem(item.label);
                          return <div key={`${item.code ?? ""}:${item.label}`} className="flex items-start justify-between gap-4 border-b py-2 last:border-0">
                            <span className="min-w-0"><span className="text-xs font-medium">{item.label}</span>{item.code && <span className="mt-0.5 block font-mono text-[10px] text-muted-foreground">Mã VNDirect: {item.code}</span>}{description && <span className="mt-0.5 block text-[10px] leading-relaxed text-muted-foreground">{description}</span>}</span>
                            <span className="shrink-0 text-right font-mono text-xs">{amountLabel(item.value, item.unit)}</span>
                          </div>;
                        })}
                      </div>
                    </details>)}
                  </div>
                </details> : <span className="text-muted-foreground">Chưa có</span>}</td>
              </tr>;
            })}</tbody>
          </table>
        </div>}
        {snapshot?.fundamentalFailures?.length ? <p className="text-xs text-muted-foreground">Một số báo cáo chưa tải được: {snapshot.fundamentalFailures.map((item) => item.ticker).join(", ")}.</p> : null}
      </CardContent>
    </Card>
  );
}
