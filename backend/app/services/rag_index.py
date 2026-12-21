"""Retrieval over the system's own data files (generated JSON + price CSV + VNDirect snapshot).

Each record becomes a short Vietnamese text chunk with a stable id and a pointer to the file it came from.
Retrieval is lexical BM25 with ticker/year boosting: deterministic, no embedding provider, no network.
Numbers in chunks are formatted by code; the LLM only quotes them (it never computes new figures).
"""

from __future__ import annotations

import csv
import json
import math
import os
import re
import threading
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from app.core.config import DATA_DIR, ROOT
from app.repositories import market_data

PRICE_PATH = Path(os.getenv("MARKET_PRICE_PATH") or ROOT / "data" / "market_prices_monthly.csv")
SNAPSHOT_PATH = Path(os.getenv("LATEST_FINANCIAL_DATA_PATH") or ROOT / "data" / "latest_financial_data.json")
INDEX_TICKER = "VNINDEX"
ZONE_LABEL = {"SAFE": "an toàn (Safe)", "GREY": "vùng xám (Grey)", "DISTRESS": "nguy cơ (Distress)"}
PILLAR_LABEL = {"E": "Môi trường", "S": "Xã hội", "G": "Quản trị"}
OSINT_TYPE = {"tax": "thuế", "environment": "môi trường", "securities": "chứng khoán", "administrative": "hành chính", "other": "khác"}


@dataclass(frozen=True)
class Chunk:
    id: str
    title: str
    text: str
    source: str  # file (and key) the chunk was built from
    tickers: frozenset[str] = field(default_factory=frozenset)
    years: frozenset[int] = field(default_factory=frozenset)


# ------------------------------------------------------------------ formatting (vi-VN)

def _num(value: Any, digits: int = 2) -> str:
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "có" if value else "không"
    if not isinstance(value, (int, float)):
        return str(value)
    text = f"{value:,.{digits}f}"
    return text.replace(",", "\0").replace(".", ",").replace("\0", ".")


def _pct(value: Any, digits: int = 2) -> str:
    return "—" if value is None else f"{_num(value * 100, digits)}%"


# ------------------------------------------------------------------ chunk builders

def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _company_names(engine: dict | None, companies: list | None) -> dict[str, str]:
    names = {c["ticker"]: c.get("name", c["ticker"]) for c in companies or [] if isinstance(c, dict) and c.get("ticker")}
    for item in (engine or {}).get("companies", []) or []:
        if isinstance(item, dict) and item.get("ticker"):
            names.setdefault(item["ticker"], item.get("name", item["ticker"]))
    return names


