import type { Metadata } from "next";
import { Bento } from "@/components/landing/bento";
import { Metrics, Footer } from "@/components/landing/closing";
import { DoiNgu } from "@/components/landing/doi-ngu";
import { GiaoDien } from "@/components/landing/giao-dien";
import { Hero } from "@/components/landing/hero";
import { LogoCloud } from "@/components/landing/marquee";
import { SmoothScroll } from "@/components/landing/motion";
import { Navbar } from "@/components/landing/nav";
import { Nganh } from "@/components/landing/nganh";
import { Showcase } from "@/components/landing/showcase";
import "./landing.css";

export const metadata: Metadata = {
  title: "AI Quantum RegTech — Thẩm định ESG & tối ưu danh mục",
  description:
    "Nền tảng RegTech ứng dụng AI trong đánh giá tín nhiệm ESG và tối ưu danh mục đầu tư doanh nghiệp niêm yết Việt Nam: 154 mã thuộc 11 nhóm ngành, trọng tâm là 31 mã F&B.",
};

/** Trang chủ công khai (không cần đăng nhập). Ứng dụng phân tích bắt đầu ở /tong-quan. */
export default function LandingPage() {
  return (
    <div className="landing">
      <SmoothScroll>
        <Navbar />
        <main>
          <Hero />
          <LogoCloud />
          <Nganh />
          <Bento />
          <Showcase />
          <GiaoDien />
          <Metrics />
          <DoiNgu />
        </main>
        <Footer />
      </SmoothScroll>
    </div>
  );
}
