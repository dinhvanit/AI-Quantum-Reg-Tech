// Screen data (companies, Z-score, ESG, OSINT, methodology, ESG indicators) for the latest data year.
// Single source: data/du_lieu_154_ma/*.csv (+ Params/OSINT in the workbook) → scripts/build-financial-engine-data.mjs →
// data/generated/financial_engine.json (recomputed + reconciled) → this script → data/generated/*.json.
// Run via `npm run data` (the engine script runs first). Generated JSON is not committed.
import { readFileSync, rmSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const OUT = join(ROOT, "data", "generated");
const TODO = "TODO";

const engine = JSON.parse(readFileSync(join(OUT, "financial_engine.json"), "utf8"));
const dataYear = Math.max(...engine.periods);
const records = engine.records.filter((r) => r.dataYear === dataYear);
if (!records.length) throw new Error(`financial_engine.json: không có bản ghi năm ${dataYear}`);
const forecastYear = records[0].forecastYear;

// Sàn và ngành: lấy từ cong_ty.csv (dữ liệu nhận diện của VNDirect), không phải số liệu tài chính.
const EXCHANGE_LABEL = { HOSE: "HOSE", HNX: "HNX", UPCOM: "UPCoM" };
const ZONE = { SAFE: "safe", GREY: "grey", DISTRESS: "distress" };
const OSINT_TYPE = [[/thuế/i, "tax"], [/môi trường/i, "environment"], [/chứng khoán|công bố thông tin/i, "securities"], [/báo chí/i, "media"]];
const vi = (n) => String(n).replace(".", ",");
const viDate = (iso) => iso.split("-").reverse().join("/");
// "năm 2024-12-31" → "BCTC năm 2024"; "4 quý đến 2026-09-30" → "4 quý đến 30/09/2026".
const periodLabel = (p) => (/^năm (\d{4})/.test(p) ? `BCTC năm ${p.slice(4, 8)}` : p.replace(/(\d{4}-\d{2}-\d{2})/, (d) => viDate(d)));
const eventDate = (event) => {
  const exactDate = /(?:^|\D)(\d{2})\/(\d{2})\/(\d{4})(?:\D|$)/.exec(event.dateNote ?? "");
  return exactDate ? `${exactDate[3]}-${exactDate[2]}` : String(event.decisionYear);
};

const companies = records.map((r) => ({
  ticker: r.ticker,
  name: engine.companies[r.ticker].name,
  exchange: EXCHANGE_LABEL[engine.companies[r.ticker].exchange] ?? engine.companies[r.ticker].exchange ?? TODO,
  subsector: engine.companies[r.ticker].industry || engine.companies[r.ticker].industryGroup,
  industryGroup: engine.companies[r.ticker].industryGroup,
  dataset: engine.companies[r.ticker].dataset,
  // Lịch sử xử phạt mới được rà soát cho một số mã: mã khác không có sự kiện nghĩa là "chưa rà soát".
  osintReviewed: r.calculated.osint.reviewed ?? false,
  listed: true,
  beta: r.calculated.returns.beta,
  expectedReturn: r.calculated.returns.capmExpected,
  realizedReturn: r.calculated.returns.adjustedPricePeriod,
  dataYear: r.dataYear,
  forecastYear: r.forecastYear,
}));

const zscore = Object.fromEntries(records.map((r) => {
  const a = r.calculated.altman;
  return [r.ticker, {
    model: a.model ?? "Z", x1: a.x1, x2: a.x2, x3: a.x3, x4: a.model === "Z″" ? a.x4BookEquity : a.x4, x5: a.model === "Z″" ? null : a.x5,
    z: a.zScore, zone: ZONE[a.zone], rfinBase: a.rFinBase, thresholds: a.thresholds,
    fiscalYear: r.dataYear, financialPeriod: periodLabel(r.financialPeriod), decisionDate: r.decisionDate,
    source: r.provenance.rawCells.financials,
  }];
}));

const esg = Object.fromEntries(records.map((r) => [r.ticker, {
  esgScore: r.calculated.esg.total,
  peerGroup: r.calculated.esg.peerGroup,
  peerCount: r.calculated.esg.relativeUniverseSize,
  pillars: { ...r.calculated.esg.pillars, transparency: TODO, compliance: TODO },
  greenwashingRisk: TODO,
  evidence: [],
}]));

// Sự kiện đã duyệt trong workbook (Include = 1). active = tính vào P_OSINT của năm dữ liệu đang hiển thị
// (sự kiện năm t → dự báo t+1); các năm khác là lịch sử.
const osint = engine.osintEvents.map((e, i) => ({
  id: `wb-${e.ticker}-${e.decisionYear}-${i + 1}`,
  ticker: e.ticker,
  date: eventDate(e),
  dateNote: e.dateNote ?? null,
  decisionYear: e.decisionYear,
  forecastYear: e.forecastYear,
  type: OSINT_TYPE.find(([re]) => re.test(e.violationType ?? ""))?.[1] ?? "other",
  severity: e.level,
  penalty: engine.penaltyTable[e.level],
  title: e.summary ?? e.entity,
  source: e.authority ?? (e.sourceUrl ? new URL(e.sourceUrl).hostname.replace(/^www\./, "") : TODO),
  url: e.sourceUrl ?? "",
  active: e.decisionYear === dataYear,
}));

const market = engine.params.market[dataYear];
const penalty = engine.penaltyTable;
const methodology = {
  financialEngineVersion: engine.engineVersion,
  dataYear,
  forecastYear,
  calculatedMetrics: ["CAPM expected return", "adjusted-price period return", "Altman Z X1-X5", "Altman zone", "RFin base", "P_OSINT (max level per year)", "ESG peer percentile"],
  inputSource: engine.sourceDataset,
  decisionDate: records[0].decisionDate,
  convention: engine.convention,
  realizedReturnPeriod: records.every((record) => record.calculated.returns.adjustedPricePeriod !== null)
    ? `Giá điều chỉnh từ ngày quyết định ${records[0].decisionDate} đến 12 tháng sau (GOC_RREAL.csv); kết quả lịch sử, không phải dự báo`
    : `Kỳ nắm giữ sau ngày quyết định ${records[0].decisionDate} chưa kết thúc; lợi suất thực tế chưa được tính`,
  riskFree: { value: market.riskFree, source: market.source, provisional: market.provisional ?? false },
  equityRiskPremium: { value: market.marketRiskPremium, source: market.source },
  capm: "Ri = Rf + β × MRP",
  altman: "Z = 1,2·X1 + 1,4·X2 + 3,3·X3 + 0,6·X4 + 1,0·X5 (Altman 1968)",
  altmanZones: `Safe > ${vi(engine.params.zSafe)} · Grey ${vi(engine.params.zDistress)}–${vi(engine.params.zSafe)} · Distress < ${vi(engine.params.zDistress)}`,
  altmanNonManufacturing: `Ngành không sản xuất (bất động sản, điện, nước, dầu khí, vận tải, bán lẻ, công nghệ…): Z″ = 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4″ (Altman 1995), X4″ = vốn chủ sở hữu / tổng nợ; Safe > ${vi(engine.params.z2Safe)} · Grey ${vi(engine.params.z2Distress)}–${vi(engine.params.z2Safe)} · Distress < ${vi(engine.params.z2Distress)}. Quy tắc tạm, chờ nhóm Tài chính chốt.`,
  esgPeerRule: "ESGi là phân vị trong cùng nhóm ngành (11 nhóm), trọng số chung 0,40E / 0,35S / 0,25G cho mọi ngành – trọng số theo ngành chưa chốt.",
  industryGroups: engine.industryGroups,
  penaltyTable: penalty,
  posintTiers: `Mức 1 = +${vi(penalty[1].toFixed(2))} · Mức 2 = +${vi(penalty[2].toFixed(2))} · Mức 3 = +${vi(penalty[3].toFixed(2))} (lấy mức cao nhất trong năm, không cộng dồn)`,
  dataSource: `${engine.sourceDataset} – ngày quyết định ${records[0].decisionDate}: tài chính ${records[0].financialPeriod}, ESG năm ${records[0].calculated.esg.sourceYear}, dự báo ${forecastYear}`,
};

// Chỉ tiêu tuyệt đối phụ thuộc quy mô DN: workbook vẫn xếp hạng trực tiếp, UI chỉ cảnh báo khi so sánh.
const SIZE_DEPENDENT = new Set(["E_01", "E_06", "E_08", "S_01", "S_09"]);
// The disclosure table can be newer than the latest fully reconciled financial score.
// Keep its own year and label the 2025 extraction provisional in the UI.
const esgDataYear = Math.max(...Object.keys(engine.esgIndicators).map(Number));
const indicators = engine.esgIndicators[esgDataYear];
const esgTickers = Object.keys(indicators[0].values);
const groupByTicker = Object.fromEntries(Object.entries(engine.companies).map(([t, c]) => [t, c.industryGroup]));
const esgIndicators = {
  year: esgDataYear,
  source: `${engine.sourceDataset}/GOC_ESG.csv năm ${esgDataYear} – trích tự động từ BCTN/BCPTBV, kèm trang và câu trích`,
  status: "provisional",
  qualityNote: "AI trích từ báo cáo thường niên/phát triển bền vững; chỉ ô có câu trích khớp nguyên văn trong PDF và chứa đúng con số mới được tính điểm. Nhóm đang duyệt tay mẫu ngẫu nhiên 100 ô; trước khi duyệt xong, điểm là tạm thời.",
  indicators: indicators.map((r) => ({
    code: r.code,
    pillar: r.code.slice(0, 1),
    name: r.name,
    type: r.type === "Bool" ? "bool" : "number",
    polarity: String(r.polarity).includes("-") || String(r.polarity).includes("−") ? -1 : 1,
    use: true,
    sizeDependent: SIZE_DEPENDENT.has(r.code),
  })),
  values: Object.fromEntries(esgTickers.map((t) => [t, Object.fromEntries(indicators.map((r) => [r.code, r.values[t] ?? null]))])),
  // ESG được xếp hạng trong cùng nhóm ngành: giao diện so sánh với các DN cùng nhóm.
  groups: Object.fromEntries(esgTickers.map((t) => [t, groupByTicker[t] ?? null])),
};

const files = {
  "companies.json": companies,
  "zscore.json": zscore,
  "esg.json": esg,
  "osint_events.json": osint,
  "methodology.json": methodology,
  "esg_indicators.json": esgIndicators,
  "universe_pending.json": [],
};
for (const [name, data] of Object.entries(files)) writeFileSync(join(OUT, name), JSON.stringify(data, null, 2) + "\n");
// Kịch bản danh mục và mẫu Cổng 2 của workbook 4 mã cũ không còn nguồn.
for (const stale of ["portfolio.json", "scenarios.json", "private_sample.json"]) rmSync(join(OUT, stale), { force: true });
console.log(`✓ ${Object.keys(files).length} file JSON màn hình ← financial_engine.json (năm dữ liệu ${dataYear}, ${records.length} mã)`);
