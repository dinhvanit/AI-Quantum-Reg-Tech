import type { AltmanZone, OsintSeverity } from "./types";

// Ngưỡng Altman Z gốc – sheet Params (z_safe, z_distress), docs/DATA.md.
export const ALTMAN_SAFE = 2.99;
export const ALTMAN_DISTRESS = 1.81;

export type AltmanModel = "Z" | "Z'" | "Z″";

// Z' (Altman 1983, DN chưa niêm yết – Cổng 2): Safe > 2,90 · Grey 1,23–2,90 · Distress < 1,23.
// Z″ (Altman 1995, DN không sản xuất – bất động sản, điện, vận tải, bán lẻ…): Safe > 2,6 · Grey 1,1–2,6 · Distress < 1,1.
export const ALTMAN_THRESHOLDS: Record<AltmanModel, { distress: number; safe: number }> = {
  Z: { distress: ALTMAN_DISTRESS, safe: ALTMAN_SAFE },
  "Z'": { distress: 1.23, safe: 2.9 },
  "Z″": { distress: 1.1, safe: 2.6 },
};

export function altmanZone(z: number, model: AltmanModel = "Z"): AltmanZone {
  const t = ALTMAN_THRESHOLDS[model];
  if (z > t.safe) return "safe";
  if (z >= t.distress) return "grey";
  return "distress";
}

/** RFin,Base theo vùng Altman (Phụ lục B: Safe 0,10 · Distress 0,70). Vùng Grey chưa có quy định → "TODO". */
export const RFIN_BASE_BY_ZONE: Record<AltmanZone, number | "TODO"> = { safe: 0.1, grey: "TODO", distress: 0.7 };

export const ALTMAN_FORMULA: Record<AltmanModel, string> = {
  Z: "Z = 1,2X1 + 1,4X2 + 3,3X3 + 0,6X4 + 1,0X5",
  "Z'": "Z' = 0,717X1 + 0,847X2 + 3,107X3 + 0,420X4 + 0,998X5",
  "Z″": "Z″ = 6,56X1 + 3,26X2 + 6,72X3 + 1,05X4",
};

/** Mô tả ngắn mô hình để hiển thị cạnh điểm. */
export const ALTMAN_MODEL_NOTE: Record<AltmanModel, string> = {
  Z: "Altman Z gốc (1968) – doanh nghiệp sản xuất niêm yết",
  "Z'": "Altman Z' (1983) – doanh nghiệp chưa niêm yết",
  "Z″": "Altman Z″ (1995) – doanh nghiệp không sản xuất; quy tắc tạm, chờ nhóm Tài chính chốt",
};

export function zoneThresholdText(model: AltmanModel): string {
  const t = ALTMAN_THRESHOLDS[model];
  const f = (n: number) => String(n).replace(".", ",");
  return `Safe > ${f(t.safe)} · Grey ${f(t.distress)}–${f(t.safe)} · Distress < ${f(t.distress)}`;
}

export const X_LABELS = [
  { key: "x1", label: "X1", desc: "Vốn lưu động / Tổng tài sản" },
  { key: "x2", label: "X2", desc: "Lợi nhuận giữ lại / Tổng tài sản" },
  { key: "x3", label: "X3", desc: "EBIT / Tổng tài sản" },
  { key: "x4", label: "X4", desc: "Giá trị vốn chủ / Tổng nợ" },
  { key: "x5", label: "X5", desc: "Doanh thu / Tổng tài sản" },
] as const;

/** Z″ không dùng X5; X4 dùng vốn chủ sở hữu sổ sách thay cho giá trị thị trường. */
export const X_LABELS_Z2 = [
  X_LABELS[0], X_LABELS[1], X_LABELS[2],
  { key: "x4", label: "X4″", desc: "Vốn chủ sở hữu (sổ sách) / Tổng nợ" },
] as const;

export const GREENWASHING_LABEL = { low: "Thấp", medium: "Trung bình", high: "Cao" } as const;
export const GREENWASHING_ZONE: Record<keyof typeof GREENWASHING_LABEL, AltmanZone> = {
  low: "safe",
  medium: "grey",
  high: "distress",
};

export const OSINT_TYPE_LABEL = {
  tax: "Thuế",
  environment: "Môi trường",
  securities: "Chứng khoán",
  media: "Truyền thông",
  other: "Khác",
} as const;

export const ZONE_LABEL: Record<AltmanZone, string> = {
  safe: "Safe",
  grey: "Grey",
  distress: "Distress",
};

/** Class token Tailwind theo vùng – màu luôn đi kèm nhãn chữ. */
export const ZONE_CLASS: Record<AltmanZone, { text: string; bg: string; soft: string }> = {
  safe: { text: "text-risk-safe", bg: "bg-risk-safe", soft: "bg-risk-safe/10" },
  grey: { text: "text-risk-grey", bg: "bg-risk-grey", soft: "bg-risk-grey/10" },
  distress: { text: "text-risk-distress", bg: "bg-risk-distress", soft: "bg-risk-distress/10" },
};

/** Mức OSINT: 1 → cảnh báo (grey), 2–3 → vi phạm (distress). */
export function severityZone(severity: OsintSeverity): AltmanZone {
  return severity >= 2 ? "distress" : "grey";
}
