import Link from "next/link";
import { notFound } from "next/navigation";
import { AlertTriangle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { EsgRadar } from "@/components/charts/EsgRadar";
import { ZScoreGauge } from "@/components/charts/ZScoreGauge";
import { InfoTip } from "@/components/common/InfoTip";
import { CompanyActions } from "@/components/company/CompanyActions";
import { EsgDisclosure } from "@/components/company/EsgDisclosure";
import { GreenwashingEvidence } from "@/components/company/GreenwashingEvidence";
import { OsintTimeline } from "@/components/company/OsintTimeline";
import { OsintScanner } from "@/components/company/OsintScanner";
import { RiskFormula } from "@/components/company/RiskFormula";
import { XTable } from "@/components/company/XTable";
import { DashboardCard } from "@/components/dashboard/DashboardCard";
import { ZoneBadge } from "@/components/dashboard/ZoneBadge";
import { GatewayBadge } from "@/components/layout/GatewayBadge";
import { getCompanies, getEsgIndicators, getMethodology } from "@/lib/api";
import { formatNumber, formatPct, formatText } from "@/lib/format";
import { getOverview } from "@/lib/overview";
import { ALTMAN_FORMULA, ALTMAN_MODEL_NOTE, GREENWASHING_LABEL, GREENWASHING_ZONE, ZONE_CLASS, zoneThresholdText } from "@/lib/risk";
import { TickerPicker } from "@/components/company/TickerPicker";
import { cn } from "@/lib/utils";
import { getOsintPeriod } from "@/lib/osint-period";

export async function generateStaticParams() {
  return (await getCompanies()).map((c) => ({ ticker: c.ticker }));
}

export async function generateMetadata(props: PageProps<"/company/[ticker]">) {
  const { ticker } = await props.params;
  return { title: `${ticker.toUpperCase()} – Tra cứu | QuantumRegTech` };
}

export default async function CompanyPage(props: PageProps<"/company/[ticker]">) {
  const { ticker } = await props.params;
  const [overview, companies, esgSet, method] = await Promise.all([getOverview(ticker), getCompanies(), getEsgIndicators(), getMethodology()]);
  if (!overview) notFound();

  const { company, zscore, esg, allEvents, posint, rfinTotal } = overview;
  const gw = esg.greenwashingRisk;
  const hasPillarScores = Object.values(esg.pillars).every((v) => typeof v === "number");
  const osintPeriod = getOsintPeriod();

  return (
    <div className="space-y-5">
      {/* Chọn nhanh DN */}
      <nav aria-label="Chọn doanh nghiệp" className="flex flex-wrap items-center justify-between gap-2">
        <TickerPicker current={company.ticker} basePath="/company" companies={companies} />
        <Link href="/stocks" className="text-xs font-medium text-primary hover:underline">Xem danh sách {companies.length} mã</Link>
      </nav>

      {/* Header DN */}
      <section className="flex flex-wrap items-start justify-between gap-4 rounded-2xl border bg-card p-5 shadow-sm">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center gap-2">
            <h2 className="font-mono text-2xl font-bold">{company.ticker}</h2>
            <ZoneBadge zone={zscore.zone} />
            <GatewayBadge gateway={1} />
          </div>
          <p className="text-sm font-medium">{company.name}</p>
          <p className="text-xs text-muted-foreground">
            Sàn {formatText(company.exchange)} · {company.industryGroup ? `Nhóm ${company.industryGroup} · ` : ""}Ngành {company.subsector} · Kỳ tài chính {zscore.financialPeriod ?? zscore.fiscalYear}
          </p>
          <dl className="flex flex-wrap gap-x-6 gap-y-1 pt-1 text-xs">
            <div>
              <dt className="text-muted-foreground">Lợi suất kỳ vọng (CAPM)</dt>
              <dd className="font-mono font-semibold tabular">{formatPct(company.expectedReturn)}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">β</dt>
              <dd className="font-mono font-semibold tabular">{formatNumber(company.beta, 3)}</dd>
            </div>
          </dl>
        </div>
        <CompanyActions ticker={company.ticker} />
      </section>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Z-Score */}
        <DashboardCard
          title="Sức khoẻ tài chính – Altman Z-Score"
          description={`Mô hình ${zscore.model} · RFin,Base = ${formatNumber(zscore.rfinBase)}`}
          action={
            <InfoTip label="Công thức Z">
              <span className="font-mono">{ALTMAN_FORMULA[zscore.model]}</span>
              <span>{zoneThresholdText(zscore.model)}</span>
              <span>{ALTMAN_MODEL_NOTE[zscore.model]}</span>
            </InfoTip>
          }
        >
          <ZScoreGauge z={zscore.z} model={zscore.model} />
          <p className="-mt-3 mb-3 text-center text-xs text-muted-foreground">
            Điểm Altman {zscore.model}: <span className="font-mono font-semibold text-foreground">{formatNumber(zscore.z)}</span>
          </p>
          <div className="mb-3 -mt-4 flex justify-center">
            <ZoneBadge zone={zscore.zone} className="text-xs" />
          </div>
          <XTable values={zscore} model={zscore.model} />
          {zscore.model === "Z″" && <p className="mt-2 text-[11px] text-muted-foreground">{ALTMAN_MODEL_NOTE["Z″"]}. Vốn chủ sở hữu = tổng tài sản − tổng nợ.</p>}
        </DashboardCard>

        {/* ESG */}
        <DashboardCard
          title="Điểm ESG"
          description={`ESGi xếp phân vị trong nhóm ${esg.peerGroup ?? "ngành"}${esg.peerCount ? ` (${esg.peerCount} DN)` : ""} · ${esgSet.indicators.length} chỉ tiêu ESG năm ${esgSet.year}`}
          action={
            gw === "TODO" ? (
              <Badge
                variant="outline"
                className="h-auto px-2 py-0.5 text-[10px]"
                title="Chưa có cặp bằng chứng đối chiếu tuyên bố ↔ dữ liệu ngoại cảnh cho doanh nghiệp này"
              >
                Rủi ro tẩy xanh: chưa đánh giá
              </Badge>
            ) : (
              <Badge
                variant="secondary"
                className={cn("h-auto px-2 py-0.5 text-[10px] font-semibold", ZONE_CLASS[GREENWASHING_ZONE[gw]].soft, ZONE_CLASS[GREENWASHING_ZONE[gw]].text)}
              >
                <AlertTriangle /> Rủi ro tẩy xanh: {GREENWASHING_LABEL[gw]}
              </Badge>
            )
          }
        >
          <div className="mb-4 flex items-baseline gap-2">
            <span className="font-mono text-3xl font-bold tabular">{formatNumber(esg.esgScore, 4)}</span>
            <span className="text-xs text-muted-foreground">ESGi (thang 0–1)</span>
            <InfoTip label="ESGi">Điểm ESG tổng hợp dùng trong hàm mục tiêu tối ưu danh mục (trọng số γ).</InfoTip>
          </div>
          {hasPillarScores && <EsgRadar pillars={esg.pillars} />}
          <EsgDisclosure set={esgSet} ticker={company.ticker} peers={companies.filter((c) => !company.industryGroup || c.industryGroup === company.industryGroup).map((c) => c.ticker)} />
        </DashboardCard>
      </div>

      {/* Bằng chứng tẩy xanh */}
      <DashboardCard
        title="Bằng chứng Tẩy xanh (Greenwashing)"
        description="Đối chiếu tuyên bố của doanh nghiệp với dữ liệu ngoại cảnh theo các bằng chứng hiện có."
      >
        <GreenwashingEvidence evidence={esg.evidence} />
      </DashboardCard>

      <div className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <DashboardCard title="Dòng thời gian OSINT" description="36 tháng gần nhất · chấm màu theo mức vi phạm" className="xl:col-span-2">
          <OsintTimeline events={allEvents} fromDate={osintPeriod.fromDate} toDate={osintPeriod.toDate} />
        </DashboardCard>

        <DashboardCard title="Tổng hợp rủi ro tài chính" description="Điểm rủi ro đưa vào mô hình tối ưu danh mục">
          <div className="flex flex-1 flex-col justify-center gap-4">
            <RiskFormula base={zscore.rfinBase} posint={posint} total={rfinTotal} />
            <p className="text-center text-[11px] text-muted-foreground">
              RFin,Base theo vùng Altman; POSINT lấy mức phạt cao nhất trong các sự kiện OSINT đang hiệu lực, không cộng dồn.
            </p>
          </div>
        </DashboardCard>
      </div>

      <DashboardCard title="Theo dõi sự kiện xử phạt" description="Chọn khoảng thời gian cần quét, tính đến hôm nay.">
        <OsintScanner
          ticker={company.ticker}
          fromDate={osintPeriod.fromDate}
          toDate={osintPeriod.toDate}
          rfinBase={zscore.rfinBase}
          workbookLevel={overview.events.reduce((max, event) => Math.max(max, event.severity), 0)}
          penaltyTable={method.penaltyTable}
          existingUrls={allEvents.map((event) => event.url)}
        />
      </DashboardCard>
    </div>
  );
}
