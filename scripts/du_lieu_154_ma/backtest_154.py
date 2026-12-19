#!/usr/bin/env python3
"""Backtest ngoài mẫu (walk-forward γ, δ) trên 154 mã — cùng mô hình, cùng lịch với scripts/du_lieu_31_ma.

Quy tắc TẠM (nhóm chưa chốt):
  - ESG: phân vị trong cùng nhóm ngành, trọng số chung 0,40E / 0,35S / 0,25G cho mọi ngành.
  - Altman Z″ (1995) cho ngành ICB không sản xuất (bất động sản, điện, nước, dầu khí, vận tải, bán lẻ, công nghệ…);
    Z gốc cho sản xuất. Rf, MRP giữ như cũ. Chưa có ngưỡng tối thiểu số chỉ số ESG.
  - Mỗi mã tối đa 40% (như 31 mã). Chạy 2 phương án: không giới hạn ngành, và mỗi nhóm ngành tối đa 30%.
Ghi kết quả vào scripts/du_lieu_154_ma/ket_qua/.
Chạy: python backtest_154.py
"""
from __future__ import annotations

import csv
import itertools
import sys
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "du_lieu_31_ma"))
sys.path.insert(0, str(HERE))
import backtest as bt  # noqa: E402
from xuat_du_lieu_154 import NHOM_FNB, nap_ma_moi  # noqa: E402

OUT = HERE / "ket_qua"
LUOI = [round(0.1 * i, 1) for i in range(11)]
NAM = [2022, 2023, 2024, 2025, 2026]
TRAN_NGANH = 0.30
Z2_SAFE, Z2_DISTRESS = 2.6, 1.1
# Ngành ICB không sản xuất → dùng Z″. Nhóm "Xây dựng & Vật liệu" (ICB gộp nhà thầu và sản xuất vật liệu) giữ Z gốc.
ICB_KHONG_SX = {"Dịch vụ Đầu tư Bất Động Sản", "Điện lực", "Ga, nước & dịch vụ công cộng gia dụng",
                "Dụng cụ, dịch vụ & Phân phối Dầu", "Sản xuất dầu khí", "Khai thác mỏ", "Giao thông công nghiệp",
                "Bán lẻ", "Phần mềm & Dịch vụ máy tính", "Viễn thông cố định", "Du lịch & Giải trí",
                "Dụng cụ & dịch vụ y tế"}

ds_moi, _ = nap_ma_moi()
NHOM = {ma: NHOM_FNB for ma in bt.TANG1} | {r["Ticker"]: r["Nhom"] for r in ds_moi}
ICB = {r["Ticker"]: r["Nganh_ICB"] for r in ds_moi}  # 31 mã F&B: sản xuất thực phẩm → Z gốc
bt.TANG1 = list(bt.TANG1) + [r["Ticker"] for r in ds_moi]  # mot_ky duyệt danh sách này
_diem_esg_goc = bt.diem_esg


def diem_esg_theo_nganh(gia_tri, doanh_thu):
    kq = {}
    for n in set(NHOM[m] for m in gia_tri):
        nh = [m for m in gia_tri if NHOM[m] == n]
        kq.update(_diem_esg_goc({m: gia_tri[m] for m in nh}, {m: doanh_thu.get(m) for m in nh}))
    return kq


bt.diem_esg = diem_esg_theo_nganh


def toi_uu(mu, S, lam, ma, tran_nganh):
    n = len(mu)
    cons = [{"type": "eq", "fun": lambda w: w.sum() - 1, "jac": lambda w: np.ones(n)}]
    if tran_nganh:
        for g in set(NHOM[m] for m in ma):
            mask = np.array([NHOM[m] == g for m in ma], dtype=float)
            if mask.sum() * bt.W_MAX > tran_nganh:
                cons.append({"type": "ineq", "fun": lambda w, k=mask: tran_nganh - k @ w, "jac": lambda w, k=mask: -k})
    res = minimize(lambda w: -(w @ mu - 0.5 * lam * w @ S @ w), np.full(n, 1 / n), jac=lambda w: -(mu - lam * S @ w),
                   method="SLSQP", bounds=[(0, bt.W_MAX)] * n, constraints=cons, options={"ftol": 1e-12, "maxiter": 2000})
    if not res.success:
        raise RuntimeError(res.message)
    w = np.clip(res.x, 0, None)
    return w / w.sum()


def danh_gia(c, g, d, tran):
    w = toi_uu(c["mu"] + g * c["e"] - d * c["r"], c["S"], c["lam"], c["ma"], tran)
    v = c["duong"] @ w
    return dict(w=w, ky=float(w @ c["thuc"]) - bt.PHI_GIAO_DICH, thang=v[1:] / v[:-1] - 1, rf_thang=c["rf"] / 12)


def sharpe(ds):
    x = np.concatenate([k["thang"] - k["rf_thang"] for k in ds])
    return float(x.mean() / x.std(ddof=1) * np.sqrt(12)) if len(x) > 2 and x.std() > 0 else -9


