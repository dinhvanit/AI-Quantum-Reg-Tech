#!/usr/bin/env python3
"""Số liệu quý, ngày công bố (point-in-time) và dòng TTM cho danh mục chốt cuối năm.

    python3 lay_so_lieu_quy.py                       # 31 mã tầng 1, chốt ngày 2026-12-27
    python3 lay_so_lieu_quy.py --ngay-chot 2026-12-27 --gia-moi   # tải lại giá đến hôm nay

Nguyên tắc point-in-time: tại ngày chốt chỉ dùng báo cáo có NGÀY KHẢ DỤNG <= ngày chốt.
- Báo cáo quý: ngày khả dụng = ngày VNDirect nhập số liệu kỳ đó (createdDate sớm nhất).
- BCTC năm đã kiểm toán: số năm trên API được nhập ngay từ BCTC quý 4 (chưa kiểm toán), nên
  createdDate KHÔNG phải ngày có bản kiểm toán. Dùng ngày muộn nhất trong: hạn luật 90 ngày (31/3),
  createdDate, và ngày tệp "đã kiểm toán" được đăng trên CafeF (đọc từ tên tệp nếu có).
  Lấy ngày muộn nhất để không bao giờ dùng số trước khi nó thật sự có.

TTM (12 tháng gần nhất) = tổng 4 quý gần nhất đã khả dụng (với ngày chốt 27/12/2026: Q4/2025 + Q1..Q3/2026),
tương đương năm 2025 + 9 tháng 2026 − 9 tháng 2025. Khoản mục cân đối lấy tại cuối quý gần nhất.

Kết quả (thư mục ket_qua/):
    bctc_quy.csv            số liệu từng quý (tỷ đồng) + ngày công bố
    ngay_kha_dung.csv       ngày khả dụng của mọi kỳ báo cáo (quý và năm), kèm căn cứ
    GOC_ZSCORE_TTM.csv      dòng đầu vào mô hình tại ngày chốt, đúng 16 cột như GOC_ZSCORE.csv
    kiem_tra_quy.csv        tổng 4 quý so với số năm (phát hiện quý bị cộng dồn, thiếu quý)
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path

from lay_du_lieu_tai_chinh import ITEMS, INDEX_BY_FLOOR, beta, last_on_or_before, load, q

TANG1 = ("VNM,MSN,SAB,MCH,KDC,PAN,QNS,MCM,DBC,HAG,BAF,VHC,ANV,SBT,HNG,NAF,IDI,MML,HSL,LSS,FMC,HNM,"
         "CTP,VLC,MPC,TSC,CMX,SLS,ANT,AFX,IDP").split(",")
DONG_TIEN = ["Doanh_thu", "LNTT", "Chi_phi_lai_vay"]           # khoản mục trong kỳ: cộng 4 quý
CAN_DOI = ["TS_ngan_han", "Tong_TS", "No_ngan_han", "Tong_No", "LN_chua_PP"]  # khoản mục thời điểm
KK = Path("/private/tmp/claude-501/s/374626397447/scratchpad/kk")  # danh mục tệp CafeF đã lưu


def ngay_tu_ten_tep(link: str) -> str | None:
    """Ngày đăng tệp trên CafeF, đọc từ tên tệp: ..._DDMMYYYYhhmmss.pdf, ..._<unix>.pdf hoặc ?v=<ms>."""
    m = re.search(r"_(\d{2})(\d{2})(20\d{2})\d{6}\.pdf", link)
    if m:
        try:
            return date(int(m[3]), int(m[2]), int(m[1])).isoformat()
        except ValueError:
            pass
    m = re.search(r"_(1[5-9]\d{8})\.pdf", link)
    if m:
        return datetime.fromtimestamp(int(m[1])).date().isoformat()
    m = re.search(r"\?v=(1[5-9]\d{11})", link)
    if m:
        return datetime.fromtimestamp(int(m[1]) / 1000).date().isoformat()
    return None


def ngay_kiem_toan_cafef(ma: str) -> dict[int, str]:
    f = KK / f"{ma}.json"
    if not f.exists():
        return {}
    kq: dict[int, str] = {}
    for x in json.load(open(f))["Data"] or []:
        if "kiểm toán" in x["Name"].lower() and x["Quarter"] == 5:
            d = ngay_tu_ten_tep(x["Link"])
            if d and (x["Year"] not in kq or d < kq[x["Year"]]):
                kq[x["Year"]] = d
    return kq


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ma")
    ap.add_argument("--ngay-chot", default="2026-12-27")
    ap.add_argument("--gia-moi", action="store_true", help="Tải lại giá (mặc định dùng giá đã lưu trong raw/)")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "ket_qua"))
    a = ap.parse_args()
    ma_list = a.ma.split(",") if a.ma else TANG1
    out = Path(a.out); raw = out / "raw"
    chot = a.ngay_chot

    indexes = {}
    for code in INDEX_BY_FLOOR.values():
        rows = load(f"vnmarket_prices?sort=date&size=9999&q={q(code=code, date='gte:2018-01-01')}",
                    raw / f"{code}_prices.json", not a.gia_moi)
        indexes[code] = {r["date"]: r["close"] for r in rows}

    quy_rows, ngay_rows, ttm_rows, kt_rows = [], [], [], []
    for n, ma in enumerate(ma_list, 1):
        print(f"[{n}/{len(ma_list)}] {ma}", flush=True)
        qd = load(f"financial_statements?size=10000&q={q(code=ma, reportType='QUARTER', modelType='1,2', fiscalDate='gte:2020-01-01')}",
                  raw / f"{ma}_bctc_quy.json", False)
        nd = load(f"financial_statements?size=10000&q={q(code=ma, reportType='ANNUAL', modelType='1,2', fiscalDate='gte:2020-01-01')}",
                  raw / f"{ma}_bctc.json", True)
        prices = load(f"stock_prices?sort=date&size=9999&q={q(code=ma, date='gte:2018-01-01')}",
                      raw / f"{ma}_prices.json", not a.gia_moi)
        info = load(f"stocks?q={q(code=ma)}", raw / f"{ma}_stock.json", True)
        shares = load(f"ratios?sort=reportDate&size=200&q={q(code=ma, itemCode='51004')}",
                      raw / f"{ma}_shares.json", not a.gia_moi)
        prices.sort(key=lambda r: r["date"])

        def gom(rows):
            ky, tao = {}, {}
            for r in rows:
                ky.setdefault(r["fiscalDate"], {})[int(r["itemCode"])] = r["numericValue"]
                c = (r.get("createdDate") or "")[:10]
                if c and (r["fiscalDate"] not in tao or c < tao[r["fiscalDate"]]):
                    tao[r["fiscalDate"]] = c
            return ky, tao

        quy, tao_q = gom(qd)
        nam, tao_n = gom(nd)
        kt = ngay_kiem_toan_cafef(ma)

        def ty(v, k):
            x = v.get(ITEMS[k])
            return None if x is None else round((abs(x) if k == "Chi_phi_lai_vay" else x) / 1e9, 2)

        for p in sorted(quy):
            quy_rows.append({"Ticker": ma, "Ky": p, "Ngay_cong_bo": tao_q.get(p, ""),
                             **{k: ty(quy[p], k) for k in CAN_DOI + DONG_TIEN}})
            ngay_rows.append({"Ticker": ma, "Loai": "Quý", "Ky": p, "Ngay_kha_dung": tao_q.get(p, ""),
                              "Can_cu": "ngày VNDirect nhập số liệu quý"})
        for p in sorted(nam):
            y = int(p[:4])
            han = (date.fromisoformat(p) + timedelta(days=90)).isoformat()
            ung_vien = [("hạn luật 90 ngày", han)]
            if tao_n.get(p): ung_vien.append(("ngày VNDirect nhập", tao_n[p]))
            if kt.get(y): ung_vien.append(("ngày đăng bản kiểm toán trên CafeF", kt[y]))
            can_cu, d = max(ung_vien, key=lambda t: t[1])
            ngay_rows.append({"Ticker": ma, "Loai": "Năm (kiểm toán)", "Ky": p, "Ngay_kha_dung": d,
                              "Can_cu": can_cu + "; " + ", ".join(f"{a}: {b}" for a, b in ung_vien)})
            # Kiểm tra: 4 quý của năm cộng lại có khớp số năm không (chỉ năm có đủ 4 quý kết thúc trong 12 tháng)
            q4 = sorted(k for k in quy if date.fromisoformat(p) - timedelta(days=365) < date.fromisoformat(k) <= date.fromisoformat(p))
            if len(q4) == 4:
                for k in ("Doanh_thu", "LNTT"):
                    s = sum((ty(quy[x], k) or 0) for x in q4); v = ty(nam[p], k)
                    lech = None if not v else round(100 * (s - v) / abs(v), 2)
                    kt_rows.append({"Ticker": ma, "Nam": p, "Chi_tieu": k, "Tong_4_quy": round(s, 2), "So_nam": v,
                                    "Lech_%": lech, "Ket_qua": "OK" if lech is not None and abs(lech) <= 2 else "XEM"})

        # ---- dòng TTM tại ngày chốt ----
        co = sorted(p for p in quy if tao_q.get(p) and tao_q[p] <= chot)
        if len(co) < 4:
            print(f"   {ma}: không đủ 4 quý khả dụng"); continue
        bon = co[-4:]
        lien_tuc = all(0 < (date.fromisoformat(b) - date.fromisoformat(a)).days < 100 for a, b in zip(bon, bon[1:]))
        cuoi = quy[bon[-1]]
        v = {k: ty(cuoi, k) for k in CAN_DOI}
        for k in DONG_TIEN:
            v[k] = round(sum((ty(quy[p], k) or 0) for p in bon), 2)
        px = last_on_or_before(prices, chot)
        sh = [r["value"] for r in sorted(shares, key=lambda r: r["reportDate"]) if r.get("value") and r["reportDate"] <= chot]
        floor = info[0].get("floor", "") if info else ""
        b, _ = beta(prices, indexes[INDEX_BY_FLOOR.get(floor, "VNINDEX")], min(chot, px["date"])) if px else (None, 0)
        ttm_rows.append({
            "Data_Year": f"TTM-{bon[-1]}", "Forecast_Year": int(chot[:4]) + 1, "Ticker": ma,
            **{k: v[k] for k in ["TS_ngan_han", "Tong_TS", "No_ngan_han", "Tong_No", "LN_chua_PP", "Doanh_thu", "LNTT", "Chi_phi_lai_vay"]},
            "Gia_dong_cua": px["close"] if px else None, "KL_cp": int(sh[-1]) if sh else None,
            "Beta": None if b is None else round(b, 2), "Rf": "", "MRP": "",
            "Cac_quy": "+".join(bon), "Ngay_gia": px["date"] if px else "",
            "Kiem_tra": "OK" if lien_tuc and all(v[k] is not None for k in CAN_DOI) else "XEM: quý không liên tục hoặc thiếu khoản mục",
        })

    def ghi(ten, rows):
        if not rows: return
        with open(out / ten, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    ghi("bctc_quy.csv", quy_rows); ghi("ngay_kha_dung.csv", ngay_rows)
    ghi("GOC_ZSCORE_TTM.csv", ttm_rows); ghi("kiem_tra_quy.csv", kt_rows)
    print(f"Xong: {len(quy_rows)} kỳ quý, {len(ttm_rows)} dòng TTM, kiểm tra {sum(r['Ket_qua']=='OK' for r in kt_rows)}/{len(kt_rows)} OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
