#!/usr/bin/env python3
"""Thử nghiệm QUBO: chọn K mã (tỷ trọng đều) từ N mã ứng viên, giải bằng 3 cách và so sánh.

Bài toán (x_i = 1 nếu chọn mã i, tỷ trọng mỗi mã được chọn = 1/K):
    E(x) = − (1/K)·Σ a_i x_i  +  (λ/2)(1/K²)·xᵀΣx  +  A·(Σ x_i − K)²
    a_i  = μ_i (CAPM) + γ·ESG_i − δ·R_fin,i         (giống mô hình Markowitz–ESG của đội)
    A    = hệ số phạt để buộc chọn đúng K mã
Dữ liệu point-in-time lấy từ backtest.mot_ky (mua ngày 1/5). γ, δ lấy từ kiểm định ngoài mẫu (ngoai_mau.csv).

Ba cách giải:
  1. Vét cạn (đáp án đúng, làm chuẩn so sánh).
  2. Simulated annealing (thuật toán cổ điển cho QUBO).
  3. QAOA mô phỏng trên máy tính thường: tự viết bằng numpy (vector trạng thái 2^N), p lớp, tối ưu tham số bằng COBYLA.
     Đây là MÔ PHỎNG thuật toán lượng tử, không chạy trên máy tính lượng tử thật.

N bị giới hạn (mặc định 12 mã ứng viên = 4.096 trạng thái) vì mô phỏng lượng tử tăng gấp đôi bộ nhớ mỗi qubit.
Bước lọc 31 → N mã dùng điểm a_i (cổ điển), cần nói rõ khi trình bày.
"""
from __future__ import annotations

import csv
import itertools
import time

import numpy as np
from scipy.optimize import minimize

from backtest import CHI_SO, OUT, PHI_GIAO_DICH, gia_truoc, mot_ky, toi_uu

N_UNG_VIEN, K, P_LOP, SO_MAU, SEED = 12, 5, 3, 2000, 2026


def ma_tran_qubo(a, S, lam, A):
    """Trả về Q (đối xứng) và hằng số c sao cho E(x) = xᵀQx + c với x nhị phân."""
    n = len(a)
    Q = (lam / 2) / K**2 * S.copy()
    Q[np.diag_indices(n)] += -a / K + A * (1 - 2 * K)
    Q += A * (np.ones((n, n)) - np.eye(n))  # A·(Σx)² phần chéo ngoài
    return Q, A * K**2


def nang_luong_tat_ca(Q, c, n):
    """Năng lượng của toàn bộ 2^n chuỗi bit (dùng cho vét cạn và QAOA)."""
    bits = ((np.arange(2**n)[:, None] >> np.arange(n)) & 1).astype(float)
    return np.einsum("bi,ij,bj->b", bits, Q, bits) + c, bits


def simulated_annealing(Q, c, n, rng, buoc=20000):
    x = np.zeros(n); x[rng.choice(n, K, replace=False)] = 1
    e = x @ Q @ x + c; best, eb = x.copy(), e
    for t in range(buoc):
        T = 0.05 * (1 - t / buoc) + 1e-6
        y = x.copy()
        i, j = rng.choice(np.flatnonzero(x)), rng.choice(np.flatnonzero(1 - x))
        y[i], y[j] = 0, 1  # đổi một mã trong danh mục lấy một mã ngoài (giữ đúng K)
        ey = y @ Q @ y + c
        if ey < e or rng.random() < np.exp((e - ey) / T):
            x, e = y, ey
            if e < eb: best, eb = x.copy(), e
    return best, eb


def qaoa(E, n, p, rng):
    """QAOA chuẩn (mixer X) mô phỏng bằng vector trạng thái."""
    En = (E - E.mean()) / E.std()  # chuẩn hoá để tham số γ có thang hợp lý

    def trang_thai(th):
        psi = np.full(2**n, 2 ** (-n / 2), dtype=complex)
        for l in range(p):
            psi = psi * np.exp(-1j * th[l] * En)
            cb, sb = np.cos(th[p + l]), -1j * np.sin(th[p + l])
            t = psi.reshape([2] * n)
            for q in range(n):
                t = cb * t + sb * np.flip(t, axis=n - 1 - q)
            psi = t.reshape(-1)
        return psi

    def ky_vong(th):
        return float(np.abs(trang_thai(th)) ** 2 @ En)

    tot = None
    for _ in range(8):  # nhiều điểm khởi đầu
        th0 = np.concatenate([rng.uniform(0, 1.0, p), rng.uniform(0, np.pi / 2, p)])
        r = minimize(ky_vong, th0, method="COBYLA", options={"maxiter": 400})
        if tot is None or r.fun < tot.fun:
            tot = r
    return np.abs(trang_thai(tot.x)) ** 2, tot


