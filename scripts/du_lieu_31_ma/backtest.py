#!/usr/bin/env python3
"""Backtest point-in-time mô hình QuantumRegTech (CAPM + ESG + R_fin, tối ưu Markowitz) trên 31 mã tầng 1.

Lịch: mua ngày 1/5 các năm 2022–2026, giữ 12 tháng (kỳ 2026 chưa đủ năm: tính đến phiên giá mới nhất).
Tại mỗi ngày mua D chỉ dùng dữ liệu đã công bố trước D:
  - Tài chính: kỳ báo cáo có ngày khả dụng <= D và kỳ kết thúc mới nhất; nếu BCTC năm đã kiểm toán và 4 quý
    gần nhất cùng kết thúc một ngày thì ưu tiên bản năm (kiểm toán), nếu năm chưa có thì dùng 4 quý (TTM).
  - ESG: báo cáo năm Y = năm D − 1 (BCTN hạn 110 ngày ≈ 20/4). Ô CAN_XEM/KHONG_THAY coi là thiếu.
  - Giá, số cổ phiếu, beta (tuần, 24 tháng), hiệp phương sai (tháng, 36 tháng): đến phiên cuối trước D.
  - Rf, MRP: theo năm dữ liệu Y trong sheet Params (Rf tại 31/12/Y; MRP Damodaran bản tháng 1/Y+1) — đều có trước D.
Công thức giống backend/app/services/portfolio_optimizer.py và scripts/build-financial-engine-data.mjs:
  max w·(mu + gamma·ESG − delta·R_fin) − ½·lambda·wᵀΣw,  lambda = MRP / phương sai năm hoá VN-Index.
"""
from __future__ import annotations

import csv
import json
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

# Thư mục dữ liệu gốc (phản hồi API, kết quả trích ESG) – không nằm trong repo.
GOC = Path(os.environ.get("QRT_NGUON", Path.home() / "Downloads/QuantumRegTech_Bao_cao_Vong2"))
TC = GOC / "du_lieu_tai_chinh_54_ma"
sys.path.insert(0, str(TC))
from lay_du_lieu_tai_chinh import ITEMS, beta  # noqa: E402
from lay_so_lieu_quy import TANG1  # noqa: E402

RAW = TC / "ket_qua/raw"
ESG_DIR = GOC / "trich_esg/ket_qua"
OUT = Path(__file__).resolve().parent / "ket_qua"

# Params của workbook QuantumRegTech_Input_Data_2025_Z.xlsx (năm dữ liệu -> Rf, MRP)
PARAMS = {2021: (0.0205, 0.078), 2022: (0.04987, 0.1113), 2023: (0.02318, 0.09),
          2024: (0.03068, 0.0835), 2025: (0.04, 0.0813)}
Z_DISTRESS, Z_SAFE, R_MIN, R_MAX = 1.81, 2.99, 0.10, 0.70
GAMMA, DELTA = 0.30, 0.25
W_MAX = 0.40
PHI_GIAO_DICH = 0.003  # 0,15% mỗi chiều × mua + bán, trừ vào lợi suất mỗi kỳ
INDEX = {"HOSE": "VNINDEX", "HNX": "HNX", "UPCOM": "UPCOM"}
ESG_LOAI = {'E_01': ('Num', '-'), 'E_02': ('Num', '-'), 'E_03': ('Bool', '+'), 'E_04': ('Bool', '+'), 'E_05': ('Bool', '+'),
            'E_06': ('Num', '-'), 'E_07': ('Num', '+'), 'E_08': ('Num', '-'), 'E_09': ('Num', '+'), 'E_10': ('Bool', '+'),
            'E_11': ('Bool', '+'), 'E_12': ('Bool', '+'), 'S_01': ('Num', '+'), 'S_02': ('Num', '+'), 'S_03': ('Num', '+'),
            'S_04': ('Bool', '+'), 'S_05': ('Bool', '+'), 'S_06': ('Bool', '+'), 'S_07': ('Bool', '+'), 'S_08': ('Bool', '+'),
            'S_09': ('Num', '+'), 'S_10': ('Bool', '+'), 'S_11': ('Bool', '+'), 'S_12': ('Bool', '+'), 'S_13': ('Bool', '+'),
            'G_01': ('Num', '+'), 'G_02': ('Num', '+'), 'G_03': ('Bool', '+'), 'G_04': ('Num', '+'), 'G_05': ('Bool', '+'),
            'G_06': ('Bool', '+'), 'G_07': ('Bool', '+')}


def doc(p):
    d = json.loads(Path(p).read_text(encoding="utf-8"))
    return d["data"] if isinstance(d, dict) else d


