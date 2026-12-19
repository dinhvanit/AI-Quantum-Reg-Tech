// Recompute financial-engine records for 154 tickers (31 tier-1 F&B + 123 non-financial tickers in 10 industry groups)
// from raw point-in-time inputs.
//
// Inputs
//   data/du_lieu_154_ma/GOC_ZSCORE.csv  raw financials, price, shares, beta, Rf, MRP at each decision date
//   data/du_lieu_154_ma/GOC_RREAL.csv   adjusted prices at the decision date and 12 months later (blank = not yet)
//   data/du_lieu_154_ma/GOC_ESG.csv     32 ESG indicators per ticker-year with status, document, page and quote
//   data/du_lieu_154_ma/cong_ty.csv     legal names, exchange, industry group (Nhom_nganh) and ICB industry (Nganh)
//   data/QuantumRegTech_Input_Data_2025_Z.xlsx  Params (thresholds, penalty table, Rf/MRP sources), OSINT events,
//                                               ESG indicator names/types/polarity (GOC_ESG header rows)
// Reconciliation: every X1–X5, original Z, R_fin,base(Z), CAPM and ESG total is checked against
// data/du_lieu_154_ma/kiem_tra.csv, which an independent Python implementation (scripts/du_lieu_154_ma/xuat_du_lieu_154.py)
// computed. Any mismatch fails the build. ESG percentiles are ranked WITHIN each industry group (Nhom_nganh).
//
// Altman model (team decision, provisional rule of scripts/du_lieu_154_ma/backtest_154.py): tickers whose ICB industry is
// non-manufacturing use Altman Z″ (1995) = 6.56·X1 + 3.26·X2 + 6.72·X3 + 1.05·X4″, X4″ = book equity / total liabilities,
// zones Safe > 2.6, Distress < 1.1, R_fin interpolated between the zones like Z. Book equity = total assets − total
// liabilities (VAS balance-sheet identity; the CSV has no separate equity column). Z″ has no Python reference yet.
//
// Convention (point-in-time): data year t ↔ decision date 1/5/(t+1). Only data published before that date is used
// (audited annual report, or the latest four quarters when the annual report was not yet available).
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import ExcelJS from "exceljs";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const DATA_DIR_RELATIVE = "data/du_lieu_154_ma";
const WORKBOOK_RELATIVE = "data/QuantumRegTech_Input_Data_2025_Z.xlsx";
const OUTPUT = join(ROOT, "data", "generated", "financial_engine.json");

// RFC 4180 CSV (quoted fields may contain commas, quotes and newlines).
function readCsv(relative) {
  const text = readFileSync(join(ROOT, relative), "utf8").replace(/^﻿/, "");
  const rows = [];
  let row = [], field = "", quoted = false;
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (ch === '"') quoted = false;
      else field += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === ",") { row.push(field); field = ""; }
    else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      row.push(field); rows.push(row); row = []; field = "";
    } else field += ch;
  }
  if (field || row.length) { row.push(field); rows.push(row); }
  const [header, ...body] = rows.filter((r) => r.some((v) => v !== ""));
  return body.map((values, i) => Object.fromEntries([["__line", i + 2], ...header.map((h, j) => [h, values[j] ?? ""])]));
}
function cellValue(cell) {
  const raw = cell.value;
  if (raw === null || raw === undefined || raw === "") return null;
  if (typeof raw === "object" && ("formula" in raw || "sharedFormula" in raw)) return raw.result ?? null;
  if (typeof raw === "object" && "richText" in raw) return raw.richText.map((part) => part.text).join("").trim();
  return raw;
}
function rows(sheet, headerRow = 1) {
  const headers = sheet.getRow(headerRow).values.slice(1).map((v) => String(v ?? "").trim());
  return Array.from({ length: sheet.rowCount - headerRow }, (_, i) => {
    const rowNumber = headerRow + i + 1;
    return Object.fromEntries([["__row", rowNumber], ...headers.map((header, j) => [header, cellValue(sheet.getRow(rowNumber).getCell(j + 1))]).filter(([k]) => k)]);
  }).filter((row) => Object.entries(row).some(([key, v]) => key !== "__row" && v !== null));
}
function num(v, label) {
  const n = typeof v === "string" && v.trim() !== "" ? Number(v) : v;
  if (typeof n !== "number" || !Number.isFinite(n)) throw new Error(`${label}: expected finite number, got ${String(v)}.`);
  return n;
}
const optionalNum = (v, label) => (v === "" || v === null || v === undefined ? null : num(v, label));
function ratio(a, b, label) {
  if (b === 0) throw new Error(`${label}: denominator is zero.`);
  return num(a, `${label} numerator`) / b;
}
function reconcile(actual, expected, label, tolerance = 0.00006) {
  if (typeof expected !== "number" || Math.abs(actual - expected) > tolerance) {
    throw new Error(`${label}: computed ${actual} does not match reference ${expected}.`);
  }
}