def qaoa_xy(E, n, p, rng, hop_le):
    """QAOA giữ ràng buộc: trạng thái đầu là chồng chập đều mọi cách chọn đúng K mã (trạng thái Dicke),
    mixer XY trên vòng (i, i+1) chỉ hoán đổi 01 <-> 10 nên luôn giữ đúng K mã. Không cần hệ số phạt A."""
    Eh = E.copy(); Eh[~hop_le] = 0
    m, s = E[hop_le].mean(), E[hop_le].std()
    En = np.where(hop_le, (Eh - m) / s, 0.0)
    psi0 = np.where(hop_le, 1.0, 0.0).astype(complex); psi0 /= np.linalg.norm(psi0)
    idx = np.arange(2**n)
    cap = []
    for q in range(n):
        r = (q + 1) % n
        bq, br = (idx >> q) & 1, (idx >> r) & 1
        a = idx[(bq == 0) & (br == 1)]  # |..q=0..r=1..>
        cap.append((a, a ^ (1 << q) ^ (1 << r)))

    def trang_thai(th):
        psi = psi0.copy()
        for l in range(p):
            psi = psi * np.exp(-1j * th[l] * En)
            cb, sb = np.cos(th[p + l]), -1j * np.sin(th[p + l])
            for chan in (cap[0::2], cap[1::2]):  # hai lớp cặp xen kẽ
                for a, b in chan:
                    pa, pb = psi[a].copy(), psi[b].copy()
                    psi[a], psi[b] = cb * pa + sb * pb, sb * pa + cb * pb
        return psi

    def ky_vong(th):
        return float(np.abs(trang_thai(th)) ** 2 @ En)

    tot = None
    for _ in range(8):
        th0 = np.concatenate([rng.uniform(0, 1.0, p), rng.uniform(0, np.pi / 2, p)])
        r = minimize(ky_vong, th0, method="COBYLA", options={"maxiter": 400})
        if tot is None or r.fun < tot.fun:
            tot = r
    return np.abs(trang_thai(tot.x)) ** 2, tot


