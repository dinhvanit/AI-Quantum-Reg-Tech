"use client";

import Image from "next/image";
import { useState } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { ArrowUpRight } from "lucide-react";
import { Tide, wave } from "./motion";
import { DEMO_URL } from "./links";

/* Ảnh chụp màn hình web demo thật (ai-quantum-reg-tech.vercel.app), ngày 11/12/2026. */
const MAN_HINH = [
  {
    anh: "/demo/tra-cuu.jpg",
    tab: "Tra cứu doanh nghiệp",
    duong_dan: "/company/VNM",
    mo_ta: "Altman Z với 5 tỷ số thành phần, lợi suất kỳ vọng CAPM và điểm ESG theo 32 chỉ tiêu.",
  },
  {
    anh: "/demo/danh-sach-ma.jpg",
    tab: "Danh sách mã",
    duong_dan: "/stocks",
    mo_ta: "So sánh lợi suất kỳ vọng, điểm ESG, vùng rủi ro và sự kiện công khai của các mã, chọn mã để dựng danh mục.",
  },
  {
    anh: "/demo/danh-muc.jpg",
    tab: "Tạo danh mục",
    duong_dan: "/portfolio",
    mo_ta: "Phân bổ đề xuất Markowitz + ESG, có trần tỷ trọng mỗi mã và quy đổi ra số tiền theo tổng vốn.",
  },
  {
    anh: "/demo/bao-cao.jpg",
    tab: "Báo cáo thẩm định",
    duong_dan: "/report/VNM",
    mo_ta: "Báo cáo từng doanh nghiệp: kết luận, sức khoẻ tài chính, ESG và tín hiệu OSINT, in hoặc lưu PDF.",
  },
];

export function GiaoDien() {
  const [i, setI] = useState(0);
  const m = MAN_HINH[i];
  return (
    <section id="giao-dien" className="border-t border-line bg-surface-2/50 py-24 md:py-32">
      <div className="mx-auto max-w-7xl px-5 md:px-8">
        <Tide className="max-w-2xl">
          <motion.p variants={wave} className="text-sm font-semibold uppercase tracking-[0.14em] text-navy">
            Giao diện
          </motion.p>
          <motion.h2
            variants={wave}
            className="mt-4 text-4xl leading-[1.08] font-bold tracking-tight text-balance md:text-5xl"
          >
            Ảnh chụp từ bản demo đang chạy
          </motion.h2>
        </Tide>

        <div className="mt-10 flex flex-wrap gap-2" role="tablist">
          {MAN_HINH.map((x, k) => (
            <button
              key={x.tab}
              role="tab"
              aria-selected={k === i}
              onClick={() => setI(k)}
              className={`rounded-full border px-4 py-2 text-[15px] font-semibold transition-colors ${
                k === i
                  ? "border-navy bg-navy text-white"
                  : "border-line bg-surface text-muted hover:border-navy hover:text-navy"
              }`}
            >
              {x.tab}
            </button>
          ))}
        </div>

        <div className="mt-6 grid grid-cols-1 gap-8 lg:grid-cols-12 lg:items-center">
          <div className="lg:col-span-8">
            <div className="card overflow-hidden">
              <div className="flex items-center gap-3 border-b border-line bg-surface-2 px-4 py-2.5">
                <div className="flex gap-1.5">
                  <span className="size-2.5 rounded-full bg-fg/15" />
                  <span className="size-2.5 rounded-full bg-fg/15" />
                  <span className="size-2.5 rounded-full bg-fg/15" />
                </div>
                <span className="mx-auto truncate rounded-md bg-surface px-3 py-1 text-[13px] text-subtle">
                  ai-quantum-reg-tech.vercel.app{m.duong_dan}
                </span>
              </div>
              <div className="relative aspect-[8/5] bg-surface">
                <AnimatePresence mode="wait">
                  <motion.div
                    key={m.anh}
                    initial={{ opacity: 0, scale: 1.01 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.3 }}
                    className="absolute inset-0"
                  >
                    <Image src={m.anh} alt={`Màn hình ${m.tab}`} fill sizes="(min-width: 1024px) 66vw, 100vw" className="object-cover object-top" />
                  </motion.div>
                </AnimatePresence>
              </div>
            </div>
          </div>
          <div className="lg:col-span-4">
            <p className="text-[13px] font-semibold uppercase tracking-[0.12em] text-accent">
              {String(i + 1).padStart(2, "0")} / {String(MAN_HINH.length).padStart(2, "0")}
            </p>
            <h3 className="mt-2 text-3xl font-bold tracking-tight">{m.tab}</h3>
            <p className="mt-3 text-[17px] leading-relaxed text-muted">{m.mo_ta}</p>
            <a
              href={DEMO_URL + m.duong_dan}
              target="_blank"
              rel="noreferrer"
              className="mt-6 inline-flex items-center gap-1.5 text-[15px] font-semibold text-navy hover:underline"
            >
              Mở trang này trên bản demo <ArrowUpRight className="size-4" />
            </a>
          </div>
        </div>
      </div>
    </section>
  );
}
