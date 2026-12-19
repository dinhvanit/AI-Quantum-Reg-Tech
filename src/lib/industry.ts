import type { CompanyOverview } from "./overview";

/** Gom các doanh nghiệp theo nhóm ngành (11 nhóm), sắp theo tên nhóm. */
export function groupByIndustry(items: CompanyOverview[]): [string, CompanyOverview[]][] {
  const groups = new Map<string, CompanyOverview[]>();
  for (const item of items) {
    const key = item.company.industryGroup ?? "Khác";
    groups.set(key, [...(groups.get(key) ?? []), item]);
  }
  return [...groups].sort(([a], [b]) => a.localeCompare(b, "vi"));
}
