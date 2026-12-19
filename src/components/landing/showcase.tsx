"use client";

import { useRef, useState } from "react";
import {
  AnimatePresence,
  motion,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
  useSpring,
} from "framer-motion";
import { CheckCircle2, Database, FileDown, FileText, Globe, Upload } from "lucide-react";

const STEPS = [
  {
    n: "01",
    title: "Kết nối",
    lead: "Chọn mã niêm yết hoặc tải lên báo cáo nội bộ.",
    body: "Dữ liệu tài chính 2021–2025 lấy từ báo cáo công bố; báo cáo thường niên và báo cáo phát triển bền vững là nguồn cho chỉ tiêu ESG. Bản scan được nhận dạng chữ ngay trên trình duyệt.",
  },
  {
    n: "02",
    title: "Tự động hoá",
    lead: "Tính chỉ số và trích chỉ tiêu, kèm bằng chứng.",
    body: "Altman Z và CAPM được tính bằng công thức cố định, không qua mô hình ngôn ngữ. Chỉ tiêu ESG chỉ được giữ khi câu trích dẫn có thật trong PDF và con số khớp với trích dẫn.",
  },
  {
    n: "03",
    title: "Mở rộng",
    lead: "Dựng danh mục và xuất báo cáo thẩm định.",
    body: "Đưa điểm tín nhiệm và ESG vào bài toán tối ưu danh mục, rồi xuất báo cáo thẩm định từng doanh nghiệp để hội đồng đầu tư xem lại.",
  },
];

function VisualConnect() {
  const src = [
    { icon: Globe, t: "Báo cáo tài chính công bố", s: "2021 → 2025" },
    { icon: FileText, t: "Báo cáo thường niên", s: "BCTN · PDF" },
    { icon: FileText, t: "Báo cáo phát triển bền vững", s: "BCPTBV · PDF" },
    { icon: Upload, t: "Báo cáo nội bộ tải lên", s: "Xử lý trên trình duyệt" },
  ];
  return (
    <div className="space-y-2.5">
      {src.map(({ icon: I, t, s }, i) => (
        <motion.div
          key={t}
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: i * 0.07, type: "spring", stiffness: 140, damping: 20 }}
          className="flex items-center gap-3 rounded-xl border border-line bg-surface px-4 py-3"
        >
          <I className="size-4 text-accent" />
          <span className="flex-1 text-sm">{t}</span>
          <span className="font-mono text-[13px] font-medium text-subtle">{s}</span>
        </motion.div>
      ))}
      <div className="flex items-center justify-center gap-2 pt-2 font-mono text-[13px] font-medium text-subtle">
        <Database className="size-3.5" /> Hợp nhất theo mã · năm
      </div>
    </div>
  );
}

function VisualAutomate() {
  const checks = [
    ["Altman Z · Z′ · Z″", "Công thức cố định"],
    ["CAPM · beta", "Giá tháng"],
    ["Trích dẫn có trong PDF", "Khớp ≥ 85% từ"],
    ["Con số nằm trong trích dẫn", "Tự kiểm"],
    ["Quy đổi đơn vị", "MJ → GJ · kg → tấn"],
  ];
  return (
    <div className="rounded-xl border border-line bg-surface p-4">
      <p className="mb-3 font-mono text-[12px] font-medium uppercase tracking-wider text-subtle">Kiểm tra tự động</p>
      <ul className="space-y-2">
        {checks.map(([a, b], i) => (
          <motion.li
            key={a}
            initial={{ opacity: 0, x: 12 }}
            animate={{ opacity: 1, x: 0 }}
            transition={{ delay: i * 0.08, type: "spring", stiffness: 140, damping: 20 }}
            className="flex items-center gap-3 text-sm"
          >
            <CheckCircle2 className="size-4 text-ok" />
            <span className="flex-1">{a}</span>
            <span className="font-mono text-[13px] font-medium text-subtle">{b}</span>
          </motion.li>
        ))}
      </ul>
    </div>
  );
}

