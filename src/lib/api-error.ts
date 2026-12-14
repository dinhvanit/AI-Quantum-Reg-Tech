export function apiErrorDetail(detail: unknown, fallback: string): string {
  if (typeof detail === "string" && detail.trim()) return detail;
  if (Array.isArray(detail)) {
    const messages = detail.map((item) => {
      if (typeof item === "string") return item;
      if (!item || typeof item !== "object") return "";
      const error = item as { msg?: unknown; loc?: unknown };
      const message = typeof error.msg === "string" ? error.msg : "";
      const location = Array.isArray(error.loc) ? error.loc.filter((part) => typeof part === "string" || typeof part === "number").join(" → ") : "";
      return message ? (location ? `${location}: ${message}` : message) : "";
    }).filter(Boolean);
    if (messages.length) return messages.join("; ");
  }
  if (detail && typeof detail === "object") {
    const value = detail as { message?: unknown; detail?: unknown };
    if (typeof value.message === "string") return value.message;
    if (typeof value.detail === "string") return value.detail;
    if (Array.isArray(value.detail)) return apiErrorDetail(value.detail, fallback);
  }
  return fallback;
}