def gom(rows):
    ky = {}
    for r in rows:
        ky.setdefault(r["fiscalDate"], {})[int(r["itemCode"])] = r["numericValue"]
    return ky


# ---------------- nạp dữ liệu ----------------
kha_dung = {}
for r in csv.DictReader(open(TC / "ket_qua/ngay_kha_dung.csv", encoding="utf-8-sig")):
    kha_dung[(r["Ticker"], "Q" if r["Loai"] == "Quý" else "N", r["Ky"])] = r["Ngay_kha_dung"]

DL = {}
for ma in TANG1:
    p = sorted(doc(RAW / f"{ma}_prices.json"), key=lambda r: r["date"])
    DL[ma] = dict(nam=gom(doc(RAW / f"{ma}_bctc.json")), quy=gom(doc(RAW / f"{ma}_bctc_quy.json")), gia=p,
                  cp=sorted((r["reportDate"], r["value"]) for r in doc(RAW / f"{ma}_shares.json") if r.get("value")))
CHI_SO = {}
for code in INDEX.values():
    rows = sorted(doc(RAW / f"{code}_prices.json"), key=lambda r: r["date"])
    CHI_SO[code] = rows
VNI = {r["date"]: r["close"] for r in CHI_SO["VNINDEX"]}


def esg_nam(y):
    """Giá trị ESG năm y: {ma: {chi_tieu: so}}; chỉ lấy ô OK (CAN_XEM, KHONG_THAY = thiếu)."""
    f = ESG_DIR / f"ESG_{y}.csv"
    kq = {}
    for r in csv.DictReader(open(f, encoding="utf-8-sig")):
        kq.setdefault(r["Ma"], {})
        if r["Kiem_tra"] == "OK" and r["Gia_tri"] not in ("", None):
            try:
                kq[r["Ma"]][r["Chi_tieu"]] = float(r["Gia_tri"])
            except ValueError:
                pass
    return kq


def diem_esg(gia_tri: dict, doanh_thu: dict) -> dict:
    """Phân vị từng chỉ tiêu trong nhóm (như build-financial-engine-data.mjs), trụ cột = trung bình, 40/35/25."""
    for ma, v in gia_tri.items():  # E_02 = E_01 / doanh thu thuần (tỷ đồng)
        if "E_01" in v and doanh_thu.get(ma):
            v["E_02"] = v["E_01"] / doanh_thu[ma]
    ds = list(gia_tri)
    tru = {ma: {"E": [], "S": [], "G": []} for ma in ds}
    for ct, (loai, cuc) in ESG_LOAI.items():
        if loai == "Bool":
            peer = {ma: gia_tri[ma].get(ct, 0) for ma in ds}
        else:
            peer = {ma: gia_tri[ma][ct] for ma in ds if ct in gia_tri[ma]}
        vals = list(peer.values())
        for ma, x in peer.items():
            worse = sum(1 for p in vals if (p > x if cuc == "-" else p < x))
            tie = sum(1 for p in vals if p == x)
            tru[ma][ct[0]].append((worse + 0.5 * tie) / len(vals))
    tb = lambda a: sum(a) / len(a) if a else 0.0
    return {ma: 0.4 * tb(t["E"]) + 0.35 * tb(t["S"]) + 0.25 * tb(t["G"]) for ma, t in tru.items()}


def gia_truoc(rows, d):
    best = None
    for r in rows:
        if r["date"] < d:
            best = r
        else:
            break
    return best


def tai_chinh(ma, d):
    """Kỳ mới nhất đã khả dụng trước ngày d. Trả về (giá trị tỷ đồng, mô tả kỳ)."""
    x = DL[ma]
    nam = [p for p in x["nam"] if kha_dung.get((ma, "N", p), "9999") < d]
    quy = sorted(p for p in x["quy"] if kha_dung.get((ma, "Q", p), "9999") < d)
    pn = max(nam) if nam else None
    pq = quy[-1] if len(quy) >= 4 else None
    if pn and (not pq or pn >= pq):
        v = x["nam"][pn]
        g = {k: (v.get(c) or 0) / 1e9 for k, c in ITEMS.items()}
        return g, f"năm {pn}"
    if not pq:
        return None, "thiếu"
    bon = quy[-4:]
    g = {k: (x["quy"][bon[-1]].get(c) or 0) / 1e9 for k, c in ITEMS.items()}
    for k in ("Doanh_thu", "LNTT", "Chi_phi_lai_vay"):
        g[k] = sum((x["quy"][p].get(ITEMS[k]) or 0) for p in bon) / 1e9
    return g, f"4 quý đến {pq}"


