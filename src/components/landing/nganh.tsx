"use client";

import Image from "next/image";
import { useRef } from "react";
import { motion, useReducedMotion, useScroll, useTransform } from "framer-motion";
import { Tide, wave } from "./motion";

/* Ảnh miễn phí bản quyền từ Unsplash (giấy phép Unsplash), lưu tại public/anh. */
const NGANH = [
  {
    anh: "/landing/anh/bo-sua.jpg",
    ten: "Sữa & chăn nuôi bò sữa",
    ma: "VNM · MCM · IDP",
    esg: "Phát thải từ đàn bò, nước và năng lượng chế biến",
    o: "lg:col-span-2 lg:row-span-2",
  },
  {
    anh: "/landing/anh/nha-may-mat-troi.jpg",
    ten: "Chuyển đổi năng lượng",
    ma: "Chỉ tiêu E",
    esg: "Điện mặt trời áp mái, giảm phát thải phạm vi 2",
    o: "lg:row-span-2",
  },
  { anh: "/landing/anh/mia.jpg", ten: "Mía đường", ma: "QNS · SBT", esg: "Vùng nguyên liệu, nước tưới, phụ phẩm", o: "" },
  { anh: "/landing/anh/bia.jpg", ten: "Bia & đồ uống", ma: "SAB", esg: "Nước, năng lượng, bao bì tái chế", o: "" },
  {
    anh: "/landing/anh/ruong-bac-thang.jpg",
    ten: "Nông nghiệp & thực phẩm",
    ma: "PAN",
    esg: "Đất canh tác, sinh kế nông dân, truy xuất nguồn gốc",
    o: "lg:col-span-2",
  },
  {
    anh: "/landing/anh/sieu-thi.jpg",
    ten: "Hàng tiêu dùng nhanh",
    ma: "MCH · KDC",
    esg: "Bao bì nhựa, an toàn thực phẩm",
    o: "lg:col-span-2",
  },
];

const TAC_GIA = "Stijn te Strake, Bernd Dittrich, Ngoc Nguyen Phuong, Zan Lazarevic, Hoach Le Dinh, Rap Dela Rea";

function The({ n, uu_tien }: { n: (typeof NGANH)[number]; uu_tien: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const reduce = useReducedMotion();
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start end", "end start"] });
  const y = useTransform(scrollYProgress, [0, 1], ["-8%", "8%"]);
  return (
    <motion.div variants={wave} className={`min-h-[260px] ${n.o}`}>
      <div ref={ref} className="group relative h-full overflow-hidden rounded-[1.25rem] border border-line shadow-card">
        <motion.div style={reduce ? undefined : { y }} className="absolute -inset-y-[10%] inset-x-0">
          <Image
            src={n.anh}
            alt={n.ten}
            fill
            priority={uu_tien}
            sizes="(min-width: 1024px) 50vw, 100vw"
            className="object-cover transition-transform duration-700 group-hover:scale-[1.04]"
          />
        </motion.div>
        <div className="absolute inset-0 bg-gradient-to-t from-[#0b1a2b]/90 via-[#0b1a2b]/35 to-transparent" />
        <div className="absolute inset-x-0 bottom-0 p-5 text-white md:p-6">
          <span className="inline-block rounded-full bg-white/15 px-2.5 py-1 text-[12px] font-semibold tracking-wide backdrop-blur">
            {n.ma}
          </span>
          <h3 className="mt-3 text-xl font-bold tracking-tight md:text-2xl">{n.ten}</h3>
          <p className="mt-1 text-[15px] text-white/80">{n.esg}</p>
        </div>
      </div>
    </motion.div>
  );
}

export function Nganh() {
  return (
    <section id="nganh" className="py-24 md:py-32">
      <div className="mx-auto max-w-7xl px-5 md:px-8">
        <Tide className="max-w-2xl">
          <motion.p variants={wave} className="text-sm font-semibold uppercase tracking-[0.14em] text-navy">
            Phạm vi
          </motion.p>
          <motion.h2
            variants={wave}
            className="mt-4 text-4xl leading-[1.08] font-bold tracking-tight text-balance md:text-5xl"
          >
            Các phân ngành F&B trong phạm vi phân tích
          </motion.h2>
          <motion.p variants={wave} className="mt-4 text-[17px] leading-relaxed text-muted">
            Mỗi phân ngành có rủi ro môi trường – xã hội riêng, nên bộ chỉ tiêu ESG được đọc theo đặc thù từng nhóm.
          </motion.p>
        </Tide>

        <Tide className="mt-12 grid auto-rows-[260px] grid-cols-1 gap-4 md:grid-cols-2 lg:grid-flow-dense lg:grid-cols-4">
          {NGANH.map((n, i) => (
            <The key={n.anh} n={n} uu_tien={i < 2} />
          ))}
        </Tide>
        <p className="mt-4 text-[13px] text-subtle">Ảnh minh hoạ: Unsplash ({TAC_GIA}).</p>
      </div>
    </section>
  );
}
