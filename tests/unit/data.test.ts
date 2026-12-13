import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import engine from "@data/financial_engine.json";
import { getCompanies, getMethodology, getOsintEvents, getZScore } from "@/lib/api";
import { assess } from "@/lib/assessment";
import { getOverview, getOverviews } from "@/lib/overview";
import { altmanZone } from "@/lib/risk";

// Nguồn: data/du_lieu_31_ma/*.csv (point-in-time theo ngày ra quyết định). scripts/build-financial-engine-data.mjs tính
// lại mọi dòng và đối chiếu với kiem_tra.csv do một bản Python độc lập tính (lệch là build fail). Test này kiểm tra
// màn hình đọc đúng kết quả đó.
const reference = (() => {
  const [header, ...lines] = readFileSync(join(process.cwd(), "data/du_lieu_31_ma/kiem_tra.csv"), "utf8").trim().split(/\r?\n/);
  const cols = header.split(",");
  return lines.map((line) => Object.fromEntries(line.split(",").map((v, i) => [cols[i], v])));
})();

describe("dữ liệu màn hình sinh từ bộ dữ liệu 31 mã", () => {
  it("kỳ mới nhất là ngày quyết định 27/12/2026, dự báo 2027", async () => {
    expect(engine.tickers).toHaveLength(31);
    expect(engine.recordCount).toBe(engine.records.length);
    expect(engine.reconciliation.status).toBe("financial_reconciled");
    const method = await getMethodology();
    expect([method.dataYear, method.forecastYear]).toEqual([2026, 2027]);
    const companies = await getCompanies();
    // SBT chưa có báo cáo năm 2025 nên bị loại khỏi kỳ này (ghi trong excludedRecords).
    expect(companies.map((c) => c.ticker)).not.toContain("SBT");
    expect(engine.excludedRecords.some((r) => r.dataYear === 2026 && r.ticker === "SBT")).toBe(true);
    expect(companies).toHaveLength(30);
    for (const c of companies) expect([c.dataYear, c.forecastYear], c.ticker).toEqual([2026, 2027]);
  });

  it("chỉ dùng dữ liệu công bố trước ngày quyết định", () => {
    for (const r of engine.records) {
      expect(r.priceDate < r.decisionDate, `${r.dataYear} ${r.ticker}`).toBe(true);
      if (r.holdingPeriod.end) expect(r.holdingPeriod.start < r.holdingPeriod.end).toBe(true);
    }
  });

  it("Z gốc Altman tính lại từ X1–X5, vùng theo ngưỡng 1,81 / 2,99", async () => {
    for (const company of await getCompanies()) {
      const z = await getZScore(company.ticker);
      const [x1, x2, x3, x4, x5] = [z.x1, z.x2, z.x3, z.x4, z.x5] as number[];
      expect(1.2 * x1 + 1.4 * x2 + 3.3 * x3 + 0.6 * x4 + x5, company.ticker).toBeCloseTo(z.z, 9);
      expect(z.zone, company.ticker).toBe(altmanZone(z.z));
    }
  }, 30_000); // 30 lần đọc hồ sơ, chậm hơn mức 5 giây mặc định

  it("Ri = Rf + β × MRP của kỳ", async () => {
    const method = await getMethodology();
    for (const c of await getCompanies()) {
      expect(c.expectedReturn, c.ticker).toBeCloseTo(method.riskFree.value + c.beta * method.equityRiskPremium.value, 9);
    }
  });

  it("khớp kiem_tra.csv (bản tính Python độc lập) ở kỳ mới nhất", async () => {
    const overviews = await getOverviews();
    for (const o of overviews) {
      const ref = reference.find((r) => r.Data_Year === "2026" && r.Ticker === o.company.ticker)!;
      expect(o.zscore.z, o.company.ticker).toBeCloseTo(Number(ref.Z_Score), 6);
      expect(o.zscore.rfinBase, o.company.ticker).toBeCloseTo(Number(ref.R_fin_base), 6);
      expect(o.company.expectedReturn, o.company.ticker).toBeCloseTo(Number(ref.Ri_CAPM), 6);
      expect(o.esg.esgScore, o.company.ticker).toBeCloseTo(Number(ref.ESG_Total), 6);
    }
  });

  it("P_OSINT lấy mức cao nhất của sự kiện năm t, khớp engine", async () => {
    const method = await getMethodology();
    for (const o of await getOverviews()) {
      const record = engine.records.find((r) => r.dataYear === method.dataYear && r.ticker === o.company.ticker)!;
      expect(o.posint, o.company.ticker).toBeCloseTo(record.calculated.osint.penalty, 9);
      expect(o.rfinTotal, o.company.ticker).toBeCloseTo(record.calculated.altman.rFinTotal, 9);
    }
    // Sự kiện của các năm khác chỉ là lịch sử, không tính vào kỳ đang hiển thị.
    for (const e of await getOsintEvents("PAN")) expect(e.active).toBe(e.decisionYear === method.dataYear);
  });

  it("kết luận báo cáo", async () => {
    expect(assess((await getOverview("HNG"))!).label).toBe("Rủi ro cao"); // Z âm, lỗ lũy kế
    expect(assess((await getOverview("KDC"))!).label).toBe("Cần theo dõi"); // vùng Grey, R_fin < 0,5
    expect(assess((await getOverview("VNM"))!).label).toBe("Đạt");
  });
});
