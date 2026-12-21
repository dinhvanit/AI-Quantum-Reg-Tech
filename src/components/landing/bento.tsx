"use client";

import { useEffect, useState, type ReactNode } from "react";
import { motion, useReducedMotion } from "framer-motion";
import {
  Atom,
  Building2,
  Command,
  FileScan,
  Leaf,
  Newspaper,
  PieChart,
  ShieldCheck,
} from "lucide-react";
import { Tide, useSpotlight, wave } from "./motion";

const TONES = {
  indigo: { c: "#142a47", soft: "rgb(20 42 71 / 0.12)" },
  emerald: { c: "#02603f", soft: "rgb(2 96 63 / 0.12)" },
  cyan: { c: "#173f70", soft: "rgb(23 63 112 / 0.12)" },
  amber: { c: "#9a4508", soft: "rgb(154 69 8 / 0.12)" },
  violet: { c: "#0a4a50", soft: "rgb(10 74 80 / 0.12)" },
  pink: { c: "#365314", soft: "rgb(54 83 20 / 0.12)" },
} as const;
type Tone = keyof typeof TONES;

function Card({
  className = "",
  tone = "indigo",
  icon,
  title,
  body,
  tag,
  children,
}: {
  className?: string;
  tone?: Tone;
  icon: ReactNode;
  title: string;
  body: string;
  tag?: string;
  children: ReactNode;
}) {
  const ref = useSpotlight<HTMLDivElement>();
  return (
    <motion.div variants={wave} className={className}>
      <div
        ref={ref}
        className="card spotlight flex h-full flex-col p-6 md:p-7"
        style={{ "--glow": TONES[tone].soft, "--tone": TONES[tone].c } as React.CSSProperties}
      >
        <div
          className="pointer-events-none absolute -top-24 -right-24 -z-10 size-72 rounded-full opacity-100 blur-3xl"
          style={{ background: TONES[tone].soft }}
        />
        <div className="flex items-center justify-between">
          <span
            className="grid size-9 place-items-center rounded-xl"
            style={{ background: TONES[tone].soft, color: TONES[tone].c }}
          >
            {icon}
          </span>
          {tag && (
            <span
              className="rounded-full px-2.5 py-1 font-mono text-[12px] font-medium uppercase tracking-wider"
              style={{ background: TONES[tone].soft, color: TONES[tone].c }}
            >
              {tag}
            </span>
          )}
        </div>
        <div className="mt-6 flex-1">{children}</div>
        <h3 className="mt-6 text-xl font-bold tracking-tight">{title}</h3>
        <p className="mt-1.5 text-[15px] leading-relaxed text-muted">{body}</p>
      </div>
    </motion.div>
  );
}

