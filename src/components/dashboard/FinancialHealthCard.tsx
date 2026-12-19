import Link from "next/link";
import { ShieldCheck } from "lucide-react";
import { groupByIndustry } from "@/lib/industry";
import { ZONE_CLASS, ZONE_LABEL } from "@/lib/risk";
import type { AltmanZone } from "@/lib/types";
import { cn } from "@/lib/utils";
import { DashboardCard } from "./DashboardCard";
import type { CompanyOverview } from "@/lib/overview";

const ZONES: AltmanZone[] = ["safe", "grey", "distress"];

/** Phân bố vùng Altman theo nhóm ngành (Z gốc cho sản xuất, Z″ cho ngành không sản xuất). */
export function FinancialHealthCard({ items }: { items: CompanyOverview[] }) {
  const groups = groupByIndustry(items);
  const z2 = items.filter((i) => i.zscore.model === "Z″").length;
  return (
    <DashboardCard
      title="Sức khoẻ tài chính theo ngành"
      description={`Số doanh nghiệp theo vùng Altman · ${items.length - z2} mã dùng Z gốc, ${z2} mã ngành không sản xuất dùng Z″`}
      action={<ShieldCheck className="size-4 text-muted-foreground" />}
    >
      <ul className="flex flex-1 flex-col gap-2.5">
        {groups.map(([group, members]) => {
          const counts = Object.fromEntries(ZONES.map((zone) => [zone, members.filter((m) => m.zscore.zone === zone).length])) as Record<AltmanZone, number>;
          return (
            <li key={group} className="space-y-1">
              <div className="flex items-center justify-between gap-2 text-xs">
                <span className="truncate font-medium">{group}</span>
                <span className="shrink-0 font-mono text-[11px] text-muted-foreground">
                  {ZONES.map((zone) => `${counts[zone]} ${ZONE_LABEL[zone]}`).join(" · ")}
                </span>
              </div>
              <div className="flex h-2 overflow-hidden rounded-full bg-muted" role="img" aria-label={`${group}: ${ZONES.map((zone) => `${counts[zone]} ${ZONE_LABEL[zone]}`).join(", ")}`}>
                {ZONES.map((zone) => counts[zone] > 0 && (
                  <div key={zone} className={cn("h-full", ZONE_CLASS[zone].bg)} style={{ width: `${(counts[zone] / members.length) * 100}%` }} />
                ))}
              </div>
            </li>
          );
        })}
      </ul>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 border-t pt-3 text-[10px] text-muted-foreground">
        <span className="flex flex-wrap gap-x-3">
          {ZONES.map((zone) => <span key={zone} className="flex items-center gap-1.5"><span className={cn("size-2 rounded-full", ZONE_CLASS[zone].bg)} /> {ZONE_LABEL[zone]}</span>)}
        </span>
        <Link href="/stocks" className="font-semibold text-primary hover:underline">Xem từng mã</Link>
      </div>
    </DashboardCard>
  );
}