// ---------- workbook: parameters, OSINT events, ESG indicator metadata ----------
const workbook = new ExcelJS.Workbook();
await workbook.xlsx.readFile(join(ROOT, WORKBOOK_RELATIVE));
const params = rows(workbook.getWorksheet("Params"), 3);
const param = new Map(params.map((p) => [p.Tham_so, p.Gia_tri]));
const paramsSheet = workbook.getWorksheet("Params");
const penaltyByLevel = new Map();
for (let r = 12; r <= 15; r++) penaltyByLevel.set(num(cellValue(paramsSheet.getCell(r, 1)), `Params!A${r}`), num(cellValue(paramsSheet.getCell(r, 3)), `Params!C${r}`));
const marketParams = {};
for (let r = 20; r <= paramsSheet.rowCount; r++) {
  if (typeof cellValue(paramsSheet.getCell(r, 1)) !== "number") continue;
  const year = num(cellValue(paramsSheet.getCell(r, 1)), `Params!A${r}`);
  marketParams[year] = { forecastYear: num(cellValue(paramsSheet.getCell(r, 2)), `Params!B${r}`), riskFree: num(cellValue(paramsSheet.getCell(r, 3)), `Params!C${r}`), marketRiskPremium: num(cellValue(paramsSheet.getCell(r, 4)), `Params!D${r}`), source: String(cellValue(paramsSheet.getCell(r, 5)) ?? "") };
}
// Current decision period (27/12/2026, data year 2026) has no Params row yet: Rf/MRP are carried from data year 2025
// until the finance team updates them on 26/12. GOC_ZSCORE.csv carries the same values.
for (const input of readCsv(`${DATA_DIR_RELATIVE}/GOC_ZSCORE.csv`)) {
  const year = Number(input.Data_Year);
  if (marketParams[year]) continue;
  marketParams[year] = { forecastYear: year + 1, riskFree: num(input.Rf, `${year} Rf`), marketRiskPremium: num(input.MRP, `${year} MRP`),
    source: `Tạm dùng Rf/MRP của năm dữ liệu ${year - 1} (chưa cập nhật cho ngày quyết định ${input.Ngay_quyet_dinh})`, provisional: true };
}
// Altman Z″ (1995) for non-manufacturing ICB industries — same list as scripts/du_lieu_154_ma/backtest_154.py.
// "Xây dựng & Vật liệu" mixes contractors and material producers in one ICB group and keeps the original Z.
const Z2_SAFE = 2.6, Z2_DISTRESS = 1.1;
const ICB_NON_MANUFACTURING = new Set(["Dịch vụ Đầu tư Bất Động Sản", "Điện lực", "Ga, nước & dịch vụ công cộng gia dụng",
  "Dụng cụ, dịch vụ & Phân phối Dầu", "Sản xuất dầu khí", "Khai thác mỏ", "Giao thông công nghiệp", "Bán lẻ",
  "Phần mềm & Dịch vụ máy tính", "Viễn thông cố định", "Du lịch & Giải trí", "Dụng cụ & dịch vụ y tế"]);
const distress = num(param.get("Z_nguy_hiem"), "Z_nguy_hiem");
const safe = num(param.get("Z_an_toan"), "Z_an_toan");
const rMin = num(param.get("R_min"), "R_min");
const rMax = num(param.get("R_max"), "R_max");
if (safe <= distress || rMax < rMin) throw new Error("Invalid Altman/R_fin Params.");

