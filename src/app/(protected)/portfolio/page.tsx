import type { Metadata } from "next";
import { PortfolioBuilder } from "@/components/portfolio/PortfolioBuilder";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getFinancialEngineData } from "@/lib/financial-engine";
import { getOsintPeriod } from "@/lib/osint-period";

export const metadata: Metadata = { title: "Tạo danh mục đầu tư | QuantumRegTech" };

export default async function PortfolioPage() {
  const data = await getFinancialEngineData().catch((error: unknown) => error instanceof Error ? error : new Error("Không kết nối được dịch vụ dữ liệu."));
  if (data instanceof Error) {
    return <Card><CardHeader><CardTitle>Chưa tải được dữ liệu danh mục</CardTitle><CardDescription>{data.message}</CardDescription></CardHeader></Card>;
  }
  // Chỉ gửi xuống trình duyệt các trường trang Danh mục dùng (154 mã × 6 kỳ).
  const records = data.records.map(({ dataYear, forecastYear, ticker, decisionDate, financialPeriod, calculated }) => ({
    dataYear, forecastYear, ticker, decisionDate, financialPeriod,
    calculated: {
      altman: calculated.altman, returns: calculated.returns,
      osint: { ...calculated.osint, events: calculated.osint.events.map(({ decisionYear, forecastYear: fy, level, entity, summary, sourceUrl }) => ({ decisionYear, forecastYear: fy, level, entity, summary, sourceUrl })) },
      esg: { pillars: calculated.esg.pillars, total: calculated.esg.total, sourceYear: calculated.esg.sourceYear },
    },
  }));
  const companies = Object.fromEntries(Object.entries(data.companies).map(([ticker, c]) => [ticker, { name: c.shortName || c.name, industryGroup: c.industryGroup ?? "Khác", dataset: c.dataset }]));
  return <PortfolioBuilder records={records} companies={companies} penaltyTable={data.penaltyTable} osintPeriod={getOsintPeriod()} />;
}
