import { describe, expect, it } from "vitest";
import { getEsgIndicators } from "@/lib/api";
import { peerAverage, pillarDisclosure, rankInPeers } from "@/lib/esg";

// Chỉ tiêu ESG năm 2025 do AI trích từ BCTN/BCPTBV (data/du_lieu_154_ma/GOC_ESG.csv); chỉ ô qua kiểm tra tự động có giá trị.
// ESG được xếp hạng TRONG nhóm ngành: các phép so sánh dưới đây dùng nhóm Thực phẩm & Đồ uống (31 mã F&B).
describe("chỉ tiêu ESG công bố (GOC_ESG.csv, năm 2025)", async () => {
  const set = await getEsgIndicators();
  const all = Object.keys(set.values);
  const peers = all.filter((t) => set.groups?.[t] === "Thực phẩm & Đồ uống");

  it("đủ 32 chỉ tiêu, 3 trụ cột, 30 DN có báo cáo", () => {
    expect(set.year).toBe(2025);
    expect(set.status).toBe("provisional");
    expect(set.indicators).toHaveLength(32);
    expect(set.indicators.map((i) => i.code)).toContain("G_07");
    expect(new Set(set.indicators.map((i) => i.pillar))).toEqual(new Set(["E", "S", "G"]));
    expect(all).toHaveLength(153); // 154 mã, SBT chưa có báo cáo 2025
    expect(new Set(Object.values(set.groups ?? {})).size).toBe(11);
    expect(peers).toHaveLength(30);
    expect(peers).not.toContain("SBT"); // chưa có báo cáo 2025
  });

  it("đếm thực hành / số liệu định lượng", () => {
    expect(pillarDisclosure(set, "VNM", "E")).toEqual({ pillar: "E", practicesYes: 5, practicesTotal: 6, quantDisclosed: 5, quantTotal: 6 });
    expect(pillarDisclosure(set, "HNM", "E")).toEqual({ pillar: "E", practicesYes: 1, practicesTotal: 6, quantDisclosed: 0, quantTotal: 6 });
  });

  it("trung bình nhóm", () => {
    expect(peerAverage(set, peers, "G").practicesYes).toBeGreaterThanOrEqual(1);
  });

  it("xếp hạng theo chiều tốt của chỉ tiêu", () => {
    const e09 = set.indicators.find((i) => i.code === "E_09")!; // tỷ lệ năng lượng tái tạo, (+)
    expect(rankInPeers(set, e09, "MCH", peers)).toEqual({ rank: 1, of: 8 }); // 48,9%
    expect(rankInPeers(set, e09, "NAF", peers)).toEqual({ rank: 8, of: 8 });
    const e02 = set.indicators.find((i) => i.code === "E_02")!; // cường độ phát thải, (−)
    expect(rankInPeers(set, e02, "SAB", peers)).toEqual({ rank: 1, of: 7 }); // thấp nhất (3,06 tấn CO2e/tỷ đồng)
    expect(rankInPeers(set, e02, "VNM", peers)).toEqual({ rank: 3, of: 7 });
    expect(rankInPeers(set, e02, "BAF", peers)).toEqual({ rank: 7, of: 7 });
    expect(rankInPeers(set, e02, "KDC", peers)).toBeNull(); // chưa có số qua kiểm tra
  });

  it("UI không xếp hạng số tuyệt đối phụ thuộc quy mô", () => {
    for (const code of ["E_01", "E_06", "E_08", "S_01", "S_09"]) {
      const ind = set.indicators.find((i) => i.code === code)!;
      expect(ind.sizeDependent, code).toBe(true);
      expect(rankInPeers(set, ind, "VNM", peers), code).toBeNull();
    }
  });
});