const events = [
  ...rows(workbook.getWorksheet("OSINT_Events")),
  ...rows(workbook.getWorksheet("OSINT_Ngoai_pham_vi")).filter((event) => event.Decision_Year === 2025),
];
const eventsByForecastKey = new Map();
for (const event of events) {
  if (event.Include !== 1 || typeof event.Ticker !== "string") continue;
  const forecastYear = num(event.Decision_Year, "OSINT decision year") + 1;
  const key = `${forecastYear}:${event.Ticker.toUpperCase()}`;
  const level = num(event.Proposed_Level, `OSINT ${key} level`);
  const list = eventsByForecastKey.get(key) ?? [];
  const isPanTaxInspection = event.Ticker.toUpperCase() === "PAN" && event.Decision_Year === 2024 && /thanh tra 2022/i.test(event.Summary ?? "");
  list.push({ ticker: event.Ticker.toUpperCase(), entity: event.Entity, decisionYear: event.Decision_Year, forecastYear, level, authority: event.Authority ?? null, violationType: event.Violation_Type ?? null, dateNote: event.Date_Note ?? null, sourceUrl: event.Source_URL ?? null, summary: isPanTaxInspection
    ? "Khai sai thiếu thuế: phạt khoảng 210 triệu, truy thu khoảng 1 tỷ thuế TNDN (quyết định xử phạt ngày 31/01/2024 về cuộc thanh tra năm 2022)"
    : event.Summary ?? null, includedSubsidiary: event.Is_Subsidiary === 1 });
  eventsByForecastKey.set(key, list);
}
// Tickers whose sanctions history the team reviewed (the original 9). Others have no reviewed scan yet: P_OSINT = 0
// is "chưa rà soát", not "không có vi phạm".
const OSINT_REVIEWED = new Set(["VNM", "MCH", "MCM", "SBT", "QNS", "KDC", "PAN", "IDP", "SAB"]);

const esgMeta = [];
{
  const sheet = workbook.getWorksheet("GOC_ESG");
  for (let r = 1; r <= sheet.rowCount && esgMeta.length < 32; r++) {
    const code = String(cellValue(sheet.getCell(r, 1)) ?? "");
    const type = cellValue(sheet.getCell(r, 3));
    // Indicator rows only (type Num/Bool); note rows reuse the code in column A.
    if (!/^[ESG]_\d{2}$/.test(code) || !["Num", "Bool"].includes(type) || esgMeta.some((m) => m.code === code)) continue;
    esgMeta.push({ code, name: String(cellValue(sheet.getCell(r, 2)) ?? "").trim(), type: cellValue(sheet.getCell(r, 3)), polarity: cellValue(sheet.getCell(r, 4)) });
  }
  if (esgMeta.length !== 32) throw new Error(`GOC_ESG: expected 32 indicator definitions, found ${esgMeta.length}.`);
}

// ---------- CSV inputs ----------
const companies = readCsv(`${DATA_DIR_RELATIVE}/cong_ty.csv`);
const companyByTicker = new Map(companies.map((c) => [c.Ticker, c]));
const inputRows = readCsv(`${DATA_DIR_RELATIVE}/GOC_ZSCORE.csv`);
const returnsByKey = new Map(readCsv(`${DATA_DIR_RELATIVE}/GOC_RREAL.csv`).map((r) => [`${r.Data_Year}:${r.Ticker}`, r]));
const referenceByKey = new Map(readCsv(`${DATA_DIR_RELATIVE}/kiem_tra.csv`).map((r) => [`${r.Data_Year}:${r.Ticker}`, r]));

// ESG: year → ticker → code → { value, status, document, page, quote, method }
const esgCells = new Map();
for (const r of readCsv(`${DATA_DIR_RELATIVE}/GOC_ESG.csv`)) {
  const year = Number(r.Year);
  if (!esgCells.has(year)) esgCells.set(year, new Map());
  const byTicker = esgCells.get(year);
  if (!byTicker.has(r.Ticker)) byTicker.set(r.Ticker, {});
  byTicker.get(r.Ticker)[r.Code] = {
    value: optionalNum(r.Value, `GOC_ESG.csv line ${r.__line}`), status: r.Status, document: r.Document || null,
    page: r.Page ? Number(r.Page) : null, quote: r.Quote || null, method: r.Method || null,
  };
}

