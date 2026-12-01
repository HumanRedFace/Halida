/**
 * Presentasi — animasi masuk yang dapat dipakai ulang.
 * Semua durasi/easing mengikuti token di globals.css.
 *
 * PENTING — animasi tidak boleh membuat konten tak terlihat di HTML awal.
 *
 * Sebelumnya komponen ini memakai `initial={{ opacity: 0 }}`, sehingga React
 * mengirim 36 elemen dengan `style="opacity:0"` di dalam HTML. Pada koneksi
 * lambat bundel JavaScript butuh beberapa detik untuk hidup; selama itu
 * halaman tampak KOSONG — bukan lambat, tetapi seperti rusak. Karena itu:
 *
 *   - animasi dipindahkan ke CSS (lihat `.masuk` di globals.css) dan hanya
 *     digerakkan oleh kelas `html.js-hidup` yang dipasang setelah React siap;
 *   - tanpa JavaScript, atau sebelum React hidup, konten tetap terlihat penuh;
 *   - `prefers-reduced-motion` dihormati sepenuhnya oleh CSS.
 *
 * Komponen ini kini hanya pembungkus semantik; tidak ada state yang membuat
 * isinya tak terlihat.
 */

import type { ReactNode } from "react";

interface RevealProps {
  children: ReactNode;
  /** Jeda dalam milidetik, diterjemahkan menjadi variabel CSS. */
  delay?: number;
  className?: string;
  as?: "div" | "section" | "li" | "header";
}

export function Reveal({ children, delay = 0, className, as = "div" }: RevealProps) {
  const Component = as;
  return (
    <Component
      className={className ? `masuk ${className}` : "masuk"}
      style={delay ? ({ "--masuk-delay": `${delay}s` } as React.CSSProperties) : undefined}
    >
      {children}
    </Component>
  );
}

interface StaggerProps {
  children: ReactNode;
  className?: string;
  /** Jeda antar anak dalam milidetik. */
  stagger?: number;
}

export function Stagger({ children, className, stagger = 90 }: StaggerProps) {
  return (
    <div
      className={className ? `masuk-anak ${className}` : "masuk-anak"}
      style={{ "--masuk-jeda": `${stagger}ms` } as React.CSSProperties}
    >
      {children}
    </div>
  );
}

export function StaggerItem({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={className ? `masuk ${className}` : "masuk"}>{children}</div>;
}
