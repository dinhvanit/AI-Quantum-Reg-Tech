"use client";

import { useRef, useState } from "react";
import {
  motion,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
  AnimatePresence,
} from "framer-motion";
import { ArrowRight, ArrowUpRight, CheckCircle2, FileText, Search } from "lucide-react";
import { Magnetic, rise, tide } from "./motion";
import { DEMO_URL } from "./links";

/* Số liệu thật trích từ Báo cáo Phát triển Bền vững 2025 của Vinamilk (phụ lục dữ liệu). */
const VNM_ESG = [
  {
    code: "E_08",
    name: "Tổng năng lượng tiêu thụ",
    value: "2.269.470",
    unit: "GJ",
    page: 138,
    quote: "Tổng năng lượng tiêu thụ của Vinamilk … MJ … 2.269.469.762",
    note: "Quy đổi MJ → GJ (×10⁻³)",
  },
  {
    code: "E_06",
    name: "Tổng nước tiêu thụ",
    value: "3.785.482",
    unit: "m³",
    page: 139,
    quote: "Tổng nước tiêu thụ … 3.785.482",
    note: "Theo GRI 303-5",
  },
  {
    code: "GHG",
    name: "Tổng phát thải KNK (theo báo cáo)",
    value: "253.353",
    unit: "tấn CO₂e",
    page: 139,
    quote: "… 253.353.363 kg CO2e",
    note: "Quy đổi kg → tấn (×10⁻³)",
  },
  {
    code: "S_01",
    name: "Tổng số người lao động",
    value: "9.064",
    unit: "người",
    page: 142,
    quote: "Tổng số … 9.064",
    note: "Khớp số liệu tự kiểm",
  },
];

const TICKERS = ["VNM", "SAB", "MCH", "MCM", "QNS", "KDC", "PAN"];

