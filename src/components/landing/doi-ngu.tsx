"use client";

import Image from "next/image";
import { motion, useReducedMotion } from "framer-motion";
import { Tide, wave } from "./motion";

/* Theo phiếu đăng ký dự thi AQ2026-205: chỉ dùng họ tên, ngành học, trường, vai trò. */
const THANH_VIEN = [
  { anh: "/landing/doi/tam.jpg", ten: "Trịnh Minh Tâm", vai_tro: "Trưởng nhóm", nganh: "Tài chính doanh nghiệp", truong: "Học viện Tài chính" },
  { anh: "/landing/doi/uyen.jpg", ten: "Nguyễn Thu Uyên", vai_tro: "Thành viên", nganh: "Tài chính công", truong: "Học viện Tài chính" },
  { anh: "/landing/doi/khang.jpg", ten: "Đặng Đình Khang", vai_tro: "Thành viên", nganh: "Công nghệ thông tin", truong: "Trường ĐH Công nghệ, ĐHQGHN" },
  { anh: "/landing/doi/hoang.jpg", ten: "Trần Hữu Huy Hoàng", vai_tro: "Thành viên", nganh: "Công nghệ thông tin", truong: "Trường ĐH Công nghệ, ĐHQGHN" },
  { anh: "/landing/doi/van.jpg", ten: "Nguyễn Đình Văn", vai_tro: "Thành viên", nganh: "Công nghệ thông tin", truong: "Trường ĐH Công nghệ, ĐHQGHN" },
];

export function DoiNgu() {
  const reduce = useReducedMotion();
  return (
    <section id="doi-ngu" className="border-t border-line py-24 md:py-32">
      <div className="mx-auto max-w-7xl px-5 md:px-8">
        <Tide className="grid grid-cols-1 items-end gap-6 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <motion.p variants={wave} className="text-sm font-semibold uppercase tracking-[0.14em] text-navy">
              Đội ngũ
            </motion.p>
            <motion.h2
              variants={wave}
              className="mt-4 text-4xl leading-[1.08] font-bold tracking-tight text-balance md:text-5xl"
            >
              Đội QuantumRegTech <span className="text-subtle">AQ2026-205</span>
            </motion.h2>
          </div>
          <motion.p variants={wave} className="text-[17px] leading-relaxed text-muted lg:col-span-5">
            Năm sinh viên tài chính và công nghệ thông tin từ Học viện Tài chính và Trường Đại học Công nghệ, ĐHQGHN.
          </motion.p>
        </Tide>

        <motion.div
          initial={reduce ? false : { opacity: 0, clipPath: "inset(6% 6% 6% 6% round 24px)" }}
          whileInView={{ opacity: 1, clipPath: "inset(0% 0% 0% 0% round 24px)" }}
          viewport={{ once: true, amount: 0.3 }}
          transition={{ type: "spring", stiffness: 60, damping: 20 }}
          className="relative mt-12 aspect-[3/2] overflow-hidden rounded-3xl border border-line bg-[#f6f2f4] shadow-card md:aspect-[2/1]"
        >
          <Image
            src="/landing/doi/ca-doi.jpg"
            alt="Đội QuantumRegTech"
            fill
            sizes="(min-width: 1280px) 1216px, 100vw"
            className="object-cover object-[50%_35%]"
          />
        </motion.div>

        <Tide className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
          {THANH_VIEN.map((t) => (
            <motion.figure key={t.ten} variants={wave} className="card overflow-hidden">
              <div className="relative aspect-square">
                <Image src={t.anh} alt={t.ten} fill sizes="(min-width: 1024px) 240px, 50vw" className="object-cover" />
              </div>
              <figcaption className="p-4">
                <span
                  className={`inline-block rounded-full px-2.5 py-0.5 text-[12px] font-semibold ${
                    t.vai_tro === "Trưởng nhóm" ? "bg-accent text-white" : "bg-navy/10 text-navy"
                  }`}
                >
                  {t.vai_tro}
                </span>
                <p className="mt-2 text-[17px] font-bold tracking-tight">{t.ten}</p>
                <p className="mt-0.5 text-[14px] font-medium text-fg/80">{t.nganh}</p>
                <p className="mt-0.5 text-[13px] text-subtle">{t.truong}</p>
              </figcaption>
            </motion.figure>
          ))}
        </Tide>
      </div>
    </section>
  );
}
