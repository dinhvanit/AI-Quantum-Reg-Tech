"use client";

import { useEffect, useRef, useState } from "react";
import { animate, motion, useInView, useReducedMotion } from "framer-motion";
import { ArrowUpRight, Github } from "lucide-react";
import { Magnetic, Tide, wave } from "./motion";
import { Logo } from "./nav";
import { DEMO_URL, REPO_URL } from "./links";

/* ---------- Số liệu phạm vi ---------- */
const METRICS = [
  { value: 30, suffix: "", label: "Doanh nghiệp F&B", note: "đủ dữ liệu tài chính và ESG" },
  { value: 54, suffix: "", label: "Mã có dữ liệu tài chính", note: "dùng cho bài toán danh mục" },
  { value: 5, suffix: " năm", label: "Chuỗi dữ liệu", note: "2021 → 2025" },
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

/* ---------- Nguyên tắc (thay cho lời chứng thực: đội chưa có khách hàng thật) ---------- */
const PRINCIPLES = [
  {
    quote: "Không có bằng chứng thì không có kết luận. Mỗi con số phải chỉ ra được tài liệu và trang gốc.",
    who: "Bằng chứng trước kết luận",
    ref: "Hiến chương dự án · Điều 1",
  },
  {
    quote: "Chỉ số tài chính được tính bằng công thức cố định, cùng đầu vào luôn ra cùng kết quả.",
    who: "Tính toán tất định",
    ref: "Hiến chương dự án · Điều 2",
  },
  {
    quote: "Mô hình AI đề xuất, con người quyết định. Không cập nhật nào quan trọng diễn ra mà không qua duyệt.",
    who: "Con người duyệt cuối",
    ref: "Hiến chương dự án · Điều 3",
  },
  {
    quote: "Báo cáo nội bộ mặc định được xử lý ngay trên trình duyệt; văn bản chỉ gửi tới mô hình bên ngoài khi người dùng đồng ý.",
    who: "Riêng tư từ thiết kế",
    ref: "Hiến chương dự án · Điều 4",
  },
];

export function Metrics() {
  return (
    <section id="nguyen-tac" className="border-t border-line py-24 md:py-32">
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
        <p className="mt-4 font-mono text-[13px] font-medium text-subtle">
          Phạm vi dữ liệu chuẩn bị cho vòng chung kết AI-Quantum Challenge 2026.
        </p>

        <div className="mt-24 max-w-2xl">
          <p className="font-mono text-sm font-semibold uppercase tracking-[0.14em] text-navy">Nguyên tắc</p>
          <h2 className="mt-4 text-4xl leading-[1.08] font-bold tracking-tight text-balance md:text-5xl">
            Nguyên tắc xây dựng sản phẩm
          </h2>
        </div>

        <Tide className="mt-12 grid grid-cols-1 gap-4 md:grid-cols-2">
          {PRINCIPLES.map((p) => (
            <motion.figure key={p.who} variants={wave} className="card flex flex-col justify-between p-7">
              <blockquote className="text-lg leading-relaxed tracking-tight text-pretty">“{p.quote}”</blockquote>
              <figcaption className="mt-8 flex items-center justify-between border-t border-line pt-4">
                <span className="text-sm font-medium">{p.who}</span>
                <span className="font-mono text-[13px] font-medium text-subtle">{p.ref}</span>
              </figcaption>
            </motion.figure>
          ))}
        </Tide>
      </div>
    </section>
  );
}

export function Cta() {
  return (
    <section className="px-5 pb-24 md:px-8 md:pb-32">
      <motion.div
        initial={{ opacity: 0, clipPath: "inset(10% 6% 10% 6% round 28px)" }}
        whileInView={{ opacity: 1, clipPath: "inset(0% 0% 0% 0% round 28px)" }}
        viewport={{ once: true, amount: 0.4 }}
        transition={{ type: "spring", stiffness: 60, damping: 20 }}
        className="relative mx-auto max-w-7xl overflow-hidden rounded-[28px] bg-brand px-6 py-20 text-center text-accent-fg md:py-28"
      >
        <div className="pointer-events-none absolute inset-x-0 -top-40 mx-auto h-80 w-[700px] rounded-full bg-[radial-gradient(closest-side,rgb(255_255_255/0.35),transparent)] blur-2xl" />
        <h2 className="relative mx-auto max-w-3xl text-4xl leading-[1.08] font-bold tracking-tight text-balance md:text-6xl">
          Dùng thử bản demo
        </h2>
        <p className="relative mx-auto mt-5 max-w-xl opacity-85">
          Chọn một mã F&B để xem hồ sơ doanh nghiệp, chỉ số tín nhiệm, chỉ tiêu ESG và báo cáo thẩm định.
        </p>
        <div className="relative mt-10 flex flex-wrap justify-center gap-3">
          <Magnetic>
            <a
              href={DEMO_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-xl bg-surface px-5 py-3 text-sm font-medium text-fg shadow-lg transition-opacity hover:opacity-90"
            >
              Mở bản demo <ArrowUpRight className="size-4" />
            </a>
          </Magnetic>
          <a
            href={REPO_URL}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-2 rounded-xl border border-current/30 px-5 py-3 text-sm font-medium transition-colors hover:bg-black/5"
          >
            <Github className="size-4" /> Mã nguồn
          </a>
        </div>
      </motion.div>
    </section>
  );
}

const FOOTER = [
  {
    h: "Sản phẩm",
    l: [
      ["Tính năng", "#tinh-nang"],
      ["Quy trình", "#quy-trinh"],
      ["Bản demo", DEMO_URL],
    ],
  },
  {
    h: "Dữ liệu",
    l: [
      ["Phạm vi doanh nghiệp", "#du-lieu"],
      ["Nguyên tắc", "#nguyen-tac"],
      ["Mã nguồn", REPO_URL],
    ],
  },
  {
    h: "Đội thi",
    l: [
      ["QuantumRegTech · AQ2026-205", null],
      ["Học viện Tài chính", null],
      ["AI-Quantum Challenge 2026", null],
    ],
  },
];

export function Footer() {
  return (
    <footer className="border-t border-line">
      <div className="mx-auto grid max-w-7xl grid-cols-2 gap-10 px-5 py-16 md:grid-cols-4 md:px-8">
        <div className="col-span-2 md:col-span-1">
          <Logo />
          <p className="mt-4 max-w-xs text-[15px] leading-relaxed text-muted">
            Nền tảng RegTech ứng dụng AI trong đánh giá tín nhiệm ESG và tối ưu danh mục đầu tư ngành F&B Việt Nam.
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
