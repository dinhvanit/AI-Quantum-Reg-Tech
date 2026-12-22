import companies from "@data/companies.json";
import pending from "@data/universe_pending.json";
import { forwardBackendResponse } from "@/app/api/_lib/backend-response";
import { fetchBackend } from "@/app/api/_lib/backend-fetch";
import { NextRequest, NextResponse } from "next/server";

export const dynamic = "force-dynamic";

const API_URL = process.env.QUANTUM_API_URL ?? process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const UNIVERSE_ID = process.env.UNIVERSE_ID ?? "demo-v1";

async function backendError(error: unknown) {
  const detail = error instanceof Error ? error.message : "Backend không phản hồi";
  return NextResponse.json(
    { detail: `Không kết nối được FastAPI tại ${API_URL}. Hãy khởi động backend rồi thử lại. (${detail})` },
    { status: 503 },
  );
}

// This snapshot covers the default stocks page only. Filtered and paginated
// queries require the live registry to preserve cursor and version semantics.
function workbookPage() {
  const version = process.env.DATA_VERSION ?? "demo-v1";
  const provenance = { source_type: "workbook", source_reference: `workbook:${version}`, data_version: version, status: "demo" };
  const items = [
    ...companies.map(({ ticker, name, exchange, subsector }) => ({
      ticker, name, exchange, subsector, availability: "analysis_ready",
      missing_required_fields: [], source_reference: provenance.source_reference, provenance,
    })),
    ...(pending as { ticker: string; source_reference?: string }[]).map((entry) => ({
      ...entry, availability: "pending_data", source_reference: entry.source_reference ?? provenance.source_reference,
      provenance: { ...provenance, status: "pending_data" },
    })),
  ].sort((a, b) => a.ticker.localeCompare(b.ticker));
  const page = items.slice(0, 200);
  const tickers = new Set(page.map((item) => item.ticker));
  return NextResponse.json({
    source: "local_fallback", items: page, companies: companies.filter((company) => tickers.has(company.ticker)),
    total: items.length, limit: 200, next_cursor: items.length > 200 ? page[199].ticker : null, provenance,
  });
}

export async function GET(request: NextRequest) {
  const query = request.nextUrl.searchParams.toString();
  try {
    const response = await fetchBackend(`/api/v1/companies${query ? `?${query}` : ""}`, { signal: AbortSignal.timeout(10_000) });
    if (query === "limit=200" && (response.status === 429 || response.status >= 500)) return workbookPage();
    return forwardBackendResponse(response);
  } catch (error) {
    return query === "limit=200" ? workbookPage() : backendError(error);
  }
}

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const response = await fetch(`${API_URL}/api/v1/universes/${encodeURIComponent(UNIVERSE_ID)}/companies`, {
      method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify(body),
      cache: "no-store",
    });
    return forwardBackendResponse(response);
  } catch (error) {
    return backendError(error);
  }
}