def main():
    rng = np.random.default_rng(SEED)
    tham_so = {int(r["nam_mua"]): (float(r["gamma"]), float(r["delta"]))
               for r in csv.DictReader(open(OUT / "ngoai_mau.csv", encoding="utf-8-sig"))}
    dong = []
    for nam, (g, d) in sorted(tham_so.items()):
        c = mot_ky(nam, chi_chuan_bi=True)
        a_all = c["mu"] + g * c["e"] - d * c["r"]
        idx = np.argsort(-a_all)[:N_UNG_VIEN]
        a, S = a_all[idx], c["S"][np.ix_(idx, idx)]
        ma = [c["ma"][i] for i in idx]
        A = 2 * (np.abs(a).max() / K + c["lam"] / 2 / K**2 * np.abs(S).sum())
        Q, cst = ma_tran_qubo(a, S, c["lam"], A)

        t0 = time.time(); E, bits = nang_luong_tat_ca(Q, cst, N_UNG_VIEN)
        hop_le = bits.sum(1) == K
        i_opt = np.flatnonzero(hop_le)[np.argmin(E[hop_le])]; t_vc = time.time() - t0
        t0 = time.time(); x_sa, e_sa = simulated_annealing(Q, cst, N_UNG_VIEN, rng); t_sa = time.time() - t0
        t0 = time.time(); prob, r = qaoa(E, N_UNG_VIEN, P_LOP, rng); t_q = time.time() - t0
        t0 = time.time(); prob_xy, _ = qaoa_xy(E, N_UNG_VIEN, P_LOP, rng, hop_le); t_xy = time.time() - t0
        mau_xy = rng.choice(2**N_UNG_VIEN, 50, p=prob_xy / prob_xy.sum())
        i_xy = min(mau_xy, key=lambda m: E[m])
        hang = int((E[hop_le] < E[i_xy] - 1e-12).sum()) + 1
        mau = rng.choice(2**N_UNG_VIEN, SO_MAU, p=prob / prob.sum())
        mau_hl = [m for m in mau if hop_le[m]]
        i_q = min(mau_hl, key=lambda m: E[m]) if mau_hl else None
        # tỷ lệ xấp xỉ: vị trí năng lượng trung bình của QAOA giữa xấu nhất và tốt nhất trong tập hợp lệ
        Ehl = E[hop_le]
        e_tb = float(prob @ E)
        thuc = c["thuc"][idx]

        def loi_suat(x):
            return float(thuc[np.asarray(x, bool)].mean()) - PHI_GIAO_DICH

        w_mk = toi_uu(a_all, c["S"], c["lam"])
        v0 = gia_truoc(CHI_SO["VNINDEX"], c["D"]); v1 = gia_truoc(CHI_SO["VNINDEX"], c["ket_thuc"])
        chon = lambda x: ", ".join(m for m, b in zip(ma, x) if b)
        dong.append(dict(
            nam_mua=nam, gamma=g, delta=d, ung_vien=", ".join(ma),
            vet_can=chon(bits[i_opt]), sa=chon(x_sa), qaoa=chon(bits[i_q]) if i_q is not None else "",
            sa_dung=bool(np.isclose(e_sa, E[i_opt])), qaoa_dung=bool(i_q == i_opt),
            p_qaoa_toi_uu=round(float(prob[i_opt]), 4), p_ngau_nhien=round(1 / hop_le.sum(), 4),
            p_xy_toi_uu=round(float(prob_xy[i_opt]), 4), xy_50_mau_dung=bool(i_xy == i_opt), xy_hang_tot_nhat_50_mau=hang,
            xy_ty_le_xap_xi=round(float((E[hop_le].max() - prob_xy @ np.where(hop_le, E, 0)) / (E[hop_le].max() - E[hop_le].min())), 3),
            giay_qaoa_xy=round(t_xy, 1),
            p_qaoa_hop_le=round(float(prob[hop_le].sum()), 3), p_ngau_nhien_hop_le=round(float(hop_le.mean()), 3),
            ty_le_xap_xi=round(float((Ehl.max() - min(e_tb, Ehl.max())) / (Ehl.max() - Ehl.min())), 3),
            loi_suat_qubo=round(loi_suat(bits[i_opt]), 4), loi_suat_markowitz=round(float(w_mk @ c["thuc"]) - PHI_GIAO_DICH, 4),
            loi_suat_vnindex=round(v1["close"] / v0["close"] - 1, 4),
            giay_vet_can=round(t_vc, 2), giay_sa=round(t_sa, 2), giay_qaoa=round(t_q, 1)))
        x = dong[-1]
        print(f"{nam}: tối ưu={x['vet_can']} | SA {'đúng' if x['sa_dung'] else 'SAI'} | QAOA {'đúng' if x['qaoa_dung'] else 'sai: ' + x['qaoa']} "
              f"| P(tối ưu) QAOA {x['p_qaoa_toi_uu']:.3f} vs ngẫu nhiên {x['p_ngau_nhien']:.4f} | P(đủ {K} mã) {x['p_qaoa_hop_le']} vs {x['p_ngau_nhien_hop_le']} "
              f"| XY: P(tối ưu) {x['p_xy_toi_uu']:.3f}, xấp xỉ {x['xy_ty_le_xap_xi']}, 50 mẫu {'ra tối ưu' if x['xy_50_mau_dung'] else 'hạng ' + str(x['xy_hang_tot_nhat_50_mau'])} | QAOA-X xấp xỉ {x['ty_le_xap_xi']} "
              f"| lãi QUBO {x['loi_suat_qubo']:+.1%}, Markowitz {x['loi_suat_markowitz']:+.1%}, VNI {x['loi_suat_vnindex']:+.1%} | {x['giay_qaoa']}s")
    with open(OUT / "qubo.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(dong[0])); w.writeheader(); w.writerows(dong)
    for k in ("loi_suat_qubo", "loi_suat_markowitz", "loi_suat_vnindex"):
        print(k, "lũy kế 5/2023→nay:", f"{np.prod([1 + x[k] for x in dong]) - 1:+.1%}")


if __name__ == "__main__":
    main()