// ---------- records ----------
const excluded = [];
const candidates = [];
for (const input of inputRows) {
  const dataYear = num(input.Data_Year, "Data_Year");
  const ticker = input.Ticker;
  const key = `${dataYear}:${ticker}`;
  if (!companyByTicker.has(ticker)) throw new Error(`${key}: missing from cong_ty.csv.`);
  const esgYear = num(input.Nam_ESG || input.Data_Year, `${key} Nam_ESG`);
  if (!esgCells.get(esgYear)?.has(ticker)) { excluded.push({ dataYear, ticker, reason: `Không có báo cáo thường niên/phát triển bền vững năm ${esgYear} để chấm ESG` }); continue; }
  candidates.push(input);
}

// ESG peer percentile per decision period (data year) over the tickers that have a financial record and an ESG report
// for that period's ESG year (the current period 2026 uses the 2025 reports).
const esgScores = new Map();
const esgUniverse = new Map();
const esgYearOf = (input) => Number(input.Nam_ESG || input.Data_Year);
const groupOf = (ticker) => companyByTicker.get(ticker).Nhom_nganh;
const periodGroups = [...new Set(candidates.map((r) => `${r.Data_Year}|${groupOf(r.Ticker)}`))];
for (const periodGroup of periodGroups) {
  const [yearText, group] = periodGroup.split("|");
  const year = Number(yearText);
  const periodRows = candidates.filter((r) => Number(r.Data_Year) === year && groupOf(r.Ticker) === group);
  const byTicker = esgCells.get(esgYearOf(periodRows[0]));
  const tickers = periodRows.map((r) => r.Ticker);
  esgUniverse.set(`${year}:${group}`, tickers.length);
  const perTicker = new Map(tickers.map((t) => [t, { E: [], S: [], G: [] }]));
  for (const indicator of esgMeta) {
    const value = (t) => byTicker.get(t)?.[indicator.code]?.value ?? null;
    const isBool = indicator.type === "Bool";
    // Numeric N/A is excluded from its peer ranking; Boolean N/A counts as zero (workbook rule).
    const peers = isBool ? tickers.map((t) => value(t) ?? 0) : tickers.map(value).filter((v) => v !== null);
    for (const t of tickers) {
      if (!isBool && value(t) === null) continue;
      const observed = isBool ? value(t) ?? 0 : value(t);
      const worse = peers.filter((p) => (indicator.polarity === "(-)" ? p > observed : p < observed)).length;
      const tied = peers.filter((p) => p === observed).length;
      perTicker.get(t)[indicator.code[0]].push((worse + 0.5 * tied) / peers.length);
    }
  }
  for (const [t, pillars] of perTicker) {
    const avg = (arr) => (arr.length ? arr.reduce((s, x) => s + x, 0) / arr.length : 0);
    const E = avg(pillars.E), S = avg(pillars.S), G = avg(pillars.G);
    const cells = Object.values(byTicker.get(t));
    esgScores.set(`${year}:${t}`, { E, S, G, total: 0.4 * E + 0.35 * S + 0.25 * G,
      verifiedCells: cells.filter((c) => c.status === "OK").length, reviewCells: cells.filter((c) => c.status === "CAN_XEM").length, missingCells: cells.filter((c) => c.status === "KHONG_THAY").length });
  }
}

