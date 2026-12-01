/**
 * Presentasi — tombol ubah tema.
 * Satu tombol, satu aksi. Ikon matahari dan bulan bertumpuk lalu bertukar
 * posisi, sehingga gerakannya terbaca sebagai "beralih", bukan dua ikon
 * yang muncul-hilang tanpa hubungan.
 */

"use client";

import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import type { Theme } from "@/domain/theme";

interface ThemeToggleProps {
  readonly theme: Theme;
  readonly onToggle: () => void;
  readonly isReady: boolean;
}

const EASE = [0.22, 1, 0.36, 1] as const;

export function ThemeToggle({ theme, onToggle, isReady }: ThemeToggleProps) {
  const reduced = useReducedMotion();
  const label =
    theme === "dark" ? "Ubah ke tampilan terang" : "Ubah ke tampilan gelap";

  return (
    <button
      type="button"
      onClick={onToggle}
      aria-label={label}
      title={label}
      aria-pressed={theme === "light"}
      /* Ukuran 44px: target sentuh minimum yang nyaman. */
      className="group relative grid h-11 w-11 place-items-center overflow-hidden rounded-full border border-line-strong bg-surface-2/70 text-text-secondary transition-colors duration-300 hover:border-gold-400/60 hover:text-text-primary"
    >
      <AnimatePresence initial={false} mode="wait">
        <motion.span
          key={theme}
          initial={reduced ? false : { opacity: 0, rotate: -70, scale: 0.6 }}
          animate={{ opacity: isReady ? 1 : 0, rotate: 0, scale: 1 }}
          exit={reduced ? undefined : { opacity: 0, rotate: 70, scale: 0.6 }}
          transition={{ duration: 0.42, ease: EASE }}
          className="absolute grid place-items-center"
        >
          {theme === "dark" ? <MoonIcon /> : <SunIcon />}
        </motion.span>
      </AnimatePresence>

      {/* Cincin cahaya yang menyebar sekali saat ditekan. */}
      <span className="pointer-events-none absolute inset-0 rounded-full opacity-0 ring-2 ring-gold-400/0 transition-all duration-500 group-active:ring-gold-400/50 group-active:opacity-100" />
    </button>
  );
}

function MoonIcon() {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
    </svg>
  );
}

function SunIcon() {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.7"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <circle cx="12" cy="12" r="4.2" />
      <path d="M12 2.6v2.2M12 19.2v2.2M2.6 12h2.2M19.2 12h2.2M5.3 5.3l1.6 1.6M17.1 17.1l1.6 1.6M18.7 5.3l-1.6 1.6M6.9 17.1l-1.6 1.6" />
    </svg>
  );
}