/* --- micro UI: thanh lệnh gõ tự động --- */
const QUERIES = ["VNM", "SAB Altman Z", "MCM CAPM beta", "QNS hồ sơ 2025"];
function CommandBar() {
  const reduce = useReducedMotion();
  const [qi, setQi] = useState(0);
  const [n, setN] = useState(reduce ? QUERIES[0].length : 0);
  useEffect(() => {
    if (reduce) return;
    const q = QUERIES[qi];
    const t = setTimeout(
      () => {
        if (n < q.length) setN(n + 1);
        else {
          setN(0);
          setQi((qi + 1) % QUERIES.length);
        }
      },
      n < q.length ? 90 : 1800,
    );
    return () => clearTimeout(t);
  }, [n, qi, reduce]);
  const text = QUERIES[qi].slice(0, n);
  return (
    <div className="rounded-xl border border-line bg-surface-2/60 p-2">
      <div className="flex items-center gap-2 rounded-lg border border-line bg-surface px-3 py-2.5">
        <Command className="size-3.5 text-subtle" />
        <span className="font-mono text-sm">
          {text}
          <span className="ml-0.5 inline-block h-4 w-px translate-y-0.5 animate-pulse bg-fg" />
        </span>
        <kbd className="ml-auto rounded border border-line px-1.5 font-mono text-[12px] font-medium text-subtle">⌘K</kbd>
      </div>
      <ul className="mt-2 space-y-1 px-1 font-mono text-xs">
        {["Hồ sơ doanh nghiệp", "Chỉ số tài chính 2021–2025", "Báo cáo thẩm định (PDF)"].map((r, i) => (
          <li
            key={r}
            className={`flex items-center justify-between rounded-md px-2 py-1.5 ${i === 0 ? "bg-accent-soft text-accent" : "text-muted"}`}
          >
            {r}
            <span className="text-subtle">↵</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

/* --- micro UI: các bước xử lý PDF --- */
function PdfPipeline() {
  const steps = ["bctc-noi-bo.pdf", "Nhận dạng chữ (OCR)", "Bảng cân đối · KQKD", "Altman Z′"];
  return (
    <ol className="space-y-2">
      {steps.map((s, i) => (
        <motion.li
          key={s}
          initial={{ opacity: 0, x: -10 }}
          whileInView={{ opacity: 1, x: 0 }}
          viewport={{ once: true }}
          transition={{ delay: 0.15 + i * 0.12, type: "spring", stiffness: 120, damping: 18 }}
          className="flex items-center gap-3 rounded-lg border border-line bg-surface-2/60 px-3 py-2 font-mono text-xs"
        >
          <span className="grid size-5 place-items-center rounded-full bg-[var(--tone)] text-[12px] font-medium text-white">
            {i + 1}
          </span>
          {s}
        </motion.li>
      ))}
      <li className="flex items-center gap-2 pt-1 font-mono text-[13px] font-medium text-ok">
        <ShieldCheck className="size-3.5" /> File gốc không rời khỏi máy của bạn
      </li>
    </ol>
  );
}

/* --- micro UI: đường biên hiệu quả --- */
function Frontier() {
  const reduce = useReducedMotion();
  return (
    <div className="rounded-xl border border-line bg-surface-2/40 p-4">
      <svg viewBox="0 0 300 150" className="h-36 w-full" aria-hidden>
        <defs>
          <linearGradient id="frontier" x1="0" x2="1">
            <stop offset="0" stopColor="#02603f" />
            <stop offset="0.55" stopColor="#4d7c0f" />
            <stop offset="1" stopColor="#142a47" />
          </linearGradient>
        </defs>
        {[30, 70, 110].map((y) => (
          <line key={y} x1="0" x2="300" y1={y} y2={y} stroke="var(--line)" />
        ))}
        <motion.path
          d="M20 135 C 60 70, 110 40, 280 22"
          fill="none"
          stroke="url(#frontier)"
          strokeWidth="2.5"
          strokeLinecap="round"
          initial={{ pathLength: reduce ? 1 : 0 }}
          whileInView={{ pathLength: 1 }}
          viewport={{ once: true }}
          transition={{ duration: 1.4, ease: [0.22, 1, 0.36, 1] }}
        />
        {[
          [60, 112],
          [95, 98],
          [140, 104],
          [180, 80],
          [210, 92],
          [240, 70],
        ].map(([x, y], i) => (
          <circle key={i} cx={x} cy={y} r="3.5" fill="var(--subtle)" opacity="0.7" />
        ))}
        <motion.circle
          cx="150"
          cy="46"
          r="6"
          fill="#3f6212"
          initial={{ scale: 0 }}
          whileInView={{ scale: 1 }}
          viewport={{ once: true }}
          transition={{ delay: 1.2, type: "spring" }}
        />
      </svg>
      <div className="mt-2 flex justify-between font-mono text-[12px] font-medium text-subtle">
        <span>Rủi ro →</span>
        <span className="text-[#3f6212]">● Danh mục đề xuất</span>
      </div>
    </div>
  );
}

/* --- micro UI: hàng chờ duyệt OSINT --- */
function ReviewQueue() {
  const items = [
    ["Tin công bố thông tin bất thường", "Chờ duyệt", "text-warn"],
    ["Bài báo về xử lý nước thải", "Đã duyệt", "text-ok"],
    ["Tin trùng lặp từ nguồn khác", "Bỏ qua", "text-subtle"],
  ];
  return (
    <ul className="space-y-2">
      {items.map(([t, s, c]) => (
        <li key={t} className="flex items-center gap-3 rounded-lg border border-line bg-surface-2/60 px-3 py-2">
          <span className="flex-1 truncate text-xs text-muted">{t}</span>
          <span className={`font-mono text-[12px] font-medium ${c}`}>● {s}</span>
        </li>
      ))}
    </ul>
  );
}

/* --- micro UI: chỉ tiêu ESG --- */
function EsgBadges() {
  const rows = [
    ["E", "Năng lượng, nước, phát thải", 12, "#02603f"],
    ["S", "Lao động, an toàn, đào tạo", 13, "#0f5e63"],
    ["G", "HĐQT, độc lập, đa dạng giới", 7, "#142a47"],
  ] as const;
  return (
    <div className="space-y-3">
      {rows.map(([k, label, n, col], i) => (
        <div key={k}>
          <div className="mb-1 flex justify-between text-xs">
            <span className="text-muted">
              <span className="mr-2 font-mono font-semibold" style={{ color: col }}>{k}</span>
              {label}
            </span>
            <span className="font-mono text-subtle">{n} chỉ tiêu</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-surface-2">
            <motion.div
              className="h-full origin-left rounded-full"
              style={{ background: col }}
              initial={{ scaleX: 0 }}
              whileInView={{ scaleX: n / 13 }}
              viewport={{ once: true }}
              transition={{ delay: 0.2 + i * 0.1, type: "spring", stiffness: 60, damping: 18 }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

/* --- micro UI: QUBO --- */
function Qubo() {
  const reduce = useReducedMotion();
  return (
    <div className="grid grid-cols-6 gap-1.5">
      {Array.from({ length: 24 }).map((_, i) => (
        <motion.span
          key={i}
          className="aspect-square rounded-md bg-brand"
          initial={{ opacity: 0.14 }}
          animate={reduce ? { opacity: 0.25 } : { opacity: [0.14, (i * 7) % 5 === 0 ? 1 : 0.35, 0.14] }}
          transition={{ duration: 3, repeat: Infinity, delay: (i % 6) * 0.15 + Math.floor(i / 6) * 0.2 }}
        />
      ))}
    </div>
  );
}

export function Bento() {
  return (
    <section id="tinh-nang" className="py-24 md:py-32">
      <div className="mx-auto max-w-7xl px-5 md:px-8">
        <Tide className="max-w-2xl">
          <motion.p variants={wave} className="font-mono text-sm font-semibold uppercase tracking-[0.14em] text-navy">
            Tính năng
          </motion.p>
          <motion.h2
            variants={wave}
            className="mt-4 text-4xl leading-[1.08] font-bold tracking-tight text-balance md:text-5xl"
          >
            Các chức năng chính của nền tảng
          </motion.h2>
        </Tide>

        <Tide className="mt-14 grid grid-cols-1 gap-4 md:grid-cols-6 lg:grid-cols-12">
          <Card
            className="md:col-span-6 lg:col-span-7"
            tone="indigo"
            icon={<Building2 className="size-4" />}
            title="Cổng 1 · Tra cứu công khai"
            body="Hồ sơ doanh nghiệp, Altman Z và CAPM tính lại từ báo cáo tài chính 2021–2025, kèm báo cáo thẩm định in ra PDF."
          >
            <CommandBar />
          </Card>
          <Card
            className="md:col-span-3 lg:col-span-5"
            tone="cyan"
            icon={<FileScan className="size-4" />}
            title="Cổng 2 · Nạp dữ liệu bảo mật"
            body="Đọc PDF và nhận dạng chữ bản scan ngay trên trình duyệt để tính chỉ số từ báo cáo tài chính nội bộ do doanh nghiệp cung cấp."
          >
            <PdfPipeline />
          </Card>
          <Card
            className="md:col-span-3 lg:col-span-4"
            tone="emerald"
            icon={<Leaf className="size-4" />}
            title="Chỉ tiêu ESG có trích dẫn"
            body="Mỗi chỉ tiêu đi kèm tên tài liệu, số trang và câu trích nguyên văn để người thẩm định kiểm lại."
            tag="Vòng chung kết"
          >
            <EsgBadges />
          </Card>
          <Card
            className="md:col-span-6 lg:col-span-8"
            tone="pink"
            icon={<PieChart className="size-4" />}
            title="Tối ưu danh mục Markowitz + ESG"
            body="Ước lượng hiệp phương sai từ giá tháng, giải bằng SLSQP và cộng điểm ESG vào hàm mục tiêu để chọn tỷ trọng."
          >
            <Frontier />
          </Card>
          <Card
            className="md:col-span-3 lg:col-span-7"
            tone="amber"
            icon={<Newspaper className="size-4" />}
            title="OSINT có người duyệt"
            body="Quét tin công khai về doanh nghiệp; mọi tín hiệu chỉ được cập nhật sau khi người thẩm định xác nhận."
          >
            <ReviewQueue />
          </Card>
          <Card
            className="md:col-span-3 lg:col-span-5"
            tone="violet"
            icon={<Atom className="size-4" />}
            title="Lõi lượng tử · QUBO + QAOA"
            body="Chọn đúng K mã bằng QUBO (vét cạn, simulated annealing, QAOA mô phỏng vector trạng thái trên CPU) và so sánh với Markowitz; chưa chạy trên phần cứng lượng tử thật."
            tag="Mô phỏng / Vòng 2"
          >
            <Qubo />
          </Card>
        </Tide>
      </div>
    </section>
  );
}
