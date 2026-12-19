#!/usr/bin/env python3
"""Xuất dữ liệu 154 mã (31 mã F&B tầng 1 + 123 mã phi tài chính thuộc 10 nhóm ngành), theo NGÀY RA QUYẾT ĐỊNH.

Cùng quy ước và cùng công thức với scripts/du_lieu_31_ma/xuat_du_lieu_web.py:
  Năm dữ liệu t (2021–2025) ↔ ngày quyết định D = 1/5/(t+1); kỳ hiện tại 2026 ↔ D = 27/12/2026 (dự báo 2027).
  - Tài chính: kỳ mới nhất đã khả dụng trước D (BCTC năm kiểm toán; nếu chưa có thì 4 quý gần nhất).
  - Giá đóng cửa, số cổ phiếu, beta tuần 24 tháng: đến phiên cuối trước D.
    Giá 123 mã mới được cắt cùng ngày cuối với 31 mã để kỳ 2026 dùng chung một mốc giá.
  - ESG: báo cáo năm t, chỉ ô máy tự kiểm tra OK (ô khác = thiếu); E_02 = E_01 / doanh thu (tỷ đồng).
  - Rf, MRP: theo năm dữ liệu t.
  - Altman Z: công thức Z gốc (như 31 mã). Z″ cho ngành không sản xuất CHƯA áp dụng (chờ nhóm Tài chính chốt).
  - ESG_Total trong kiem_tra.csv: phân vị TRONG CÙNG NHÓM NGÀNH (cột Nhom_nganh của cong_ty.csv), trọng số
    chung 0,40E / 0,35S / 0,25G. Nhóm F&B vì vậy cho đúng kết quả của bộ 31 mã.
    TRỌNG SỐ E/S/G THEO TỪNG NGÀNH CHƯA CHỐT: hiện dùng tạm bộ trọng số chung cho mọi ngành.
  - Chưa áp dụng giới hạn tỷ trọng theo ngành và ngưỡng tối thiểu số chỉ số ESG (chờ nhóm chốt).
Dữ liệu tài chính là số liệu thô từ BCTC (tỷ đồng) của kỳ đã khả dụng; X1–X5, Z, R_fin, CAPM, ESG_Total trong
kiem_tra.csv là số do code tính từ số liệu thô đó.

Ghi vào <repo>/data/du_lieu_154_ma/ (KHÔNG đụng data/du_lieu_31_ma và data/market_prices_*.csv mà web đang dùng):
  cong_ty.csv, GOC_ZSCORE.csv, GOC_RREAL.csv, GOC_ESG.csv, kiem_tra.csv,
  market_prices_monthly.csv, market_prices_weekly.csv (154 mã + VNINDEX).
Chạy: python xuat_du_lieu_154.py [đường_dẫn_repo]   (cần numpy, scipy; dữ liệu gốc ở $QRT_NGUON)
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "du_lieu_31_ma"))
import backtest as bt  # noqa: E402
from backtest import (CHI_SO, ESG_LOAI, GOC, INDEX, PARAMS, R_MAX, R_MIN, RAW, TANG1, Z_DISTRESS, Z_SAFE,  # noqa: E402
                      beta, diem_esg, doc, esg_nam, gia_truoc, gom, tai_chinh)

REPO = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.home() / "Code/AI-Quantum-Reg-Tech"
OUT = REPO / "data/du_lieu_154_ma"
MO_RONG = GOC / "mo_rong_nganh"
TC2 = MO_RONG / "tai_chinh"
RAW2 = TC2 / "raw"
NAM = range(2021, 2027)
KY_HIEN_TAI = {2026: dict(D="2026-12-27", nam_esg=2025, params=2025)}
TEN_TAI_LIEU = {"BCTN": "Báo cáo thường niên", "BCPTBV": "Báo cáo phát triển bền vững"}
NHOM_FNB = "Thực phẩm & Đồ uống"


def ghi(ten, dong, cot):
    with open(OUT / ten, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cot)
        w.writeheader()
        w.writerows(dong)
    print(f"✓ {ten}: {len(dong)} dòng")


def nap_ma_moi():
    """Nạp 123 mã mới vào backtest.DL / backtest.kha_dung (cùng định dạng dữ liệu VNDirect với 31 mã)."""
    ds = list(csv.DictReader(open(MO_RONG / "ket_qua/danh_sach_154_ma_CHOT_16_12.csv", encoding="utf-8-sig")))
    ngay_cuoi = max(r["date"] for r in CHI_SO["VNINDEX"])  # mốc giá cuối của bộ 31 mã
    for r in csv.DictReader(open(TC2 / "ngay_kha_dung.csv", encoding="utf-8-sig")):
        bt.kha_dung[(r["Ticker"], "Q" if r["Loai"] == "Quý" else "N", r["Ky"])] = r["Ngay_kha_dung"]
    for r in ds:
        ma = r["Ticker"]
        p = sorted((x for x in doc(RAW2 / f"{ma}_prices.json") if x["date"] <= ngay_cuoi), key=lambda x: x["date"])
        bt.DL[ma] = dict(nam=gom(doc(RAW2 / f"{ma}_bctc.json")), quy=gom(doc(RAW2 / f"{ma}_bctc_quy.json")), gia=p,
                         cp=sorted((x["reportDate"], x["value"]) for x in doc(RAW2 / f"{ma}_shares.json") if x.get("value")))
    return ds, ngay_cuoi


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    ds_moi, ngay_cuoi = nap_ma_moi()
    nganh31 = {r["Ticker"]: r for r in csv.DictReader(open(bt.TC / "ket_qua/danh_sach_ma.csv", encoding="utf-8-sig"))}

    cong_ty, nhom = [], {}
    for ma in TANG1:
        s = doc(RAW / f"{ma}_stock.json")[0]
        nhom[ma] = NHOM_FNB
        cong_ty.append(dict(Ticker=ma, Ten=s["companyName"], Ten_ngan=s.get("shortName") or s["companyName"],
                            San=s["floor"], Nhom_nganh=NHOM_FNB, Nganh=nganh31.get(ma, {}).get("Nganh", ""), Bo_du_lieu="31 mã F&B"))
    for r in ds_moi:
        ma = r["Ticker"]
        s = doc(RAW2 / f"{ma}_stock.json")[0]
        nhom[ma] = r["Nhom"]
        cong_ty.append(dict(Ticker=ma, Ten=s["companyName"], Ten_ngan=s.get("shortName") or s["companyName"],
                            San=s["floor"], Nhom_nganh=r["Nhom"], Nganh=r["Nganh_ICB"], Bo_du_lieu="mở rộng 123 mã"))
    ghi("cong_ty.csv", cong_ty, list(cong_ty[0]))
    tat_ca = [c["Ticker"] for c in cong_ty]

    zs, rr, kt, esg = [], [], [], []
    for t in NAM:
        hien_tai = KY_HIEN_TAI.get(t)
        D, ket_thuc = (hien_tai["D"], None) if hien_tai else (f"{t + 1}-05-01", f"{t + 2}-05-01")
        nam_esg = hien_tai["nam_esg"] if hien_tai else t
        rf, mrp = PARAMS[hien_tai["params"] if hien_tai else t]
        esg_t = {}
        for r in csv.DictReader(open(bt.ESG_DIR / f"ESG_{nam_esg}.csv", encoding="utf-8-sig")):
            esg_t.setdefault(r["Ma"], []).append(r)
        for ma in tat_ca:
            g, ky = tai_chinh(ma, D)
            px = gia_truoc(bt.DL[ma]["gia"], D)
            if g is None or px is None or not g["Tong_TS"] or not g["Tong_No"]:
                print(f"  bỏ {t} {ma}: thiếu tài chính hoặc giá"); continue
            idx = {r["date"]: r["close"] for r in CHI_SO[INDEX.get(px.get("floor"), "VNINDEX")]}
            b, _ = beta(bt.DL[ma]["gia"], idx, px["date"])
            if b is None:
                print(f"  bỏ {t} {ma}: không đủ tuần để tính beta"); continue
            cp = [v for dte, v in bt.DL[ma]["cp"] if dte < D]
            kl = cp[-1] if cp else (g.get("Von_gop") or 0) * 1e9 / 10_000
            von_hoa = px["close"] * kl / 1e6
            g = {k: round(abs(v) if k == "Chi_phi_lai_vay" else v, 4) for k, v in g.items()}
            ta = g["Tong_TS"]
            x = dict(X1=(g["TS_ngan_han"] - g["No_ngan_han"]) / ta, X2=g["LN_chua_PP"] / ta,
                     X3=(g["LNTT"] + g["Chi_phi_lai_vay"]) / ta, X4=von_hoa / g["Tong_No"], X5=g["Doanh_thu"] / ta)
            z = 1.2 * x["X1"] + 1.4 * x["X2"] + 3.3 * x["X3"] + 0.6 * x["X4"] + x["X5"]
            rfin = R_MIN if z >= Z_SAFE else R_MAX if z <= Z_DISTRESS else R_MAX - (R_MAX - R_MIN) * (z - Z_DISTRESS) / (Z_SAFE - Z_DISTRESS)
            zs.append(dict(Data_Year=t, Forecast_Year=t + 1, Ticker=ma, Nhom_nganh=nhom[ma],
                           TS_ngan_han=round(g["TS_ngan_han"], 4), Tong_TS=round(ta, 4), No_ngan_han=round(g["No_ngan_han"], 4),
                           Tong_No=round(g["Tong_No"], 4), LN_chua_PP=round(g["LN_chua_PP"], 4), Doanh_thu=round(g["Doanh_thu"], 4),
                           LNTT=g["LNTT"], Chi_phi_lai_vay=g["Chi_phi_lai_vay"],
                           Gia_dong_cua=px["close"], KL_cp=int(kl), Beta=round(b, 4), Rf=rf, MRP=mrp,
                           Ngay_quyet_dinh=D, Ngay_gia=px["date"], Ky_BCTC=ky, Nam_ESG=nam_esg))
            da_xong = ket_thuc is not None and ket_thuc <= ngay_cuoi
            cuoi = gia_truoc(bt.DL[ma]["gia"], ket_thuc) if da_xong else None
            rr.append(dict(Data_Year=t, Forecast_Year=t + 1, Ticker=ma, Gia_adj_dau=px["adClose"],
                           Gia_adj_cuoi=cuoi["adClose"] if da_xong else "", Ngay_dau=px["date"],
                           Ngay_cuoi=cuoi["date"] if da_xong else ""))
            kt.append(dict(Data_Year=t, Ticker=ma, Nhom_nganh=nhom[ma], **{k: round(v, 8) for k, v in x.items()},
                           Z_Score=round(z, 8), R_fin_base=round(rfin, 8), Ri_CAPM=round(rf + round(b, 4) * mrp, 8)))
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
    # ESG tổng: phân vị trong cùng nhóm ngành, trên đúng các mã có tài chính và báo cáo ESG của kỳ
    for t in NAM:
        nam_esg = KY_HIEN_TAI.get(t, {}).get("nam_esg", t)
        raw = esg_nam(nam_esg)
        doanh_thu = {r["Ticker"]: r["Doanh_thu"] for r in zs if r["Data_Year"] == nam_esg}
        diem = {}
        for n in set(nhom.values()):
            dong = [r for r in zs if r["Data_Year"] == t and r["Ticker"] in raw and nhom[r["Ticker"]] == n]
            diem.update(diem_esg({r["Ticker"]: dict(raw[r["Ticker"]]) for r in dong},
                                 {r["Ticker"]: doanh_thu.get(r["Ticker"]) for r in dong}))
        for k in kt:
            if k["Data_Year"] == t:
                k["ESG_Total"] = round(diem[k["Ticker"]], 8) if k["Ticker"] in diem else ""
    ghi("GOC_ZSCORE.csv", zs, list(zs[0]))
    ghi("GOC_RREAL.csv", rr, list(rr[0]))
    ghi("kiem_tra.csv", kt, list(kt[0]))
    ghi("GOC_ESG.csv", esg, list(esg[0]))

    # giá tháng và tuần: 31 mã (file trong repo) + 123 mã mới, cắt cùng ngày cuối
    for tan in ("monthly", "weekly"):
        a = {r["date"]: r for r in csv.DictReader(open(REPO / f"scripts/du_lieu_tai_chinh/ket_qua/market_prices_{tan}.csv", encoding="utf-8-sig"))}
        b = {r["date"]: r for r in csv.DictReader(open(TC2 / f"market_prices_{tan}.csv", encoding="utf-8-sig"))}
        cot = ["date", *tat_ca, "VNINDEX"]
        dong = []
        for d in sorted(x for x in a if x <= ngay_cuoi):
            r = {**b.get(d, {}), **a[d]}
            dong.append({k: r.get(k, "") for k in cot})
        ghi(f"market_prices_{tan}.csv", dong, cot)
    (OUT / "README.md").write_text(__doc__.replace("Chạy: python", "Sinh bởi: scripts/du_lieu_154_ma/xuat_du_lieu_154.py —"), encoding="utf-8")


if __name__ == "__main__":
    main()