def _record_chunks(engine: dict, names: dict[str, str]) -> list[Chunk]:
    chunks = []
    for record in engine.get("records", []):
        ticker, year, forecast = record["ticker"], record["dataYear"], record["forecastYear"]
        calc, raw = record.get("calculated", {}), record.get("raw", {})
        altman, osint, returns, esg = calc.get("altman", {}), calc.get("osint", {}), calc.get("returns", {}), calc.get("esg", {})
        pillars = esg.get("pillars", {}) or {}
        esg_year = esg.get("sourceYear", year)
        realized = returns.get("adjustedPricePeriod")
        lines = [
            f"{ticker} – {names.get(ticker, ticker)}. Năm dữ liệu {year}, dùng dự báo năm {forecast}.",
            f"CAPM: beta (β) {_num(returns.get('beta'), 2)}; Rf {_pct(returns.get('riskFree'))}; MRP {_pct(returns.get('marketRiskPremium'))}; "
            f"lợi suất kỳ vọng Ri {_pct(returns.get('capmExpected'))}.",
            f"Lợi suất thực tế năm {forecast} (giá điều chỉnh): " + (_pct(realized) if realized is not None else "chưa có dữ liệu đủ năm") + ".",
            f"Altman Z-Score {_num(altman.get('zScore'), 2)}, vùng {ZONE_LABEL.get(altman.get('zone'), altman.get('zone'))}; "
            f"X1 {_num(altman.get('x1'), 3)}, X2 {_num(altman.get('x2'), 3)}, X3 {_num(altman.get('x3'), 3)}, X4 {_num(altman.get('x4'), 3)}, X5 {_num(altman.get('x5'), 3)}.",
            f"Rủi ro tài chính R_fin,base {_num(altman.get('rFinBase'), 2)}; P_OSINT {_num(osint.get('penalty'), 2)} (mức {osint.get('penaltyLevel', 0)}); "
            f"R_fin,total {_num(altman.get('rFinTotal'), 2)}.",
            "Sự kiện xử phạt/vi phạm đã duyệt tính vào năm dữ liệu này: "
            + ("; ".join(f"{e.get('authority') or e.get('violationType') or ''} – {e.get('summary') or e.get('title') or ''} (mức {e.get('level')})".strip(" –")
                         for e in osint.get("events", []) or []) or "không có") + ".",
            f"ESG tổng {_num(esg.get('total'), 4)} (E {_num(pillars.get('E'), 4)}, S {_num(pillars.get('S'), 4)}, G {_num(pillars.get('G'), 4)}), "
            f"dữ liệu ESG năm {esg_year}" + (f", trạng thái {esg['status']}" if esg.get("status") else "") + ".",
            f"BCTC (tỷ đồng): tài sản ngắn hạn {_num(raw.get('currentAssets'))}; tổng tài sản {_num(raw.get('totalAssets'))}; "
            f"nợ ngắn hạn {_num(raw.get('currentLiabilities'))}; tổng nợ {_num(raw.get('totalLiabilities'))}; "
            f"lợi nhuận chưa phân phối {_num(raw.get('retainedEarnings'))}; doanh thu {_num(raw.get('revenue'))}; "
            f"lợi nhuận trước thuế {_num(raw.get('profitBeforeTax'))}; chi phí lãi vay {_num(raw.get('interestExpense'))}; "
            f"vốn hoá {_num(raw.get('marketCapitalization'))}; giá đóng cửa {_num(raw.get('closePrice'))} nghìn đồng.",
        ]
        chunks.append(Chunk(
            id=f"engine:{ticker}:{year}",
            title=f"{ticker} năm dữ liệu {year} – chỉ số tài chính, ESG, rủi ro",
            text="\n".join(lines),
            source=f"data/generated/financial_engine.json · records[{ticker}, {year}]",
            tickers=frozenset({ticker}),
            years=frozenset({year, forecast}),
        ))
    return chunks


def _company_chunks(companies: list, engine: dict | None) -> list[Chunk]:
    years = sorted({r["dataYear"] for r in (engine or {}).get("records", [])})
    span = f"{years[0]}–{years[-1]}" if years else "—"
    chunks = []
    for c in companies:
        ticker = c.get("ticker")
        if not ticker:
            continue
        chunks.append(Chunk(
            id=f"company:{ticker}",
            title=f"Hồ sơ {ticker} – {c.get('name', ticker)}",
            text=(f"{ticker} là {c.get('name', ticker)}, niêm yết sàn {c.get('exchange', '—')}, nhóm ngành {c.get('subsector', '—')}. "
                  f"Hệ thống có dữ liệu năm {span}; hồ sơ đang hiển thị năm dữ liệu {c.get('dataYear', '—')} (dự báo {c.get('forecastYear', '—')})."),
            source=f"data/generated/companies.json · {ticker}",
            tickers=frozenset({ticker}),
        ))
    return chunks


def _osint_chunks(events: list) -> list[Chunk]:
    chunks = []
    for index, e in enumerate(events):
        ticker = e.get("ticker", "")
        year = e.get("decisionYear")
        chunks.append(Chunk(
            id=f"osint:{e.get('id') or f'{ticker}-{index}'}",
            title=f"Sự kiện OSINT {ticker} {e.get('date', year)} – {OSINT_TYPE.get(e.get('type'), e.get('type', ''))}",
            text=(f"Sự kiện đã duyệt của {ticker}: {e.get('title', '')}. Cơ quan/nguồn: {e.get('source', '—')}. "
                  f"Thời điểm: {e.get('date', '—')}" + (f" ({e['dateNote']})" if e.get("dateNote") else "") + ". "
                  f"Loại: {OSINT_TYPE.get(e.get('type'), e.get('type', '—'))}; mức {e.get('severity', '—')}, P_OSINT +{_num(e.get('penalty'), 2)}; "
                  f"năm quyết định {year}, tính vào dự báo năm {e.get('forecastYear', '—')}. URL: {e.get('url', '—')}"),
            source=f"data/generated/osint_events.json · {e.get('id', index)}",
            tickers=frozenset({ticker}) if ticker else frozenset(),
            years=frozenset({y for y in (year, e.get("forecastYear")) if isinstance(y, int)}),
        ))
    return chunks


