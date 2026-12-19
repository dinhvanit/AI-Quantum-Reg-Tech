"use client";

import { motion } from "framer-motion";
import { Tide, wave } from "./motion";

/* Giải thích thuật ngữ bằng lời thường, cho người đọc không chuyên. */
const TERMS = [
  {
    t: "ESG",
    full: "Môi trường · Xã hội · Quản trị",
    d: "Bộ tiêu chí đánh giá doanh nghiệp ngoài con số tài chính: phát thải, dùng nước, an toàn lao động, cơ cấu hội đồng quản trị…",
  },
  {
    t: "GRI",
    full: "Global Reporting Initiative",
    d: "Bộ chuẩn quốc tế cho báo cáo phát triển bền vững. Mã như GRI 302-1 chỉ đúng một chỉ tiêu, ở đây là năng lượng tiêu thụ.",
  },
  {
    t: "Altman Z · Z′",
    full: "Điểm cảnh báo kiệt quệ tài chính",
    d: "Tính từ 5 tỷ số trên báo cáo tài chính. Với doanh nghiệp niêm yết (Z): trên 2,99 là vùng an toàn, dưới 1,81 là vùng nguy hiểm. Z′ là phiên bản cho doanh nghiệp chưa niêm yết, có hệ số và ngưỡng riêng.",
  },
  {
    t: "CAPM · Beta",
    full: "Lợi suất kỳ vọng theo rủi ro",
    d: "Beta đo cổ phiếu dao động mạnh hay nhẹ so với thị trường. CAPM dùng beta để ước tính lợi suất tương xứng: lãi suất phi rủi ro + beta × phần bù rủi ro thị trường.",
  },
  {
    t: "Markowitz",
    full: "Tối ưu danh mục theo rủi ro – lợi nhuận",
    d: "Chọn tỷ trọng các cổ phiếu sao cho lợi nhuận kỳ vọng cao mà rủi ro thấp, tận dụng việc các mã không lên xuống cùng lúc (hiệp phương sai).",
  },
  {
    t: "OSINT",
    full: "Thông tin từ nguồn mở",
    d: "Tin tức và công bố công khai về doanh nghiệp. Một bài báo chỉ là tín hiệu cần kiểm tra, không phải bằng chứng vi phạm.",
  },
  {
    t: "OCR",
    full: "Nhận dạng chữ trong ảnh",
    d: "Biến bản scan báo cáo thành chữ máy đọc được, để lấy số liệu từ tài liệu không có lớp chữ.",
  },
  {
    t: "QUBO",
    full: "Bài toán tối ưu với biến 0/1",
    d: "Mỗi cổ phiếu là một lựa chọn chọn (1) hoặc bỏ (0). Đây là dạng bài toán mà các thuật toán lượng tử như ủ lượng tử hay QAOA có thể giải.",
  },
];

export function Glossary() {
  return (
    <section id="thuat-ngu" className="border-t border-line bg-surface-2/50 py-24 md:py-32">
      <div className="mx-auto max-w-7xl px-5 md:px-8">
        <Tide className="max-w-2xl">
          <motion.p variants={wave} className="font-mono text-sm font-semibold uppercase tracking-[0.14em] text-navy">
            Thuật ngữ
          </motion.p>
          <motion.h2
            variants={wave}
            className="mt-4 text-4xl leading-[1.08] font-bold tracking-tight text-balance md:text-5xl"
          >
            Giải thích thuật ngữ
          </motion.h2>
        </Tide>

        <Tide className="mt-12 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {TERMS.map((x) => (
            <motion.dl key={x.t} variants={wave} className="card p-6">
              <dt>
                <span className="text-brand text-2xl font-extrabold tracking-tight">{x.t}</span>
                <span className="mt-1 block text-sm font-semibold text-fg">{x.full}</span>
              </dt>
              <dd className="mt-3 text-[15px] leading-relaxed text-muted">{x.d}</dd>
            </motion.dl>
          ))}
        </Tide>
      </div>
    </section>
  );
}