def chay(ctx, tran, nhan):
    kq = {(n, g, d): danh_gia(ctx[n], g, d, tran) for n in NAM for g, d in itertools.product(LUOI, LUOI)}
    kq.update({(n, 0.3, 0.25): danh_gia(ctx[n], 0.3, 0.25, tran) for n in NAM})
    dong = []
    print(f"\n=== {nhan} ===")
    for n in NAM[1:]:
        hoc = [m for m in NAM if ctx[m]["ket_thuc"] <= ctx[n]["D"]]
        g, d = max(itertools.product(LUOI, LUOI), key=lambda p: (sharpe([kq[(m, *p)] for m in hoc]), -p[0] - p[1]))
        c = ctx[n]
        v0 = bt.gia_truoc(bt.CHI_SO["VNINDEX"], c["D"]); v1 = bt.gia_truoc(bt.CHI_SO["VNINDEX"], c["ket_thuc"])
        w = kq[(n, g, d)]["w"]
        top = sorted(zip(c["ma"], w), key=lambda t: -t[1])
        nganh = {}
        for m, x in zip(c["ma"], w):
            nganh[NHOM[m]] = nganh.get(NHOM[m], 0) + x
        dong.append(dict(phuong_an=nhan, nam_mua=n, so_ma=len(c["ma"]), hoc_tu=f"{hoc[0]}–{hoc[-1]}", gamma=g, delta=d,
                         ngoai_mau=kq[(n, g, d)]["ky"], co_dinh_030_025=kq[(n, 0.3, 0.25)]["ky"],
                         khong_esg=kq[(n, 0.0, 0.0)]["ky"], deu_nhau=float(c["thuc"].mean()) - bt.PHI_GIAO_DICH,
                         vnindex=v1["close"] / v0["close"] - 1,
                         danh_muc=", ".join(f"{m} {x:.0%}" for m, x in top if x > 0.01),
                         theo_nganh=", ".join(f"{k} {v:.0%}" for k, v in sorted(nganh.items(), key=lambda t: -t[1]) if v > 0.01)))
        x = dong[-1]
        print(f"{n}: {x['so_ma']} mã | học {x['hoc_tu']} → γ={g}, δ={d} | ngoài mẫu {x['ngoai_mau']:+.1%} | cố định {x['co_dinh_030_025']:+.1%} "
              f"| không ESG {x['khong_esg']:+.1%} | đều {x['deu_nhau']:+.1%} | VNI {x['vnindex']:+.1%}\n      {x['danh_muc']}\n      ngành: {x['theo_nganh']}")
    for key in ("ngoai_mau", "co_dinh_030_025", "khong_esg", "deu_nhau", "vnindex"):
        het = np.prod([1 + x[key] for x in dong]) - 1
        du = np.prod([1 + x[key] for x in dong if x["nam_mua"] <= 2025]) - 1
        print(f"{key:16s} lũy kế 5/2023–4/2026: {du:+.1%} | đến nay: {het:+.1%}")
    for ten, chon in (("ngoai_mau", lambda x: (x["gamma"], x["delta"])), ("co_dinh_030_025", lambda x: (0.3, 0.25)),
                      ("khong_esg", lambda x: (0.0, 0.0))):
        print(f"{ten:16s} Sharpe tháng {sharpe([kq[(x['nam_mua'], *chon(x))] for x in dong]):.2f}")
    do_nhay = [[g] + [round(sharpe([kq[(n, g, d)] for n in NAM]), 2) for d in LUOI] for g in LUOI]
    return dong, do_nhay


def ap_z2(c):
    """Thay Z gốc bằng Altman Z″ (1995, doanh nghiệp không sản xuất) cho mã thuộc ngành ICB không sản xuất:
    Z″ = 6,56·X1 + 3,26·X2 + 6,72·X3 + 1,05·X4, X4 = vốn chủ sở hữu (sổ sách) / tổng nợ;
    an toàn > 2,6; kiệt quệ < 1,1; R_fin nội suy tuyến tính giữa hai ngưỡng như Z gốc."""
    so = 0
    for i, d in enumerate(c["dong"]):
        if ICB.get(d["ma"]) not in ICB_KHONG_SX:
            d["mo_hinh_z"] = "Z"; continue
        g, _ = bt.tai_chinh(d["ma"], c["D"])
        ta, tn = g["Tong_TS"], g["Tong_No"]
        z = (6.56 * (g["TS_ngan_han"] - g["No_ngan_han"]) / ta + 3.26 * g["LN_chua_PP"] / ta
             + 6.72 * (g["LNTT"] + abs(g["Chi_phi_lai_vay"])) / ta + 1.05 * g["Von_chu_so_huu"] / tn)
        r = bt.R_MIN if z >= Z2_SAFE else bt.R_MAX if z <= Z2_DISTRESS else \
            bt.R_MAX - (bt.R_MAX - bt.R_MIN) * (z - Z2_DISTRESS) / (Z2_SAFE - Z2_DISTRESS)
        d.update(z=z, rfin=r, mo_hinh_z="Z″"); c["r"][i] = r; so += 1
    return so


def main():
    OUT.mkdir(exist_ok=True)
    ctx = {n: bt.mot_ky(n, chi_chuan_bi=True) for n in NAM}
    for n in NAM:
        print(f"{n}: Z″ cho {ap_z2(ctx[n])} mã không sản xuất")
    for n in NAM:
        print(f"{n}: {len(ctx[n]['ma'])} mã đủ dữ liệu; cảnh báo {len(ctx[n]['canh_bao'])}")
    tat_ca = []
    for tran, nhan, f in ((None, "không giới hạn ngành", "khong_tran"), (TRAN_NGANH, "mỗi ngành tối đa 30%", "tran_30")):
        dong, do_nhay = chay(ctx, tran, nhan)
        tat_ca += dong
        with open(OUT / f"do_nhay_{f}.csv", "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh); w.writerow(["gamma\\delta"] + LUOI); w.writerows(do_nhay)
    with open(OUT / "ngoai_mau_154.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=list(tat_ca[0])); w.writeheader(); w.writerows(tat_ca)


if __name__ == "__main__":
    main()
