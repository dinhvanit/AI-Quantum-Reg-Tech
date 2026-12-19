"use client";

import { useEffect, useRef, useState } from "react";
import { animate, motion, useInView, useReducedMotion } from "framer-motion";
import { Tide, wave } from "./motion";
import { Logo } from "./nav";
import { DEMO_URL, REPO_URL } from "./links";

/* ---------- Số liệu phạm vi ---------- */
const METRICS = [
  { value: 154, suffix: "", label: "Doanh nghiệp niêm yết", note: "31 mã F&B trọng tâm · 123 mã ngành khác" },
  { value: 11, suffix: "", label: "Nhóm ngành", note: "ESG xếp hạng trong cùng nhóm ngành" },
  { value: 5, suffix: " năm", label: "Chuỗi dữ liệu", note: "2021 → 2025 · cập nhật kỳ 12/2026" },
  { value: 32, suffix: "", label: "Chỉ tiêu ESG", note: "12 E · 13 S · 7 G" },
];

function Counter({ to, suffix }: { to: number; suffix: string }) {
  const ref = useRef<HTMLSpanElement>(null);
  const inView = useInView(ref, { once: true, amount: 0.6 });
  const reduce = useReducedMotion();
  const [v, setV] = useState(reduce ? to : 0);
  useEffect(() => {
    if (!inView || reduce) return;
    const c = animate(0, to, { duration: 1.4, ease: [0.22, 1, 0.36, 1], onUpdate: (x) => setV(Math.round(x)) });
    return () => c.stop();
  }, [inView, reduce, to]);
  return (
    <span ref={ref} className="tabular-nums">
      {v}
      {suffix}
    </span>
  );
}

export function Metrics() {
  return (
    <section id="so-lieu" className="border-t border-line py-24 md:py-32">
      <div className="mx-auto max-w-7xl px-5 md:px-8">
        <Tide className="grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-line bg-line lg:grid-cols-4">
          {METRICS.map((m) => (
            <motion.div key={m.label} variants={wave} className="bg-bg p-6 md:p-8">
              <p className="text-brand font-mono text-4xl font-medium tracking-tight md:text-5xl">
                <Counter to={m.value} suffix={m.suffix} />
              </p>
              <p className="mt-4 text-sm font-medium">{m.label}</p>
              <p className="mt-1 font-mono text-[13px] font-medium text-subtle">{m.note}</p>
            </motion.div>
          ))}
        </Tide>

      </div>
    </section>
  );
}

const FOOTER = [
  {
    h: "Sản phẩm",
    l: [
      ["Tính năng", "#tinh-nang"],
      ["Quy trình", "#quy-trinh"],
      ["Vào ứng dụng", DEMO_URL],
    ],
  },
  {
    h: "Dữ liệu",
    l: [
      ["Phạm vi doanh nghiệp", "#du-lieu"],
      ["Số liệu", "#so-lieu"],
      ["Mã nguồn", REPO_URL],
    ],
  },
];

export function Footer() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto grid max-w-7xl grid-cols-2 gap-10 px-5 py-16 md:grid-cols-3 md:px-8">
        <div className="col-span-2 md:col-span-1">
          <Logo />
          <p className="mt-4 max-w-xs text-[15px] leading-relaxed text-muted">
            Nền tảng RegTech ứng dụng AI trong đánh giá tín nhiệm ESG và tối ưu danh mục đầu tư doanh nghiệp niêm yết Việt Nam: 154 mã thuộc 11 nhóm ngành, trọng tâm là 31 mã F&B.
          </p>
        </div>
        {FOOTER.map((c) => (
          <div key={c.h}>
            <p className="font-mono text-[13px] font-medium uppercase tracking-[0.16em] text-subtle">{c.h}</p>
            <ul className="mt-4 space-y-2.5">
              {c.l.map(([t, href]) => (
                <li key={t} className="text-sm">
                  {href ? (
                    <a
                      href={href}
                      {...(href.startsWith("http") ? { target: "_blank", rel: "noreferrer" } : {})}
                      className="text-muted transition-colors hover:text-fg"
                    >
                      {t}
                    </a>
                  ) : (
                    <span className="text-muted">{t}</span>
                  )}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </div>
      <div className="mx-auto flex max-w-7xl flex-col justify-between gap-2 border-t border-line px-5 py-6 font-mono text-[13px] font-medium text-subtle md:flex-row md:px-8">
        <span>© 2026 QuantumRegTech</span>
        <span>Thông tin trên trang không phải khuyến nghị đầu tư.</span>
      </div>
    </footer>
  );
}