def _esg_indicator_chunks(engine: dict) -> list[Chunk]:
    chunks = []
    for year, indicators in (engine.get("esgIndicators") or {}).items():
        for ind in indicators:
            values = ind.get("values", {}) or {}
            listed = "; ".join(f"{t} {_num(v, 2) if isinstance(v, (int, float)) and not isinstance(v, bool) else ('N/A' if v is None else v)}"
                               for t, v in values.items())
            code = ind.get("code", "")
            chunks.append(Chunk(
                id=f"esg:{code}:{year}",
                title=f"Chỉ tiêu ESG {code} năm {year} – {ind.get('name', '')}",
                text=(f"Chỉ tiêu {code} ({PILLAR_LABEL.get(code[:1], code[:1])}) năm {year}: {ind.get('name', '')}. "
                      f"Kiểu {ind.get('type', '—')}, chiều {ind.get('polarity', '—')}. Giá trị công bố: {listed}."),
                source=f"data/generated/financial_engine.json · esgIndicators[{year}][{code}]",
                tickers=frozenset(values),
                years=frozenset({int(year)}),
            ))
    return chunks


def _method_chunks(engine: dict, methodology: dict | None) -> list[Chunk]:
    chunks = []
    params = engine.get("params", {}) or {}
    penalty = engine.get("penaltyTable", {}) or {}
    chunks.append(Chunk(
        id="method:params",
        title="Tham số mô hình: ngưỡng Altman, R_fin, bảng phạt OSINT",
        text=(f"Altman Z (1968): vùng Distress dưới {_num(params.get('zDistress'))}, Safe trên {_num(params.get('zSafe'))}. "
              f"R_fin,base nội suy tuyến tính từ {_num(params.get('rFinMin'))} đến {_num(params.get('rFinMax'))}. "
              "Bảng P_OSINT theo mức: " + "; ".join(f"mức {k} = {_num(v)}" for k, v in penalty.items()) +
              ". P_OSINT lấy mức cao nhất trong năm, không cộng dồn. R_fin,total = R_fin,base + P_OSINT."),
        source="data/generated/financial_engine.json · params, penaltyTable",
    ))
    for year, m in (params.get("market") or {}).items():
        chunks.append(Chunk(
            id=f"method:market:{year}",
            title=f"Rf và MRP năm dữ liệu {year}",
            text=(f"Năm dữ liệu {year} (dự báo {m.get('forecastYear', '—')}): lãi suất phi rủi ro Rf {_pct(m.get('riskFree'))}, "
                  f"phần bù rủi ro thị trường MRP {_pct(m.get('marketRiskPremium'))}. Nguồn: {m.get('source', '—')}."),
            source=f"data/generated/financial_engine.json · params.market[{year}]",
            years=frozenset({int(year)}),
        ))
    if methodology:
        parts = [f"{k}: {v}" for k, v in methodology.items() if isinstance(v, str)]
        chunks.append(Chunk(
            id="method:summary",
            title="Phương pháp tính và nguồn dữ liệu",
            text="Công thức và nguồn: " + " | ".join(parts) + ". Chỉ số tính: " + ", ".join(methodology.get("calculatedMetrics", [])) + ".",
            source="data/generated/methodology.json",
        ))
    return chunks


