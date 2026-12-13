#!/usr/bin/env python3
"""Kiểm định ngoài mẫu (walk-forward) cho tham số gamma (ESG) và delta (rủi ro tài chính).

Với mỗi kỳ mua năm T, chỉ dùng các kỳ đã KẾT THÚC trước ngày mua (1/5/T) để chọn (gamma, delta):
lấy cặp có Sharpe theo tháng cao nhất trên các kỳ đó, rồi áp cho kỳ T. Kỳ 2022 không có dữ liệu trước nên
không đánh giá ngoài mẫu (chỉ dùng làm dữ liệu chọn tham số cho 2023).
"""
import csv
import itertools

import numpy as np

from backtest import OUT, PHI_GIAO_DICH, CHI_SO, gia_truoc, mot_ky, toi_uu

LUOI = [round(0.1 * i, 1) for i in range(11)]  # 0,0 … 1,0
NAM = [2022, 2023, 2024, 2025, 2026]


def danh_gia(c, g, d):
    w = toi_uu(c["mu"] + g * c["e"] - d * c["r"], c["S"], c["lam"])
    v = c["duong"] @ w
    thang = v[1:] / v[:-1] - 1
    return dict(w=w, ky=float(w @ c["thuc"]) - PHI_GIAO_DICH, thang=thang, rf_thang=c["rf"] / 12)


def sharpe(ds):
    x = np.concatenate([k["thang"] - k["rf_thang"] for k in ds])
    return float(x.mean() / x.std(ddof=1) * np.sqrt(12)) if len(x) > 2 and x.std() > 0 else -9


def main():
    ctx = {n: mot_ky(n, chi_chuan_bi=True) for n in NAM}
    kq = {(n, g, d): danh_gia(ctx[n], g, d) for n in NAM for g, d in itertools.product(LUOI, LUOI)}
    kq.update({(n, 0.3, 0.25): danh_gia(ctx[n], 0.3, 0.25) for n in NAM})
    dong = []
    for n in NAM[1:]:
        hoc = [m for m in NAM if ctx[m]["ket_thuc"] <= ctx[n]["D"]]
        g, d = max(itertools.product(LUOI, LUOI), key=lambda p: (sharpe([kq[(m, *p)] for m in hoc]), -p[0] - p[1]))
        v0 = gia_truoc(CHI_SO["VNINDEX"], ctx[n]["D"]); v1 = gia_truoc(CHI_SO["VNINDEX"], ctx[n]["ket_thuc"])
        top = sorted(zip(ctx[n]["ma"], kq[(n, g, d)]["w"]), key=lambda t: -t[1])
        dong.append(dict(nam_mua=n, hoc_tu=f"{hoc[0]}–{hoc[-1]}", gamma=g, delta=d,
                         ngoai_mau=kq[(n, g, d)]["ky"], co_dinh_030_025=kq[(n, 0.3, 0.25)]["ky"],
                         khong_esg=kq[(n, 0.0, 0.0)]["ky"], deu_nhau=float(ctx[n]["thuc"].mean()) - PHI_GIAO_DICH,
                         vnindex=v1["close"] / v0["close"] - 1,
                         danh_muc=", ".join(f"{m} {w:.0%}" for m, w in top if w > 0.01)))
        print(f"{n}: học {hoc} → γ={g}, δ={d} | ngoài mẫu {dong[-1]['ngoai_mau']:+.1%} | cố định {dong[-1]['co_dinh_030_025']:+.1%} "
              f"| không ESG {dong[-1]['khong_esg']:+.1%} | đều {dong[-1]['deu_nhau']:+.1%} | VNI {dong[-1]['vnindex']:+.1%} | {dong[-1]['danh_muc']}")
    for key in ("ngoai_mau", "co_dinh_030_025", "khong_esg", "deu_nhau", "vnindex"):
        du = np.prod([1 + x[key] for x in dong if x["nam_mua"] <= 2025]) - 1
        het = np.prod([1 + x[key] for x in dong]) - 1
        print(f"{key:16s} lũy kế 5/2023–4/2026: {du:+.1%} | đến nay: {het:+.1%}")
    # Sharpe theo tháng 2023→nay cho từng cách (cùng thước đo)
    oos = {}
    for x in dong:
        n = x["nam_mua"]
        oos.setdefault("ngoai_mau", []).append(kq[(n, x["gamma"], x["delta"])])
        oos.setdefault("co_dinh_030_025", []).append(kq[(n, 0.3, 0.25)])
        oos.setdefault("khong_esg", []).append(kq[(n, 0.0, 0.0)])
    for k, v in oos.items():
        tl = np.concatenate([a["thang"] for a in v])
        print(f"{k:16s} Sharpe tháng {sharpe(v):.2f} | tháng tệ nhất {tl.min():+.1%} | độ lệch năm hoá {tl.std(ddof=1)*np.sqrt(12):.1%}")
    with open(OUT / "ngoai_mau.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(dong[0])); w.writeheader(); w.writerows(dong)
    # độ nhạy: Sharpe toàn kỳ 2022→nay của từng cặp (chỉ để tham khảo, là trong mẫu)
    with open(OUT / "do_nhay_gamma_delta.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f); w.writerow(["gamma\\delta"] + LUOI)
        for g in LUOI:
            w.writerow([g] + [round(sharpe([kq[(n, g, d)] for n in NAM]), 2) for d in LUOI])


if __name__ == "__main__":
    main()