def thang_cuoi(rows, truoc, so_thang, key):
    """Giá phiên cuối mỗi tháng, so_thang+1 tháng gần nhất kết thúc trước ngày `truoc`."""
    m = {}
    for r in rows:
        if r["date"] < truoc:
            m[r["date"][:7]] = r
    ks = sorted(m)[-(so_thang + 1):]
    return {k: m[k][key] for k in ks}


def toi_uu(mu, sigma, lam, wmin=0.0):
    n = len(mu)
    res = minimize(lambda w: -(w @ mu - 0.5 * lam * w @ sigma @ w), np.full(n, 1 / n),
                   jac=lambda w: -(mu - lam * sigma @ w), method="SLSQP", bounds=[(wmin, W_MAX)] * n,
                   constraints=[{"type": "eq", "fun": lambda w: w.sum() - 1, "jac": lambda w: np.ones(n)}],
                   options={"ftol": 1e-12, "maxiter": 1000})
    if not res.success:
        raise RuntimeError(res.message)
    w = np.clip(res.x, 0, None)
    return w / w.sum()


def mot_ky(nam_mua: int, chi_chuan_bi: bool = False):
    D = f"{nam_mua}-05-01"
    Y = nam_mua - 1
    rf, mrp = PARAMS[Y]
    ket_thuc = f"{nam_mua + 1}-05-01"
    esg_raw = esg_nam(Y)
    dong, canh_bao = [], []
    for ma in TANG1:
        g, ky = tai_chinh(ma, D)
        px = gia_truoc(DL[ma]["gia"], D)
        if g is None or px is None or not g["Tong_TS"] or not g["Tong_No"]:
            canh_bao.append(f"{ma}: thiếu tài chính hoặc giá"); continue
        cp = [v for dte, v in DL[ma]["cp"] if dte < D]
        kl = cp[-1] if cp else (g.get("Von_gop") or 0) * 1e9 / 10_000
        von_hoa = px["close"] * kl / 1e6
        ta = g["Tong_TS"]
        z = (1.2 * (g["TS_ngan_han"] - g["No_ngan_han"]) / ta + 1.4 * g["LN_chua_PP"] / ta
             + 3.3 * (g["LNTT"] + abs(g["Chi_phi_lai_vay"])) / ta + 0.6 * von_hoa / g["Tong_No"] + g["Doanh_thu"] / ta)
        rfin = R_MIN if z >= Z_SAFE else R_MAX if z <= Z_DISTRESS else R_MAX - (R_MAX - R_MIN) * (z - Z_DISTRESS) / (Z_SAFE - Z_DISTRESS)
        idx = {r["date"]: r["close"] for r in CHI_SO[INDEX.get(px.get("floor"), "VNINDEX")]}
        b, _ = beta(DL[ma]["gia"], idx, px["date"])
        if b is None:
            canh_bao.append(f"{ma}: không đủ tuần để tính beta"); continue
        if ma not in esg_raw:
            canh_bao.append(f"{ma}: không có báo cáo ESG năm {Y} → loại"); continue
        cuoi = gia_truoc(DL[ma]["gia"], ket_thuc)
        dong.append(dict(ma=ma, ky=ky, z=z, rfin=rfin, beta=b, mu=rf + b * mrp, dt=g["Doanh_thu"],
                         p0=px["adClose"], p1=cuoi["adClose"], ngay1=cuoi["date"]))
    esg = diem_esg({d["ma"]: dict(esg_raw[d["ma"]]) for d in dong}, {d["ma"]: d["dt"] for d in dong})
    for d in dong:
        d["esg"] = esg[d["ma"]]

    # hiệp phương sai tháng, 36 tháng, cặp đôi + sửa PSD (giống portfolio_optimizer.py)
    ma_ds = [d["ma"] for d in dong]
    gia_t = {ma: thang_cuoi(DL[ma]["gia"], D, 36, "adClose") for ma in ma_ds}
    thang = sorted(set().union(*[set(v) for v in gia_t.values()]))
    ln = {ma: {b: gia_t[ma][b] / gia_t[ma][a] - 1 for a, b in zip(thang, thang[1:]) if a in gia_t[ma] and b in gia_t[ma]} for ma in ma_ds}
    giu = [i for i, ma in enumerate(ma_ds) if len(ln[ma]) >= 11]
    dong = [dong[i] for i in giu]; ma_ds = [d["ma"] for d in dong]
    n = len(ma_ds)
    S = np.zeros((n, n))
    for i in range(n):
        for j in range(i, n):
            ks = sorted(set(ln[ma_ds[i]]) & set(ln[ma_ds[j]]))
            S[i, j] = S[j, i] = np.cov([ln[ma_ds[i]][k] for k in ks], [ln[ma_ds[j]][k] for k in ks], ddof=1)[0, 1] * 12
    ev, evec = np.linalg.eigh((S + S.T) / 2)
    S = evec @ np.diag(np.clip(ev, 1e-8, None)) @ evec.T
    vt = thang_cuoi(CHI_SO["VNINDEX"], D, 36, "close")
    vk = sorted(vt)
    var_m = np.var([vt[b] / vt[a] - 1 for a, b in zip(vk, vk[1:])], ddof=1) * 12
    lam = mrp / var_m

    mu = np.array([d["mu"] for d in dong]); e = np.array([d["esg"] for d in dong]); r = np.array([d["rfin"] for d in dong])
    thuc = np.array([d["p1"] / d["p0"] - 1 for d in dong])
    # đường giá trị theo tháng trong kỳ nắm giữ (mua-và-giữ), để tính rủi ro theo tháng
    moc = sorted({r_["date"][:7] for r_ in CHI_SO["VNINDEX"] if D <= r_["date"] < ket_thuc})
    duong = np.ones((len(moc) + 1, n))
    for j, d in enumerate(dong):
        gia = {}
        for r_ in DL[d["ma"]]["gia"]:
            if D <= r_["date"] < ket_thuc:
                gia[r_["date"][:7]] = r_["adClose"]
        last = d["p0"]
        for i, m in enumerate(moc, 1):
            last = gia.get(m, last); duong[i, j] = last / d["p0"]
    ctx = dict(D=D, ket_thuc=ket_thuc, rf=rf, mrp=mrp, lam=lam, S=S, mu=mu, e=e, r=r, thuc=thuc, duong=duong,
               ma=ma_ds, dong=dong, canh_bao=canh_bao)
    if chi_chuan_bi:
        return ctx
    w_mh = toi_uu(mu + GAMMA * e - DELTA * r, S, lam)
    w_goc = toi_uu(mu, S, lam)
    w_san = toi_uu(mu + GAMMA * e - DELTA * r, S, lam, wmin=0.02) if n * 0.02 <= 1 else None
    v0 = gia_truoc(CHI_SO["VNINDEX"], D); v1 = gia_truoc(CHI_SO["VNINDEX"], ket_thuc)
    kq = dict(nam_mua=nam_mua, ngay_mua=gia_truoc(DL[ma_ds[0]]["gia"], D)["date"], ngay_ban=max(d["ngay1"] for d in dong),
              so_ma=n, lam=lam, rf=rf, mrp=mrp,
              mo_hinh=float(w_mh @ thuc) - PHI_GIAO_DICH, chi_markowitz=float(w_goc @ thuc) - PHI_GIAO_DICH,
              san_2pt=None if w_san is None else float(w_san @ thuc) - PHI_GIAO_DICH,
              deu_nhau=float(thuc.mean()) - PHI_GIAO_DICH, vnindex=v1["close"] / v0["close"] - 1,
              esg_mh=float(w_mh @ e), esg_deu=float(e.mean()), rfin_mh=float(w_mh @ r), rfin_deu=float(r.mean()))
    danh_muc = [dict(nam_mua=nam_mua, ma=d["ma"], ty_trong=round(float(w), 4), ty_trong_chi_markowitz=round(float(wg), 4),
                     loi_suat_ky=round(float(t), 4), mu_capm=round(d["mu"], 4), beta=round(d["beta"], 2), esg=round(d["esg"], 3),
                     z=round(d["z"], 2), r_fin=round(d["rfin"], 3), ky_tai_chinh=d["ky"])
                for d, w, wg, t in zip(dong, w_mh, w_goc, thuc)]
    return kq, danh_muc, canh_bao


def main():
    OUT.mkdir(exist_ok=True)
    tong, dm, cb = [], [], []
    for nam in (2022, 2023, 2024, 2025, 2026):
        k, d, c = mot_ky(nam)
        tong.append(k); dm += d; cb += [dict(nam_mua=nam, canh_bao=x) for x in c]
        print(f"{nam}: {k['ngay_mua']}→{k['ngay_ban']} | {k['so_ma']} mã | mô hình {k['mo_hinh']:+.1%} | "
              f"chỉ Markowitz {k['chi_markowitz']:+.1%} | đều nhau {k['deu_nhau']:+.1%} | VN-Index {k['vnindex']:+.1%}")
    for ten, rows in (("tong_hop.csv", tong), ("danh_muc.csv", dm), ("canh_bao.csv", cb)):
        with open(OUT / ten, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    du = [k for k in tong if k["nam_mua"] <= 2025]
    for key in ("mo_hinh", "chi_markowitz", "san_2pt", "deu_nhau", "vnindex"):
        g = np.prod([1 + k[key] for k in du]) - 1
        print(f"Lũy kế 4 kỳ đủ năm (5/2022–4/2026) {key}: {g:+.1%}")


if __name__ == "__main__":
    main()