const records = candidates.map((input) => {
  const dataYear = num(input.Data_Year, "Data_Year");
  const forecastYear = num(input.Forecast_Year, `${dataYear} Forecast_Year`);
  const ticker = input.Ticker;
  const key = `${dataYear}:${ticker}`;
  const reference = referenceByKey.get(key);
  const price = returnsByKey.get(key);
  const esg = esgScores.get(key);
  if (!reference || !price || !esg) throw new Error(`${key}: missing reference, price or ESG row.`);
  const raw = {
    currentAssets: num(input.TS_ngan_han, `${key} current assets`), totalAssets: num(input.Tong_TS, `${key} total assets`),
    currentLiabilities: num(input.No_ngan_han, `${key} current liabilities`), totalLiabilities: num(input.Tong_No, `${key} total liabilities`),
    retainedEarnings: num(input.LN_chua_PP, `${key} retained earnings`), revenue: num(input.Doanh_thu, `${key} revenue`),
    profitBeforeTax: num(input.LNTT, `${key} PBT`), interestExpense: num(input.Chi_phi_lai_vay, `${key} interest`),
    closePrice: num(input.Gia_dong_cua, `${key} close price`), sharesOutstanding: num(input.KL_cp, `${key} shares`),
    marketCapitalization: num(input.Gia_dong_cua, `${key} close price`) * num(input.KL_cp, `${key} shares`) / 1_000_000,
    adjustedPriceStart: num(price.Gia_adj_dau, `${key} adjusted start`),
    adjustedPriceEnd: optionalNum(price.Gia_adj_cuoi, `${key} adjusted end`),
    beta: num(input.Beta, `${key} beta`),
  };
  if (raw.totalAssets <= 0 || raw.totalLiabilities <= 0 || raw.adjustedPriceStart <= 0) throw new Error(`${key}: invalid denominator or price.`);
  const ratios = {
    x1: ratio(raw.currentAssets - raw.currentLiabilities, raw.totalAssets, `${key} X1`),
    x2: ratio(raw.retainedEarnings, raw.totalAssets, `${key} X2`),
    x3: ratio(raw.profitBeforeTax + raw.interestExpense, raw.totalAssets, `${key} X3`),
    x4: ratio(raw.marketCapitalization, raw.totalLiabilities, `${key} X4`),
    x5: ratio(raw.revenue, raw.totalAssets, `${key} X5`),
  };
  const company = companyByTicker.get(ticker);
  const zOriginal = 1.2 * ratios.x1 + 1.4 * ratios.x2 + 3.3 * ratios.x3 + 0.6 * ratios.x4 + ratios.x5;
  const rFinOriginal = zOriginal >= safe ? rMin : zOriginal <= distress ? rMax : rMax - (rMax - rMin) * (zOriginal - distress) / (safe - distress);
  const model = ICB_NON_MANUFACTURING.has(company.Nganh) ? "Z″" : "Z";
  let zScore = zOriginal, zone, rFinBase = rFinOriginal, x4BookEquity = null;
  if (model === "Z″") {
    x4BookEquity = ratio(raw.totalAssets - raw.totalLiabilities, raw.totalLiabilities, `${key} X4″`);
    zScore = 6.56 * ratios.x1 + 3.26 * ratios.x2 + 6.72 * ratios.x3 + 1.05 * x4BookEquity;
    zone = zScore > Z2_SAFE ? "SAFE" : zScore >= Z2_DISTRESS ? "GREY" : "DISTRESS";
    rFinBase = zScore >= Z2_SAFE ? rMin : zScore <= Z2_DISTRESS ? rMax : rMax - (rMax - rMin) * (zScore - Z2_DISTRESS) / (Z2_SAFE - Z2_DISTRESS);
  } else {
    zone = zScore > safe ? "SAFE" : zScore >= distress ? "GREY" : "DISTRESS";
  }
  const appliedEvents = eventsByForecastKey.get(`${forecastYear}:${ticker}`) ?? [];
  const penaltyLevel = appliedEvents.reduce((max, event) => Math.max(max, event.level), 0);
  const penalty = penaltyByLevel.get(penaltyLevel);
  if (penalty === undefined) throw new Error(`${key}: missing OSINT penalty level ${penaltyLevel}.`);
  const riskFree = num(input.Rf, `${key} Rf`);
  const marketRiskPremium = num(input.MRP, `${key} MRP`);
  const capmExpected = riskFree + raw.beta * marketRiskPremium;
  const realizedReturn = raw.adjustedPriceEnd !== null ? raw.adjustedPriceEnd / raw.adjustedPriceStart - 1 : null;
  const tolerance = 1e-6;
  // The Python reference uses the original Z for every ticker: reconcile that, then apply Z″ where the rule says so.
  for (const [name, actual] of Object.entries({ X1: ratios.x1, X2: ratios.x2, X3: ratios.x3, X4: ratios.x4, X5: ratios.x5, Z_Score: zOriginal, R_fin_base: rFinOriginal, Ri_CAPM: capmExpected })) {
    reconcile(actual, num(reference[name], `kiem_tra ${key} ${name}`), `${key} ${name}`, tolerance);
  }
  reconcile(esg.total, num(reference.ESG_Total, `kiem_tra ${key} ESG_Total`), `${key} ESG_Total`, tolerance);
  return {
    dataYear, forecastYear, ticker,
    decisionDate: input.Ngay_quyet_dinh, priceDate: input.Ngay_gia, financialPeriod: input.Ky_BCTC,
    holdingPeriod: { start: price.Ngay_dau, end: price.Ngay_cuoi || null },
    raw,
    calculated: {
      altman: { ...ratios, model, x4BookEquity, zScore, zone, rFinBase, rFinTotal: rFinBase + penalty,
        zOriginal, thresholds: model === "Z″" ? { safe: Z2_SAFE, distress: Z2_DISTRESS } : { safe, distress } },
      osint: { penaltyLevel, penalty, events: appliedEvents, reviewed: OSINT_REVIEWED.has(ticker) },
      returns: { beta: raw.beta, riskFree, marketRiskPremium, capmExpected, adjustedPricePeriod: realizedReturn },
      esg: {
        pillars: { E: esg.E, S: esg.S, G: esg.G }, total: esg.total, sourceYear: esgYearOf(input), status: "pending_review",
        cells: { verified: esg.verifiedCells, review: esg.reviewCells, missing: esg.missingCells },
        method: "Per-indicator percentile within the same industry group; only cells that passed the automatic quote/page check count; numeric N/A excluded, Boolean N/A treated as zero; pillar weights 40/35/25.",
        peerGroup: groupOf(ticker),
        relativeUniverseSize: esgUniverse.get(`${dataYear}:${groupOf(ticker)}`),
      },
    },
    provenance: {
      sourceDataset: DATA_DIR_RELATIVE,
      rawCells: { financials: `GOC_ZSCORE.csv dòng ${input.__line}`, realizedPrices: `GOC_RREAL.csv dòng ${price.__line}`, esgSheet: `GOC_ESG.csv năm ${esgYearOf(input)}` },
      reconciliationCells: { financial: `kiem_tra.csv dòng ${reference.__line}`, esg: `kiem_tra.csv dòng ${reference.__line} (ESG_Total)` },
      financialStatementSourceLinks: null, status: "point_in_time_api_extract",
    },
  };
});