def _price_chunks(path: Path) -> list[Chunk]:
    if not path.exists():
        return []
    try:
        with path.open(encoding="utf-8-sig", newline="") as source:
            rows = list(csv.DictReader(source))
    except (OSError, csv.Error):
        return []
    columns = [c for c in (rows[0].keys() if rows else []) if c != "date"]
    by_year: dict[tuple[str, int], list[tuple[str, str]]] = {}
    for row in rows:
        day = row.get("date", "")
        if len(day) < 7:
            continue
        for col in columns:
            value = (row.get(col) or "").strip()
            if value:
                by_year.setdefault((col, int(day[:4])), []).append((day[:7], value))
    chunks = []
    for (col, year), points in sorted(by_year.items()):
        unit = "điểm" if col == INDEX_TICKER else "nghìn đồng, giá điều chỉnh"
        listed = "; ".join(f"{month} {_num(float(value), 2)}" for month, value in points)
        first, last = float(points[0][1]), float(points[-1][1])
        chunks.append(Chunk(
            id=f"price:{col}:{year}",
            title=f"Giá cuối tháng {col} năm {year}",
            text=(f"Giá đóng cửa cuối tháng của {col} năm {year} ({unit}): {listed}. "
                  f"Tháng đầu {points[0][0]} là {_num(first, 2)}, tháng cuối {points[-1][0]} là {_num(last, 2)}."),
            source=f"{path.relative_to(ROOT) if path.is_relative_to(ROOT) else path.name} · {col}, {year}",
            tickers=frozenset({col}),
            years=frozenset({year}),
        ))
    return chunks


def _snapshot_chunks_from_snapshot(snapshot: dict | None, source_label: str) -> list[Chunk]:
    if not isinstance(snapshot, dict):
        return []
    chunks = []
    for ticker, data in (snapshot.get("fundamentals") or {}).items():
        items = [i for i in data.get("items", []) if isinstance(i, dict) and i.get("value") not in (None, "")][:40]
        listed = "; ".join(f"{i.get('label')} {_num(i['value'], 2) if isinstance(i['value'], (int, float)) else i['value']}" + (f" {i['unit']}" if i.get("unit") else "")
                           for i in items)
        period = str(data.get("period") or "")
        years = {int(y) for y in re.findall(r"20\d\d", period)}
        chunks.append(Chunk(
            id=f"vndirect:{ticker}",
            title=f"BCTC mới nhất {ticker} từ VNDirect – kỳ {period or '—'}",
            text=(f"Báo cáo tài chính kỳ {period or '—'} của {ticker} (ngày công bố {data.get('reportDate') or '—'}), "
                  f"tải từ {snapshot.get('provider', 'VNDirect')} lúc {snapshot.get('fetchedAt', '—')}. Chưa được đối chiếu với workbook. "
                  f"Chỉ tiêu: {listed}."),
            source=f"{source_label} · fundamentals[{ticker}]",
            tickers=frozenset({ticker}),
            years=frozenset(years),
        ))
    return chunks


def _snapshot_chunks(path: Path) -> list[Chunk]:
    snapshot = _read_json(path) if path.exists() else None
    return _snapshot_chunks_from_snapshot(snapshot, path.name)


def _price_chunks_from_rows(rows: list[dict], source_label: str) -> list[Chunk]:
    by_year: dict[tuple[str, int], list[tuple[str, str]]] = {}
    for row in rows:
        day = str(row.get("date") or "")
        if len(day) < 7:
            continue
        for col, value in row.items():
            if col == "date" or value is None or value == "":
                continue
            by_year.setdefault((str(col).upper(), int(day[:4])), []).append((day[:7], str(value)))
    chunks = []
    for (col, year), points in sorted(by_year.items()):
        unit = "điểm" if col == INDEX_TICKER else "nghìn đồng, giá điều chỉnh"
        listed = "; ".join(f"{month} {_num(float(value), 2)}" for month, value in points)
        first, last = float(points[0][1]), float(points[-1][1])
        chunks.append(Chunk(
            id=f"price:{col}:{year}",
            title=f"Giá cuối tháng {col} năm {year}",
            text=(f"Giá đóng cửa cuối tháng của {col} năm {year} ({unit}): {listed}. "
                  f"Tháng đầu {points[0][0]} là {_num(first, 2)}, tháng cuối {points[-1][0]} là {_num(last, 2)}."),
            source=f"{source_label} · {col}, {year}",
            tickers=frozenset({col}),
            years=frozenset({year}),
        ))
    return chunks


