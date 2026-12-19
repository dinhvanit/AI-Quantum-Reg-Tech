import Link from "next/link";
import { Leaf } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { formatNumber } from "@/lib/format";
import { groupByIndustry } from "@/lib/industry";
import { DashboardCard } from "./DashboardCard";
import type { CompanyOverview } from "@/lib/overview";

/**
 * ESGi là phân vị TRONG nhóm ngành, nên không so sánh điểm giữa các nhóm.
 * Mỗi nhóm hiển thị doanh nghiệp có ESGi cao nhất trong nhóm đó.
 */
export function EsgCard({ items }: { items: CompanyOverview[] }) {
  const groups = groupByIndustry(items);
  return (
    <DashboardCard
      title="Phân tích ESG theo ngành"
      description="Doanh nghiệp dẫn đầu ESGi trong từng nhóm ngành (thang 0–1, xếp hạng trong nhóm)"
      action={
        <Badge variant="secondary" className="h-auto px-2 py-0.5 text-[10px] font-semibold">
          <Leaf /> Rủi ro tẩy xanh: chưa đánh giá
        </Badge>
      }
    >
      <ul className="flex flex-1 flex-col gap-2">
        {groups.map(([group, members]) => {
          const top = members.reduce((best, item) => (item.esg.esgScore > best.esg.esgScore ? item : best));
          return (
            <li key={group}>
              <Link
                href={`/company/${top.company.ticker}`}
                className="-mx-2 grid grid-cols-[minmax(0,1fr)_3rem_5rem_3.5rem] items-center gap-2 rounded-lg px-2 py-1 text-xs transition-colors hover:bg-muted/60"
                title={`${top.company.name} · ESGi = ${formatNumber(top.esg.esgScore, 4)} (hạng 1/${members.length} trong nhóm)`}
              >
                <span className="truncate text-muted-foreground">{group}</span>
                <span className="font-semibold">{top.company.ticker}</span>
                <div className="h-2 overflow-hidden rounded-full bg-muted">
                  <div className="h-full rounded-full bg-primary" style={{ width: `${top.esg.esgScore * 100}%` }} />
                </div>
                <span className="text-right font-mono tabular">{formatNumber(top.esg.esgScore, 3)}</span>
              </Link>
            </li>
          );
        })}
      </ul>
      <p className="mt-3 border-t pt-3 text-[10px] text-muted-foreground">
        Trọng số chung 0,40E / 0,35S / 0,25G cho mọi ngành (trọng số riêng theo ngành chưa chốt). Bấm vào mã để xem 32 chỉ tiêu.
      </p>
    </DashboardCard>
  );
}