const keys = new Set(records.map((r) => `${r.dataYear}:${r.ticker}`));
if (keys.size !== records.length) throw new Error("Duplicate ticker-year records.");
const periods = [...new Set(records.map((r) => r.dataYear))].sort((a, b) => a - b);
const tickers = [...new Set(records.map((r) => r.ticker))].sort();
const payload = {
  dataset: "du_lieu_154_ma",
  engineVersion: "4.0.0-point-in-time-154",
  generatedAt: new Date().toISOString(), sourceWorkbook: WORKBOOK_RELATIVE, sourceDataset: DATA_DIR_RELATIVE,
  convention: "Năm dữ liệu t ↔ ngày ra quyết định 1/5/(t+1); chỉ dùng dữ liệu công bố trước ngày đó; nắm giữ 12 tháng.",
  periods, tickers, recordCount: records.length,
  companies: Object.fromEntries(tickers.map((t) => {
    const c = companyByTicker.get(t);
    return [t, { name: c.Ten.trim().replace(/\s+/g, " "), shortName: c.Ten_ngan.trim(), exchange: c.San, industry: c.Nganh,
      industryGroup: c.Nhom_nganh, dataset: c.Bo_du_lieu, altmanModel: ICB_NON_MANUFACTURING.has(c.Nganh) ? "Z″" : "Z" }];
  })),
  penaltyTable: Object.fromEntries([...penaltyByLevel].sort((a, b) => a[0] - b[0])),
  params: { zDistress: distress, zSafe: safe, rFinMin: rMin, rFinMax: rMax, z2Distress: Z2_DISTRESS, z2Safe: Z2_SAFE, market: marketParams },
  industryGroups: [...new Set(tickers.map((t) => companyByTicker.get(t).Nhom_nganh))].sort((a, b) => a.localeCompare(b, "vi")),
  esgIndicators: Object.fromEntries([...esgCells.keys()].sort().map((year) => [year, esgMeta.map(({ code, name, type, polarity }) => ({
    code, name, type, polarity,
    values: Object.fromEntries(tickers.filter((t) => esgCells.get(year).has(t)).map((t) => [t, esgCells.get(year).get(t)[code]?.value ?? null])),
  }))])),
  // Evidence per ESG cell: status (OK / CAN_XEM / KHONG_THAY), document, page, quote. Only OK cells enter the score.
  esgEvidence: Object.fromEntries([...esgCells].sort((a, b) => a[0] - b[0]).map(([year, byTicker]) => [year, Object.fromEntries([...byTicker].map(([t, cells]) => [t,
    Object.fromEntries(Object.entries(cells).map(([code, c]) => [code, { status: c.status, document: c.document, page: c.page, quote: c.quote, method: c.method }]))]))])),
  osintEvents: [...eventsByForecastKey.values()].flat().sort((a, b) => a.ticker.localeCompare(b.ticker) || a.decisionYear - b.decisionYear),
  osintReviewedTickers: [...OSINT_REVIEWED].sort(),
  excludedRecords: excluded,
  reconciliation: { reference: "kiem_tra.csv (independent Python implementation)", status: "financial_reconciled", metricsPerRecord: 9,
    note: "Z″ for non-manufacturing industries is computed in JS only (no Python reference yet); its inputs X1–X3 are reconciled.", rows: records.length, rowsWithoutRealizedReturn: records.filter((r) => r.calculated.returns.adjustedPricePeriod === null).length },
  optimizerReadiness: { ready: true, missing: [], note: "The portfolio service uses weekly adjusted prices (24 months before the decision date, Ledoit-Wolf shrinkage), SLSQP, and 0%–40% allocation bounds (same as the backtest)." },
  dataQuality: [
    "Financial statements, prices, shares and beta come from the VNDirect market-data API (unofficial); quarterly and annual availability dates follow VNDirect entry dates and the 90-day audit deadline.",
    "ESG values were extracted by an LLM from annual/sustainability reports with page and quote; only cells passing the automatic quote/number check are scored. Human review of a 100-cell random sample is in progress.",
    "OSINT sanctions history has been reviewed only for the original 9 tickers; P_OSINT = 0 for the other 145 means 'not yet reviewed', not 'no violations'.",
    "ESG percentiles are ranked within each industry group with the common 40/35/25 pillar weights; industry-specific weights and a minimum indicator count are not decided yet.",
    "Altman Z″ (non-manufacturing ICB industries) is a provisional team rule; book equity is derived as total assets − total liabilities.",
    "The 2025 Rf is a 10-year government bond auction yield proxy (4.00%), not the secondary-market 31/12 yield.",
    "Universe chosen on 2025 liquidity: earlier years carry survivorship bias. The 123 extended tickers have price series cut at the same last date as the 31 F&B tickers.",
  ],
  records: records.sort((a, b) => a.dataYear - b.dataYear || a.ticker.localeCompare(b.ticker)),
};
mkdirSync(dirname(OUTPUT), { recursive: true });
writeFileSync(OUTPUT, `${JSON.stringify(payload, null, 2)}\n`);
console.log(`✓ ${records.length} ticker-year rows (${tickers.length} mã, ${records.filter((r) => r.calculated.altman.model === "Z″").length} dùng Z″, ${periods.join(", ")}) recomputed and reconciled with kiem_tra.csv; ${excluded.length} excluded (no ESG report) → ${OUTPUT}`);
