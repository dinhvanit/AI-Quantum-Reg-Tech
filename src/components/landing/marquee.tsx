"use client";

import { useRef } from "react";
import { motion, useReducedMotion, useScroll, useSpring, useTransform } from "framer-motion";

/* Một số doanh nghiệp trong phạm vi phân tích (154 mã, 11 nhóm ngành) — không phải đối tác. */
const COMPANIES = [
  ["VNM", "Vinamilk"],
  ["MSN", "Masan Group"],
  ["SAB", "Sabeco"],
  ["VHM", "Vinhomes"],
  ["HPG", "Hòa Phát"],
  ["GAS", "PV Gas"],
  ["FPT", "FPT"],
  ["MWG", "Thế Giới Di Động"],
  ["ACV", "Cảng Hàng không VN"],
  ["DGC", "Hóa chất Đức Giang"],
  ["DHG", "Dược Hậu Giang"],
  ["VJC", "Vietjet Air"],
];

const METHODS = [
  "Altman Z · Z″",
  "CAPM",
  "Markowitz + ESG",
  "Hiệp phương sai giá tuần",
  "GRI 302-1 Năng lượng",
  "GRI 303-5 Nước",
  "GRI 305 Phát thải",
  "GRI 405 Đa dạng",
  "OCR trên trình duyệt",
  "QUBO",
  "QAOA mô phỏng",
];

function Row({
  children,
  from,
  to,
  progress,
}: {
  children: React.ReactNode;
  from: string;
  to: string;
  progress: ReturnType<typeof useSpring>;
}) {
  const x = useTransform(progress, [0, 1], [from, to]);
  return (
    <motion.div style={{ x }} className="flex w-max gap-3 will-change-transform">
      {children}
    </motion.div>
  );
}

export function LogoCloud() {
  const ref = useRef<HTMLElement>(null);
  const reduce = useReducedMotion();
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start end", "end start"] });
  const p = useSpring(scrollYProgress, { stiffness: 80, damping: 25 });

  const companies = [...COMPANIES, ...COMPANIES];
  const methods = [...METHODS, ...METHODS];

  return (
    <section ref={ref} id="du-lieu" className="border-y border-line py-16 md:py-20">
      <p className="mx-auto mb-10 max-w-7xl px-5 text-center font-mono text-[13px] font-medium uppercase tracking-[0.18em] text-subtle md:px-8">
        Một số doanh nghiệp trong phạm vi phân tích · 154 mã, 11 nhóm ngành · dữ liệu công bố công khai
      </p>
      <div className="relative space-y-3 overflow-hidden [mask-image:linear-gradient(90deg,transparent,black_12%,black_88%,transparent)]">
        <Row from={reduce ? "0%" : "0%"} to={reduce ? "0%" : "-30%"} progress={p}>
          {companies.map(([t, n], i) => (
            <div
              key={i}
              className="group flex items-center gap-3 rounded-xl border border-line px-5 py-3 bg-surface/60 opacity-85 transition-[opacity,border-color] duration-300 hover:border-accent hover:opacity-100"
            >
              <span className="font-mono text-sm font-semibold tracking-tight text-accent">{t}</span>
              <span className="text-sm text-muted">{n}</span>
            </div>
          ))}
        </Row>
        <Row from={reduce ? "-30%" : "-30%"} to={reduce ? "-30%" : "0%"} progress={p}>
          {methods.map((m, i) => (
            <span
              key={i}
              className="rounded-full border border-line bg-surface-2/60 px-4 py-2 font-mono text-xs text-muted"
            >
              {m}
            </span>
          ))}
        </Row>
      </div>
    </section>
  );
}
