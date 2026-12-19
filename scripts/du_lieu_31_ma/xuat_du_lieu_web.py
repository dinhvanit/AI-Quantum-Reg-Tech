#!/usr/bin/env python3
"""Xuất dữ liệu 31 mã tầng 1 cho web (repo AI-Quantum-Reg-Tech), theo quy ước NGÀY RA QUYẾT ĐỊNH.

Năm dữ liệu t (2021–2025) ↔ ngày quyết định D = 1/5/(t+1), nắm giữ đến 1/5/(t+2) (năm dự báo t+1).
Tại D chỉ dùng dữ liệu đã công bố trước D (cùng cách tính với backtest.py):
  - Tài chính: kỳ mới nhất đã khả dụng (BCTC năm kiểm toán; nếu chưa có thì 4 quý gần nhất).
  - Giá đóng cửa thực, số cổ phiếu, beta tuần 24 tháng: đến phiên cuối trước D.
  - ESG: báo cáo năm t, chỉ ô máy tự kiểm tra OK (ô khác = thiếu); E_02 = E_01 / doanh thu (tỷ đồng).
  - Rf, MRP: theo năm dữ liệu t (sheet Params).
Lợi suất thực tế: giá điều chỉnh phiên cuối trước D → phiên cuối trước 1/5/(t+2); để trống nếu kỳ chưa kết thúc.

Ghi vào <repo>/data/du_lieu_31_ma/:
  cong_ty.csv, GOC_ZSCORE.csv, GOC_RREAL.csv, GOC_ESG.csv,
  kiem_tra.csv (X1–X5, Z, R_fin, CAPM do Python tính — để build JS đối chiếu chéo).
và ghi đè <repo>/data/market_prices_monthly.csv, market_prices_weekly.csv (31 mã + VNINDEX).
Chạy: python xuat_du_lieu_web.py [đường_dẫn_repo]
"""
from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from backtest import (CHI_SO, DL, ESG_DIR, ESG_LOAI, INDEX, PARAMS, R_MAX, R_MIN, RAW, TANG1, TC, Z_DISTRESS,
                      Z_SAFE, beta, diem_esg, doc, esg_nam, gia_truoc, tai_chinh)

REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "Code/AI-Quantum-Reg-Tech"
OUT = REPO / "data/du_lieu_31_ma"
NAM = range(2021, 2027)
# Kỳ hiện tại: quyết định cho năm 2027, chốt ngày 27/12/2026 (chung kết). Tài chính = 4 quý gần nhất, ESG = năm 2025,
# Rf/MRP tạm lấy theo năm dữ liệu 2025 (MRP Damodaran 1/2026 là bản mới nhất); nhóm Tài chính cập nhật Rf ngày 26/12.
KY_HIEN_TAI = {2026: dict(D="2026-12-27", nam_esg=2025, params=2025)}
TEN_TAI_LIEU = {"BCTN": "Báo cáo thường niên", "BCPTBV": "Báo cáo phát triển bền vững"}


