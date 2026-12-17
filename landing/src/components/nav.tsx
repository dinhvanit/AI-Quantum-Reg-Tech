"use client";

import { useState } from "react";
import { motion, useScroll, useMotionValueEvent } from "framer-motion";
import { ArrowUpRight, Atom, Menu, X } from "lucide-react";
import { Magnetic } from "./motion";
import { DEMO_URL } from "./links";

const LINKS = [
  { href: "#nganh", label: "Phạm vi" },
  { href: "#tinh-nang", label: "Tính năng" },
  { href: "#quy-trinh", label: "Quy trình" },
  { href: "#giao-dien", label: "Giao diện" },
  { href: "#thuat-ngu", label: "Thuật ngữ" },
  { href: "#doi-ngu", label: "Đội ngũ" },
];

export function Logo() {
  return (
    <a href="#" className="flex items-center gap-2 font-semibold tracking-tight">
      <span className="grid size-7 place-items-center rounded-lg bg-brand text-accent-fg shadow-[0_4px_14px_-4px_var(--c1)]">
        <Atom className="size-4" strokeWidth={2.2} />
      </span>
      <span>
        QuantumRegTech
      </span>
    </a>
  );
}

export function Navbar() {
  const { scrollY } = useScroll();
  const [scrolled, setScrolled] = useState(false);
  const [open, setOpen] = useState(false);
  useMotionValueEvent(scrollY, "change", (v) => setScrolled(v > 24));

  return (
    <header className="fixed inset-x-0 top-3 z-50 px-3">
      <motion.nav
        initial={{ y: -24, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={{ type: "spring", stiffness: 120, damping: 20 }}
        className={`mx-auto flex max-w-5xl items-center justify-between rounded-2xl border px-3 py-2 pl-4 backdrop-blur-xl transition-[background-color,border-color,box-shadow] duration-300 ${
          scrolled
            ? "border-line bg-surface/75 shadow-card"
            : "border-transparent bg-transparent"
        }`}
      >
        <Logo />
        <ul className="hidden items-center gap-1 md:flex">
          {LINKS.map((l) => (
            <li key={l.href}>
              <a
                href={l.href}
                className="rounded-lg px-3 py-2 text-sm text-muted transition-colors hover:bg-accent-soft hover:text-fg"
              >
                {l.label}
              </a>
            </li>
          ))}
        </ul>
        <div className="flex items-center gap-2">
          <Magnetic className="hidden sm:block">
            <a
              href={DEMO_URL}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl btn-brand px-4 py-2 text-sm font-medium transition-opacity hover:opacity-90"
            >
              Mở bản demo <ArrowUpRight className="size-4" />
            </a>
          </Magnetic>
          <button
            className="grid size-9 place-items-center rounded-full border border-line md:hidden"
            onClick={() => setOpen((o) => !o)}
            aria-label="Mở menu"
            aria-expanded={open}
          >
            {open ? <X className="size-4" /> : <Menu className="size-4" />}
          </button>
        </div>
      </motion.nav>
      {open && (
        <motion.div
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          className="mx-auto mt-2 max-w-5xl rounded-2xl border border-line bg-surface/95 p-2 shadow-card backdrop-blur-xl md:hidden"
        >
          {LINKS.map((l) => (
            <a
              key={l.href}
              href={l.href}
              onClick={() => setOpen(false)}
              className="block rounded-lg px-3 py-2.5 text-sm text-muted hover:bg-accent-soft hover:text-fg"
            >
              {l.label}
            </a>
          ))}
          <a
            href={DEMO_URL}
            target="_blank"
            rel="noreferrer"
            className="mt-1 flex items-center justify-center gap-1.5 rounded-xl btn-brand px-4 py-2.5 text-sm font-medium"
          >
            Mở bản demo <ArrowUpRight className="size-4" />
          </a>
        </motion.div>
      )}
    </header>
  );
}
