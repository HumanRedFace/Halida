/**
 * Presentasi — indikator keyakinan model.
 * Menampilkan probabilitas secara transparan agar pengguna tidak
 * menerima jawaban berkeyakinan rendah seolah-olah pasti.
 */

"use client";

import { motion, useReducedMotion } from "motion/react";

import { bandLabel, confidencePercent, type Answer } from "@/domain/models";

const BAR_COLOR: Record<Answer["band"], string> = {
  high: "from-mint-400 to-mint-400/70",
  medium: "from-amber-400 to-amber-400/60",
  // `amber-400` dan `text-tertiary` adalah token yang BENAR-BENAR ada di tema.
  // Versi sebelumnya memakai `amber-300` dan `sand-200` yang tidak pernah
  // didefinisikan di globals.css, sehingga dua tingkat terendah meter ini
  // dirender TANPA gradien sama sekali — batangnya tidak terlihat.
  tentative: "from-amber-400 to-amber-400/50",
  low: "from-text-tertiary/45 to-text-tertiary/25",
};

export function ConfidenceMeter({ answer }: { answer: Answer }) {
  const reduced = useReducedMotion();
  const percent = confidencePercent(answer.confidence);

  if (answer.isFallback) return null;

  // Arshan kantor bukan hasil klasifikasi: "alamat kantor ini di Jalan
  // Sudirman" tidak punya probabilitas benar/salah seperti tebakan topik.
  // Menampilkan "Keyakinan tinggi · 100%" di atasnya akan menyesatkan — angka
  // itu menggambarkan kepastian data, bukan keyakinan model. Konsekuensinya
  // meter disembunyikan, sama seperti pada sapaan.
  if (answer.arahanKantor && answer.sourceFaqId === null) return null;

  return (
    <div className="mt-4">
      <div className="flex items-center justify-between">
        <span className="text-[10.5px] font-medium uppercase tracking-wider text-text-tertiary">
          {bandLabel(answer.band)}
        </span>
        <span className="font-mono text-[10.5px] text-text-tertiary">{percent}%</span>
      </div>
      <div className="mt-1.5 h-1 overflow-hidden rounded-full bg-surface-3/80">
        <motion.div
          className={`confidence-meter__fill h-full rounded-full bg-gradient-to-r ${BAR_COLOR[answer.band]}`}
          initial={reduced ? false : { width: 0 }}
          animate={{ width: `${percent}%` }}
          transition={{ duration: 0.9, ease: [0.22, 1, 0.36, 1], delay: 0.15 }}
        />
      </div>
    </div>
  );
}