def ghi(ten, dong, cot):
    with open(OUT / ten, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cot)
        w.writeheader()
        w.writerows(dong)
    print(f"✓ {ten}: {len(dong)} dòng")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    nganh = {r["Ticker"]: r for r in csv.DictReader(open(TC / "ket_qua/danh_sach_ma.csv", encoding="utf-8-sig"))}

    cong_ty = []
    for ma in TANG1:
        s = doc(RAW / f"{ma}_stock.json")[0]
        cong_ty.append(dict(Ticker=ma, Ten=s["companyName"], Ten_ngan=s.get("shortName") or s["companyName"],
                            San=s["floor"], Nganh=nganh.get(ma, {}).get("Nganh", "")))
    ghi("cong_ty.csv", cong_ty, list(cong_ty[0]))

    zs, rr, kt, esg = [], [], [], []
    for t in NAM:
        hien_tai = KY_HIEN_TAI.get(t)
        D, ket_thuc = (hien_tai["D"], None) if hien_tai else (f"{t + 1}-05-01", f"{t + 2}-05-01")
        nam_esg = hien_tai["nam_esg"] if hien_tai else t
        rf, mrp = PARAMS[hien_tai["params"] if hien_tai else t]
        esg_t = {}
        for r in csv.DictReader(open(ESG_DIR / f"ESG_{nam_esg}.csv", encoding="utf-8-sig")):
            esg_t.setdefault(r["Ma"], []).append(r)
        for ma in TANG1:
            g, ky = tai_chinh(ma, D)
            px = gia_truoc(DL[ma]["gia"], D)
            if g is None or px is None or not g["Tong_TS"] or not g["Tong_No"]:
                print(f"  bỏ {t} {ma}: thiếu tài chính hoặc giá"); continue
            idx = {r["date"]: r["close"] for r in CHI_SO[INDEX.get(px.get("floor"), "VNINDEX")]}
            b, _ = beta(DL[ma]["gia"], idx, px["date"])
            if b is None:
                print(f"  bỏ {t} {ma}: không đủ tuần để tính beta"); continue
            cp = [v for dte, v in DL[ma]["cp"] if dte < D]
            kl = cp[-1] if cp else (g.get("Von_gop") or 0) * 1e9 / 10_000
            von_hoa = px["close"] * kl / 1e6
            # làm tròn đầu vào trước (đúng số ghi ra CSV), rồi mới tính, để bản JS đọc CSV tính ra cùng kết quả
            g = {k: round(abs(v) if k == "Chi_phi_lai_vay" else v, 4) for k, v in g.items()}
            ta = g["Tong_TS"]
            x = dict(X1=(g["TS_ngan_han"] - g["No_ngan_han"]) / ta, X2=g["LN_chua_PP"] / ta,
                     X3=(g["LNTT"] + g["Chi_phi_lai_vay"]) / ta, X4=von_hoa / g["Tong_No"], X5=g["Doanh_thu"] / ta)
            z = 1.2 * x["X1"] + 1.4 * x["X2"] + 3.3 * x["X3"] + 0.6 * x["X4"] + x["X5"]
            rfin = R_MIN if z >= Z_SAFE else R_MAX if z <= Z_DISTRESS else R_MAX - (R_MAX - R_MIN) * (z - Z_DISTRESS) / (Z_SAFE - Z_DISTRESS)
            zs.append(dict(Data_Year=t, Forecast_Year=t + 1, Ticker=ma,
                           TS_ngan_han=round(g["TS_ngan_han"], 4), Tong_TS=round(ta, 4), No_ngan_han=round(g["No_ngan_han"], 4),
                           Tong_No=round(g["Tong_No"], 4), LN_chua_PP=round(g["LN_chua_PP"], 4), Doanh_thu=round(g["Doanh_thu"], 4),
                           LNTT=g["LNTT"], Chi_phi_lai_vay=g["Chi_phi_lai_vay"],
                           Gia_dong_cua=px["close"], KL_cp=int(kl), Beta=round(b, 4), Rf=rf, MRP=mrp,
                           Ngay_quyet_dinh=D, Ngay_gia=px["date"], Ky_BCTC=ky, Nam_ESG=nam_esg))
            da_xong = ket_thuc is not None and ket_thuc <= max(r["date"] for r in CHI_SO["VNINDEX"])
            cuoi = gia_truoc(DL[ma]["gia"], ket_thuc) if da_xong else None
            rr.append(dict(Data_Year=t, Forecast_Year=t + 1, Ticker=ma, Gia_adj_dau=px["adClose"],
                           Gia_adj_cuoi=cuoi["adClose"] if da_xong else "", Ngay_dau=px["date"],
                           Ngay_cuoi=cuoi["date"] if da_xong else ""))
            kt.append(dict(Data_Year=t, Ticker=ma, **{k: round(v, 8) for k, v in x.items()}, Z_Score=round(z, 8),
                           R_fin_base=round(rfin, 8), Ri_CAPM=round(rf + round(b, 4) * mrp, 8)))
            # ESG năm nam_esg (ghi một lần cho mỗi năm ESG)
            for r in (esg_t.get(ma, []) if not hien_tai else []):
                ct = r["Chi_tieu"]
                if ct not in ESG_LOAI or ct == "E_02":
                    continue
                ok = r["Kiem_tra"] == "OK" and r["Gia_tri"] not in ("", None)
                esg.append(dict(Year=nam_esg, Ticker=ma, Code=ct, Value=r["Gia_tri"] if ok else "",
                                Status=r["Kiem_tra"], Document=TEN_TAI_LIEU.get(r["Tai_lieu"], r["Tai_lieu"]),
                                Page=r["Trang"], Quote=r["Trich_dan"], Method=r["Cach_tinh"]))
                if ct == "E_01":
                    e2 = float(r["Gia_tri"]) / g["Doanh_thu"] if ok and g["Doanh_thu"] else None
                    esg.append(dict(Year=nam_esg, Ticker=ma, Code="E_02", Value="" if e2 is None else round(e2, 6),
                                    Status="OK" if e2 is not None else "KHONG_THAY", Document="", Page="", Quote="",
                                    Method=f"E_01 / doanh thu thuần {ky} (tỷ đồng)"))
    # ESG tổng do Python tính (backtest.diem_esg) cho từng kỳ, trên đúng nhóm mã có tài chính và báo cáo ESG
    for t in NAM:
        nam_esg = KY_HIEN_TAI.get(t, {}).get("nam_esg", t)
        raw = esg_nam(nam_esg)
        dong_t = [r for r in zs if r["Data_Year"] == t and r["Ticker"] in raw]
        # E_02 = E_01 / doanh thu của đúng kỳ đã ghi vào GOC_ESG (năm dữ liệu nam_esg), kể cả kỳ hiện tại
        doanh_thu = {r["Ticker"]: r["Doanh_thu"] for r in zs if r["Data_Year"] == nam_esg}
        diem = diem_esg({r["Ticker"]: dict(raw[r["Ticker"]]) for r in dong_t},
                        {r["Ticker"]: doanh_thu.get(r["Ticker"]) for r in dong_t})
        for k in kt:
            if k["Data_Year"] == t:
                k["ESG_Total"] = round(diem[k["Ticker"]], 8) if k["Ticker"] in diem else ""
    ghi("GOC_ZSCORE.csv", zs, list(zs[0]))
    ghi("GOC_RREAL.csv", rr, list(rr[0]))
    ghi("kiem_tra.csv", kt, list(kt[0]))
    ghi("GOC_ESG.csv", esg, list(esg[0]))

    # giá tháng và tuần: 31 mã + VNINDEX, lấy từ file 55 mã đã có trong repo, ghi đè data/market_prices_*.csv
    # (9 mã cũ trùng khớp tuyệt đối với file cũ; chỉ thêm cột).
    cot = ["date", *TANG1, "VNINDEX"]
    for tan in ("monthly", "weekly"):
        src = REPO / f"scripts/du_lieu_tai_chinh/ket_qua/market_prices_{tan}.csv"
        rows = list(csv.DictReader(open(src, encoding="utf-8-sig")))
        with open(REPO / f"data/market_prices_{tan}.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cot); w.writeheader(); w.writerows({k: r[k] for k in cot} for r in rows)
        print(f"✓ data/market_prices_{tan}.csv: {len(rows)} dòng, {len(TANG1)} mã + VNINDEX")
    (OUT / "README.md").write_text(__doc__.replace("Chạy: python", "Sinh bởi: scripts/du_lieu_31_ma/xuat_du_lieu_web.py —"), encoding="utf-8")


if __name__ == "__main__":
    main()
