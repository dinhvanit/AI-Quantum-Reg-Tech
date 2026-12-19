import { getAssessmentsBulk, getCompanies, getCompany, getEsg, getOsintEvents, getZScore } from "./api";
import type { Company, Esg, OsintEvent, ZScore } from "./types";

/** Dữ liệu tổng hợp 1 DN (companies + zscore + esg + osint), dùng chung cho các trang. */
export interface CompanyOverview {
  company: Company;
  zscore: ZScore;
  esg: Esg;
  /** Toàn bộ sự kiện trong 36 tháng. */
  allEvents: OsintEvent[];
  /** Sự kiện đang hiệu lực (tính vào POSINT). */
  events: OsintEvent[];
  /** P_OSINT = mức phạt cao nhất trong các sự kiện đang hiệu lực (không cộng dồn – workbook Params). */
  posint: number;
  /** RFin,Total = RFin,Base + POSINT. */
  rfinTotal: number;
}

function assemble(company: Company, zscore: ZScore, esg: Esg, allEvents: OsintEvent[]): CompanyOverview {
  const events = allEvents.filter((e) => e.active);
  const posint = events.reduce((max, e) => Math.max(max, e.penalty), 0);
  return { company, zscore, esg, allEvents, events, posint, rfinTotal: zscore.rfinBase + posint };
}

async function build(company: Company): Promise<CompanyOverview> {
  const [zscore, esg, allEvents] = await Promise.all([
    getZScore(company.ticker),
    getEsg(company.ticker),
    getOsintEvents(company.ticker),
  ]);
  return assemble(company, zscore, esg, allEvents);
}

/** Mọi DN: 2 request (danh sách + đánh giá gộp) thay vì 3 request cho từng mã. */
export async function getOverviews(): Promise<CompanyOverview[]> {
  const [companies, bulk] = await Promise.all([getCompanies(), getAssessmentsBulk()]);
  return companies
    .filter((company) => bulk.zscore[company.ticker] && bulk.esg[company.ticker])
    .map((company) => assemble(company, bulk.zscore[company.ticker], bulk.esg[company.ticker], bulk.osint.filter((e) => e.ticker === company.ticker)));
}

export async function getOverview(ticker: string): Promise<CompanyOverview | undefined> {
  const company = await getCompany(ticker);
  return company && build(company);
}