def build_chunks(data_dir: Path | None = None, price_path: Path | None = None, snapshot_path: Path | None = None) -> list[Chunk]:
    data_dir = data_dir or DATA_DIR
    engine = _read_json(data_dir / "financial_engine.json") or {}
    companies = _read_json(data_dir / "companies.json") or []
    events = _read_json(data_dir / "osint_events.json") or []
    methodology = _read_json(data_dir / "methodology.json")
    names = _company_names(engine, companies)
    chunks: list[Chunk] = []
    chunks += _company_chunks(companies, engine)
    if engine:
        chunks += _record_chunks(engine, names)
        chunks += _esg_indicator_chunks(engine)
        chunks += _method_chunks(engine, methodology)
    chunks += _osint_chunks(events)
    use_db = price_path is None and snapshot_path is None and market_data.enabled()
    db_prices = None
    db_snapshot = None
    if use_db:
        try:
            db_prices = market_data.load_price_rows("monthly")
        except Exception:
            db_prices = None
        try:
            db_snapshot = market_data.load_latest_snapshot()
        except Exception:
            db_snapshot = None
    if db_prices:
        chunks += _price_chunks_from_rows(db_prices, "market_data.market_prices_monthly")
    else:
        chunks += _price_chunks(price_path or PRICE_PATH)
    if db_snapshot:
        chunks += _snapshot_chunks_from_snapshot(db_snapshot, "market_data")
    else:
        chunks += _snapshot_chunks(snapshot_path or SNAPSHOT_PATH)
    return chunks


# ------------------------------------------------------------------ BM25 retrieval

def _fold(text: str) -> str:
    text = text.lower().replace("đ", "d")
    return "".join(ch for ch in unicodedata.normalize("NFD", text) if unicodedata.category(ch) != "Mn")


STOPWORDS = set("""cua la bao nhieu co khong va thi nhung cac cho toi ban gi nao nay do voi trong hay duoc mot nhu the ra
sao hoi biet xem giup minh oi a nhe vay roi den tu theo ve la_gi bi""".split())

# Words in the question that say which kind of record is wanted (folded, no diacritics).
KIND_HINTS = {
    "engine": ["z score", "zscore", "altman", "capm", "beta", "loi suat", "ky vong", "rui ro", "r_fin", "rfin", "diem esg", "esg tong",
               "von hoa", "doanh thu", "loi nhuan", "tai san", "no ngan han", "tong no", "x1", "x2", "x3", "x4", "x5", "vung", "p_osint"],
    "price": ["gia", "dong cua", "co phieu tang", "co phieu giam", "vn index", "vnindex", "thang"],
    "osint": ["xu phat", "vi pham", "osint", "su kien", "truy thu", "thanh tra", "phat tien", "quyet dinh"],
    "esg": ["chi tieu", "phat thai", "nang luong", "nuoc", "nhan vien", "hoi dong", "cong bo", "e_", "s_", "g_"],
    "method": ["rf", "mrp", "cong thuc", "phuong phap", "nguong", "bang phat", "phi rui ro", "phan bu", "tham so"],
    "vndirect": ["vndirect", "moi nhat", "quy", "bao cao tai chinh moi"],
    "company": ["san", "nganh", "ten cong ty", "niem yet", "la cong ty"],
}


def tokenize(text: str) -> list[str]:
    return [t for t in re.findall(r"[a-z0-9_]+", _fold(text)) if t not in STOPWORDS]


def _kinds(query: str) -> set[str]:
    folded = " " + " ".join(re.findall(r"[a-z0-9_]+", _fold(query))) + " "
    return {kind for kind, hints in KIND_HINTS.items()
            if any((f" {h}" in folded) if h.endswith("_") else (f" {h} " in folded) for h in hints)}