function VisualScale() {
  return (
    <div className="rounded-xl border border-line bg-surface p-5">
      <div className="flex items-center justify-between border-b border-line pb-3">
        <div>
          <p className="text-sm font-semibold">Báo cáo thẩm định</p>
          <p className="font-mono text-[13px] font-medium text-subtle">VNM · Vinamilk</p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded-lg btn-brand px-3 py-1.5 text-xs font-medium">
          <FileDown className="size-3.5" /> Xuất PDF
        </span>
      </div>
      <div className="mt-4 space-y-2.5">
        {["Hồ sơ doanh nghiệp", "Chỉ số tín nhiệm", "Chỉ tiêu ESG & nguồn", "Tín hiệu OSINT đã duyệt", "Vị trí trong danh mục"].map(
          (s, i) => (
            <motion.div
              key={s}
              initial={{ opacity: 0, scaleX: 0.9 }}
              animate={{ opacity: 1, scaleX: 1 }}
              transition={{ delay: i * 0.06 }}
              className="flex origin-left items-center gap-3"
            >
              <span className="font-mono text-[12px] font-medium text-subtle">{String(i + 1).padStart(2, "0")}</span>
              <span className="text-sm text-muted">{s}</span>
              <span className="h-px flex-1 bg-line" />
            </motion.div>
          ),
        )}
      </div>
    </div>
  );
}

const VISUALS = [VisualConnect, VisualAutomate, VisualScale];

export function Showcase() {
  const ref = useRef<HTMLElement>(null);
  const reduce = useReducedMotion();
  const [active, setActive] = useState(0);
  const { scrollYProgress } = useScroll({ target: ref, offset: ["start center", "end center"] });
  const bar = useSpring(scrollYProgress, { stiffness: 120, damping: 30 });
  useMotionValueEvent(scrollYProgress, "change", (v) => {
    setActive(Math.min(STEPS.length - 1, Math.max(0, Math.floor(v * STEPS.length))));
  });
  const Visual = VISUALS[active];

  return (
    <section ref={ref} id="quy-trinh" className="py-24 md:py-32">
      <div className="mx-auto max-w-7xl px-5 md:px-8">
        <div className="max-w-2xl">
          <p className="font-mono text-sm font-semibold uppercase tracking-[0.14em] text-navy">Quy trình</p>
          <h2 className="mt-4 text-4xl leading-[1.08] font-bold tracking-tight text-balance md:text-5xl">
            Quy trình thẩm định một doanh nghiệp
          </h2>
        </div>

        <div className="mt-16 grid grid-cols-1 gap-10 lg:grid-cols-12 lg:gap-16">
          {/* khung hình ghim (chỉ desktop) */}
          <div className="hidden lg:col-span-6 lg:block">
            <div className="sticky top-28">
              <div className="card ring-brand p-6">
                <div className="mb-5 flex items-center justify-between">
                  <span className="font-mono text-xs text-subtle">
                    {STEPS[active].n} / 03 · {STEPS[active].title}
                  </span>
                  <div className="h-1 w-28 overflow-hidden rounded-full bg-surface-2">
                    <motion.div style={{ scaleX: bar }} className="h-full origin-left bg-brand" />
                  </div>
                </div>
                <div className="relative min-h-[320px]">
                  <AnimatePresence mode="wait">
                    <motion.div
                      key={active}
                      initial={reduce ? false : { opacity: 0, y: 16 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -16 }}
                      transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
                    >
                      <Visual />
                    </motion.div>
                  </AnimatePresence>
                </div>
              </div>
            </div>
          </div>

          {/* các bước cuộn qua */}
          <ol className="lg:col-span-6">
            {STEPS.map((s, i) => {
              const V = VISUALS[i];
              return (
                <li key={s.n} className="flex min-h-0 flex-col justify-center py-6 lg:min-h-[70vh] lg:py-0">
                  <div
                    className={`transition-opacity duration-500 ${active === i ? "" : "lg:opacity-35"}`}
                  >
                    <p className="text-brand font-mono text-sm font-medium">{s.n}.</p>
                    <h3 className="mt-2 text-3xl font-bold tracking-tight">{s.title}</h3>
                    <p className="mt-3 text-lg text-fg/90">{s.lead}</p>
                    <p className="mt-3 max-w-lg leading-relaxed text-muted">{s.body}</p>
                  </div>
                  {/* trên mobile hiện visual ngay dưới mỗi bước, không ghim */}
                  <div className="card mt-6 p-5 lg:hidden">
                    <V />
                  </div>
                </li>
              );
            })}
          </ol>
        </div>
      </div>
    </section>
  );
}
