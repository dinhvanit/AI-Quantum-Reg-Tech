export function retrySeconds(response: Response): number | null {
  const value = response.headers.get("retry-after")?.trim();
  if (!value) return null;
  if (/^\d+$/.test(value)) return Number(value);
  const time = Date.parse(value);
  return Number.isFinite(time) ? Math.max(0, Math.ceil((time - Date.now()) / 1000)) : null;
}

// Only replay a rejected request once. Never replay a POST after an ambiguous network failure.
export async function fetchBackend(path: string, init: RequestInit = {}, { retryOn429 = true } = {}) {
  const base = process.env.QUANTUM_API_URL || process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
  const url = base.replace(/\/+$/, "") + path;
  const options = { ...init, cache: "no-store" as const };
  const response = await fetch(url, options);
  if (response.status !== 429) return response;

  const delay = retrySeconds(response);
  if (process.env.NODE_ENV === "production") {
    console.warn("Upstream HTTP 429", {
      path: path.split("?")[0], server: response.headers.get("server"),
      retryAfterSeconds: delay, requestId: response.headers.get("x-request-id") ?? response.headers.get("cf-ray"),
      contentType: response.headers.get("content-type"),
    });
  }
  if (!retryOn429 || (delay !== null && delay > 5)) return response;
  // Automatic reads have local data. Avoid extra traffic during an outage.
  if (!init.method || init.method === "GET") return response;
  await response.body?.cancel();
  await new Promise((resolve) => setTimeout(resolve, (delay ?? 3) * 1000 + Math.random() * 500));
  return fetch(url, options);
}
