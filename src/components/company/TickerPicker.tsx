"use client";

import { useRouter } from "next/navigation";

/** Chọn doanh nghiệp theo nhóm ngành (154 mã – danh sách chip không còn dùng được). */
export function TickerPicker({ current, basePath, companies, label = "Chọn doanh nghiệp" }: {
  current: string;
  basePath: "/company" | "/report";
  companies: { ticker: string; name: string; industryGroup?: string }[];
  label?: string;
}) {
  const router = useRouter();
  const groups = new Map<string, typeof companies>();
  for (const c of companies) {
    const key = c.industryGroup ?? "Khác";
    groups.set(key, [...(groups.get(key) ?? []), c]);
  }
  const ordered = [...groups].sort(([a], [b]) => a.localeCompare(b, "vi"));
  return (
    <label className="flex items-center gap-2 text-xs font-medium">
      <span className="shrink-0 text-muted-foreground">{label}</span>
      <select
        value={current}
        onChange={(event) => router.push(`${basePath}/${event.target.value}`)}
        aria-label={label}
        className="h-8 max-w-[min(420px,70vw)] rounded-md border bg-background px-2 text-xs"
      >
        {ordered.map(([group, items]) => (
          <optgroup key={group} label={`${group} (${items.length})`}>
            {[...items].sort((a, b) => a.ticker.localeCompare(b.ticker)).map((c) => (
              <option key={c.ticker} value={c.ticker}>{c.ticker} – {c.name}</option>
            ))}
          </optgroup>
        ))}
      </select>
    </label>
  );
}
