import { SmoothScroll } from "@/components/motion";
import { Navbar } from "@/components/nav";
import { Hero } from "@/components/hero";
import { LogoCloud } from "@/components/marquee";
import { Bento } from "@/components/bento";
import { Nganh } from "@/components/nganh";
import { Showcase } from "@/components/showcase";
import { Glossary } from "@/components/glossary";
import { GiaoDien } from "@/components/giao-dien";
import { DoiNgu } from "@/components/doi-ngu";
import { Metrics, Cta, Footer } from "@/components/closing";

export default function Home() {
  return (
    <SmoothScroll>
      <Navbar />
      <main>
        <Hero />
        <LogoCloud />
        <Nganh />
        <Bento />
        <Showcase />
        <GiaoDien />
        <Glossary />
        <Metrics />
        <DoiNgu />
        <Cta />
      </main>
      <Footer />
    </SmoothScroll>
  );
}
