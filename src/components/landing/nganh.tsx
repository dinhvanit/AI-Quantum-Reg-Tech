"use client";

import Image from "next/image";
import { useRef } from "react";
import { motion, useReducedMotion, useScroll, useTransform } from "framer-motion";
import { Tide, wave } from "./motion";

/* 154 mã thuộc 11 nhóm ngành (data/du_lieu_154_ma/cong_ty.csv). Mã ví dụ: vốn hoá lớn nhất trong nhóm.
   Ảnh miễn phí bản quyền từ Unsplash (giấy phép Unsplash), lưu tại public/landing/anh. */
const NGANH = [
  {
    anh: "/landing/anh/bo-sua.jpg",
    ten: "Thực phẩm & Đồ uống · 31 mã (trọng tâm)",
    ma: "VNM · MSN · MCH · SAB",
    esg: "Nước, năng lượng chế biến, bao bì, an toàn thực phẩm",
    o: "lg:col-span-2 lg:row-span-2",
  },
  {
    anh: "/landing/anh/nha-may-mat-troi.jpg",
    ten: "Điện, nước & Dầu khí · 18 mã",
    ma: "GAS · BSR · POW · PLX",
    esg: "Phát thải khí nhà kính, chuyển đổi năng lượng",
    o: "lg:row-span-2",
  },
  { anh: "/landing/anh/sieu-thi.jpg", ten: "Bán lẻ & Tiêu dùng · 10 mã", ma: "MWG · FRT · DGW", esg: "Chuỗi cung ứng, bao bì, người lao động", o: "" },
  { anh: "/landing/anh/ruong-bac-thang.jpg", ten: "Hóa chất & Nhựa · 12 mã", ma: "GVR · DCM · DGC · DPM", esg: "Chất thải, nước thải, an toàn hoá chất", o: "" },
];

/* Các nhóm còn lại (chưa có ảnh minh hoạ riêng). */
const NHOM_KHAC = [
  { ten: "Bất động sản", so: 25, ma: "VIC · VHM · VRE · BCM" },
  { ten: "Xây dựng & Vật liệu", so: 20, ma: "HPG · MSR · NTP · BMP" },
  { ten: "Vận tải & Logistics", so: 12, ma: "ACV · GMD · PHP · PVT" },
  { ten: "Dược phẩm & Y tế", so: 8, ma: "DHG · IMP · DBD · DCL" },
  { ten: "Dệt may & Hàng cá nhân", so: 8, ma: "VGT · MSH · TNG · TCM" },
  { ten: "Công nghệ & Viễn thông", so: 6, ma: "FPT · VGI · FOX · CMG" },
  { ten: "Thiết bị điện, Cơ khí & Dịch vụ", so: 4, ma: "VJC · HVN · GEE · GEX" },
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
            154 doanh nghiệp thuộc 11 nhóm ngành
          </motion.h2>
          <motion.p variants={wave} className="mt-4 text-[17px] leading-relaxed text-muted">
            Trọng tâm là 31 mã F&B; 123 mã phi tài chính ở 10 nhóm ngành khác mở rộng phạm vi so sánh. Điểm ESG được xếp hạng trong cùng nhóm ngành, nên mỗi doanh nghiệp chỉ so với doanh nghiệp cùng ngành.
          </motion.p>
        </Tide>

        <Tide className="mt-12 grid auto-rows-[260px] grid-cols-1 gap-4 md:grid-cols-2 lg:grid-flow-dense lg:grid-cols-4">
          {NGANH.map((n, i) => (
            <The key={n.anh} n={n} uu_tien={i < 2} />
          ))}
        </Tide>
        <Tide className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {NHOM_KHAC.map((n) => (
            <motion.div key={n.ten} variants={wave} className="card p-5">
              <p className="font-mono text-3xl font-semibold tracking-tight text-accent">{n.so}</p>
              <h3 className="mt-2 text-base font-bold tracking-tight">{n.ten}</h3>
              <p className="mt-1 font-mono text-[13px] font-medium text-subtle">{n.ma}</p>
            </motion.div>
          ))}
        </Tide>
        <p className="mt-4 text-[13px] text-subtle">Ảnh minh hoạ: Unsplash ({TAC_GIA}).</p>
      </div>
    </section>
  );
}