class RagIndex:
    def __init__(self, chunks: list[Chunk]):
        self.chunks = chunks
        self.docs = [tokenize(f"{c.title} {c.title} {c.text}") for c in chunks]
        self.tf = [Counter(d) for d in self.docs]
        self.avg_len = sum(len(d) for d in self.docs) / len(self.docs) if self.docs else 0
        df = Counter(term for d in self.docs for term in set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}
        self.known_tickers = {t for c in chunks for t in c.tickers}

    def detect(self, text: str) -> tuple[set[str], set[int]]:
        upper = set(re.findall(r"\b[A-Z]{3,7}\b", text.upper()))
        tickers = {t for t in upper if t in self.known_tickers}
        if "VN-INDEX" in text.upper() or "VN INDEX" in text.upper():
            tickers.add(INDEX_TICKER)
        years = {int(y) for y in re.findall(r"\b(20[0-4]\d)\b", text)}
        return tickers, years

    def search(self, query: str, k: int = 8, context: str = "") -> list[tuple[Chunk, float]]:
        terms = tokenize(query)
        if not terms or not self.chunks:
            return []
        tickers, years = self.detect(query)
        if not tickers and context:  # follow-up such as "còn năm 2023?" keeps the ticker of the earlier question
            tickers = self.detect(context)[0]
        kinds = _kinds(query)
        k1, b = 1.5, 0.75
        scored = []
        for chunk, tf, doc in zip(self.chunks, self.tf, self.docs):
            score = 0.0
            for term in terms:
                freq = tf.get(term)
                if freq:
                    score += self.idf[term] * freq * (k1 + 1) / (freq + k1 * (1 - b + b * len(doc) / self.avg_len))
            if score <= 0 and not (tickers and chunk.tickers & tickers and len(chunk.tickers) <= 2):
                continue
            score = max(score, 1.0)  # a record of the asked ticker stays eligible even without word overlap
            if tickers and chunk.tickers:
                # ESG indicator chunks list every ticker, so only a narrow match counts as "about this ticker".
                score *= (3.0 if len(chunk.tickers) <= 2 else 1.2) if chunk.tickers & tickers else 0.2
            if years and chunk.years:
                score *= 2.0 if chunk.years & years else 0.4
            elif not years and chunk.years:
                score *= 1 + 0.04 * (max(chunk.years) - 2020)  # no period asked: lean towards the latest data
            if kinds:
                score *= 2.5 if chunk.id.split(":", 1)[0] in kinds else 0.6
            scored.append((chunk, score))
        # Ties (e.g. no year in the question) prefer the most recent period.
        scored.sort(key=lambda item: (item[1], max(item[0].years, default=0)), reverse=True)
        # Keep the context varied: at most half of the slots for one kind of record.
        per_kind, picked = Counter(), []
        for chunk, score in scored:
            kind = chunk.id.split(":", 1)[0]
            if per_kind[kind] >= max(2, k // 2):
                continue
            per_kind[kind] += 1
            picked.append((chunk, score))
            if len(picked) == k:
                break
        return picked


_lock = threading.Lock()
_cache: dict[str, Any] = {"key": None, "index": None}


def _signature() -> tuple:
    paths = [DATA_DIR / name for name in ("financial_engine.json", "companies.json", "osint_events.json", "methodology.json")]
    paths += [PRICE_PATH, SNAPSHOT_PATH]
    file_signature = tuple((str(p), p.stat().st_mtime_ns if p.exists() else 0) for p in paths)
    return file_signature + (("market_data", market_data.latest_snapshot_signature() if market_data.enabled() else None),)


def get_index() -> RagIndex:
    """Build once, rebuild when any source file changes (e.g. after npm run data or a VNDirect sync)."""
    key = _signature()
    with _lock:
        if _cache["key"] != key:
            _cache["index"] = RagIndex(build_chunks())
            _cache["key"] = key
        return _cache["index"]


# ------------------------------------------------------------------ answer checks

_NUMBER = re.compile(r"\d[\d.,]*\d|\d")


def _digits(token: str) -> str:
    return re.sub(r"[.,]", "", token).lstrip("0").rstrip("0")


def unverified_numbers(answer: str, cited: list[Chunk], question: str = "") -> list[str]:
    """Numbers in the answer that do not occur in any cited chunk (or the question). Single digits are ignored."""
    allowed = {_digits(t) for c in cited for t in _NUMBER.findall(f"{c.title} {c.text}")}
    allowed |= {_digits(t) for t in _NUMBER.findall(question)}
    missing = []
    for token in _NUMBER.findall(answer):
        digits = _digits(token)
        if len(re.sub(r"\D", "", token)) < 2 or not digits:
            continue
        if digits not in allowed and token not in missing:
            missing.append(token)
    return missing
