import type { Metadata } from "next";
import { Be_Vietnam_Pro, JetBrains_Mono } from "next/font/google";
import "./globals.css";

const jakarta = Be_Vietnam_Pro({
  subsets: ["latin", "vietnamese"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-jakarta",
  display: "swap",
});
const jetbrains = JetBrains_Mono({
  subsets: ["latin", "vietnamese"],
  variable: "--font-jetbrains",
  display: "swap",
});

export const metadata: Metadata = {
  title: "AI Quantum RegTech — Thẩm định ESG & tối ưu danh mục F&B",
  description:
    "Nền tảng RegTech ứng dụng AI trong đánh giá tín nhiệm ESG và tối ưu danh mục đầu tư ngành F&B Việt Nam. Đội QuantumRegTech (AQ2026-205).",
};


export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="vi" className={`${jakarta.variable} ${jetbrains.variable}`}>
      <body className="bg-bg text-fg">{children}</body>
    </html>
  );
}