function Mockup() {
  const [active, setActive] = useState(0);
  const row = VNM_ESG[active];
  return (
    <div className="card ring-brand overflow-hidden text-left">
      {/* thanh cửa sổ */}
      <div className="flex items-center gap-3 border-b border-line px-4 py-3">
        <div className="flex gap-1.5">
          <span className="size-2.5 rounded-full bg-fg/15" />
          <span className="size-2.5 rounded-full bg-fg/15" />
          <span className="size-2.5 rounded-full bg-fg/15" />
        </div>
        <div className="mx-auto flex w-full max-w-sm items-center gap-2 rounded-lg border border-line bg-surface-2 px-3 py-1.5 font-mono text-[13px] font-medium text-subtle">
          <Search className="size-3" /> VNM · ESG · 2025
        </div>
        <span className="hidden font-mono text-[12px] font-medium uppercase tracking-wider text-subtle sm:block">
          Minh hoạ
        </span>
      </div>

      <div className="grid grid-cols-12">
        {/* cột mã */}
        <aside className="col-span-3 hidden border-r border-line p-3 md:block">
          <p className="mb-2 px-2 font-mono text-[12px] font-medium uppercase tracking-wider text-subtle">
            Doanh nghiệp
          </p>
          {TICKERS.map((t, i) => (
            <div
              key={t}
              className={`flex items-center justify-between rounded-lg px-2 py-1.5 font-mono text-xs ${
                i === 0 ? "bg-accent-soft text-accent" : "text-muted"
              }`}
            >
              {t}
              {i === 0 && <span className="size-1.5 rounded-full bg-ok" />}
            </div>
          ))}
        </aside>

        {/* bảng chỉ tiêu */}
        <div className="col-span-12 p-4 md:col-span-5 md:p-5">
          <div className="mb-4 flex items-baseline justify-between">
            <div>
              <p className="text-sm font-semibold">Vinamilk · ESG 2025</p>
              <p className="font-mono text-[13px] font-medium text-subtle">Báo cáo Phát triển Bền vững</p>
            </div>
            <span className="rounded-full border border-line px-2 py-0.5 font-mono text-[12px] font-medium text-ok">
              4 chỉ tiêu · có trang nguồn
            </span>
          </div>
          <ul className="space-y-1.5">
            {VNM_ESG.map((r, i) => (
              <li key={r.code}>
                <button
                  onMouseEnter={() => setActive(i)}
                  onFocus={() => setActive(i)}
                  onClick={() => setActive(i)}
                  className={`flex w-full items-center gap-3 rounded-xl border px-3 py-2.5 text-left transition-colors ${
                    i === active
                      ? "border-line bg-surface-2"
                      : "border-transparent hover:bg-surface-2/60"
                  }`}
                >
                  <span className={`font-mono text-[12px] font-medium ${r.code.startsWith("S") ? "text-c3" : "text-ok"}`}>{r.code}</span>
                  <span className="flex-1 truncate text-xs text-muted">{r.name}</span>
                  <span className="font-mono text-xs tabular-nums">
                    {r.value} <span className="text-subtle">{r.unit}</span>
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </div>

        {/* bằng chứng */}
        <div className="col-span-12 border-t border-line bg-surface-2/50 p-4 md:col-span-4 md:border-t-0 md:border-l md:p-5">
          <p className="mb-3 font-mono text-[12px] font-medium uppercase tracking-wider text-subtle">Bằng chứng</p>
          <AnimatePresence mode="wait">
            <motion.div
              key={row.code}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -8 }}
              transition={{ duration: 0.22 }}
              className="space-y-3"
            >
              <div className="flex items-center gap-2 text-xs">
                <FileText className="size-3.5 text-muted" />
                <span className="font-mono">VNM_2025_BCPTBV.pdf</span>
              </div>
              <div className="rounded-lg border border-line bg-surface p-3">
                <p className="mb-1 font-mono text-[12px] font-medium text-subtle">Trang {row.page}</p>
                <p className="text-xs leading-relaxed text-muted">“{row.quote}”</p>
              </div>
              <div className="space-y-1.5 font-mono text-[13px] font-medium">
                <p className="flex items-center gap-1.5 text-ok">
                  <CheckCircle2 className="size-3.5" /> Trích dẫn có trong PDF
                </p>
                <p className="flex items-center gap-1.5 text-ok">
                  <CheckCircle2 className="size-3.5" /> Con số khớp trích dẫn
                </p>
                <p className="text-subtle">{row.note}</p>
              </div>
            </motion.div>
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}

export function Hero() {
  const ref = useRef<HTMLElement>(null);
  const reduce = useReducedMotion();
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start start", "end start"] });
  const p = useSpring(scrollYProgress, { stiffness: 120, damping: 30, mass: 0.4 });
  const scale = useTransform(p, [0, 0.6], [1, 0.94]);
  const rotateX = useTransform(p, [0, 0.6], [0, 10]);
  const y = useTransform(p, [0, 0.6], [0, -30]);
  const glow = useTransform(p, [0, 0.5], [1, 0]);

  return (
    <section ref={ref} className="relative overflow-hidden pt-36 pb-20 md:pt-44 md:pb-28">
      <div className="grid-bg pointer-events-none absolute inset-0 -z-10 opacity-60" />
      <motion.div
        style={{ opacity: reduce ? 1 : glow }}
        className="pointer-events-none absolute left-1/2 top-24 -z-10 h-[620px] w-[1100px] -translate-x-1/2 aurora blur-2xl"
      />

      <motion.div
        variants={tide}
        initial={reduce ? "show" : "hidden"}
        animate="show"
        className="mx-auto max-w-7xl px-5 text-center md:px-8"
      >
        <motion.a
          variants={rise}
          href="#du-lieu"
          className="inline-flex items-center gap-2 rounded-full border border-line bg-surface/70 py-1 pr-3 pl-1 text-xs text-muted backdrop-blur hover:text-fg"
        >
          <span className="rounded-full bg-navy px-2 py-0.5 font-mono text-[12px] font-medium text-accent-fg">
            Chung kết
          </span>
          AI-Quantum Challenge 2026 · Top 6/18 vòng bán kết
          <ArrowRight className="size-3" />
        </motion.a>

        <motion.h1
          variants={rise}
          className="mx-auto mt-7 max-w-5xl text-[2.3rem] leading-[1.12] font-extrabold tracking-tight text-balance sm:text-5xl md:text-6xl"
        >
          Đánh giá tín nhiệm ESG và tối ưu danh mục <span className="whitespace-nowrap">đầu tư</span>{" "}<br className="hidden md:block" /><span className="text-accent">ngành F&B Việt Nam</span>
        </motion.h1>

        <motion.p
          variants={rise}
          className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-muted text-pretty md:text-lg"
        >
          Dữ liệu lấy từ báo cáo tài chính, báo cáo thường niên và báo cáo phát triển bền vững giai đoạn
          2021–2025. Mỗi chỉ tiêu ghi rõ tài liệu và số trang để người thẩm định đối chiếu lại.
        </motion.p>

        <motion.div variants={rise} className="mt-9 flex flex-wrap items-center justify-center gap-3">
          <Magnetic>
            <a
              href={DEMO_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-xl btn-brand px-5 py-3 text-sm font-medium transition-opacity hover:opacity-90"
            >
              Trải nghiệm bản demo <ArrowUpRight className="size-4" />
            </a>
          </Magnetic>
          <a
            href="#quy-trinh"
            className="inline-flex items-center gap-2 rounded-xl border border-line px-5 py-3 text-sm font-medium transition-colors hover:bg-accent-soft"
          >
            Xem cách hoạt động
          </a>
        </motion.div>
      </motion.div>

      <div className="mx-auto mt-16 max-w-6xl px-5 [perspective:1400px] md:mt-20 md:px-8">
        <motion.div
          initial={reduce ? false : { opacity: 0, y: 40, clipPath: "inset(8% 4% 0% 4% round 24px)" }}
          animate={{ opacity: 1, y: 0, clipPath: "inset(0% 0% 0% 0% round 24px)" }}
          transition={{ type: "spring", stiffness: 60, damping: 18, delay: 0.35 }}
          style={reduce ? undefined : { scale, rotateX, y, transformOrigin: "50% 0%" }}
        >
          <Mockup />
        </motion.div>
        <p className="mt-4 text-center font-mono text-[13px] font-medium text-subtle">
          Số liệu thật từ báo cáo phát triển bền vững 2025 của Vinamilk · chạm hoặc rê chuột lên từng chỉ tiêu để xem bằng chứng
        </p>
      </div>
    </section>
  );
}
