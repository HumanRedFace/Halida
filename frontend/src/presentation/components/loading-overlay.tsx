/**
 * Presentasi — layar tunggu saat koneksi lambat.
 *
 * Bukan sekadar animasi: komponen ini menyatakan apa yang sedang terjadi dan
 * memberi jalan keluar bila koneksi gagal. Tiga keadaan dibedakan dengan jujur:
 *   connecting — permintaan sedang berjalan; tampil setelah jeda, bukan seketika,
 *                agar koneksi cepat tidak dihiasi layar tunggu yang tidak perlu
 *   slow       — melewati ambang lambat; muncul penjelasan dan opsi coba lagi
 *   failed     — permintaan gagal; muncul pesan galat dan tombol coba lagi
 */

"use client";

import { AnimatePresence, motion, useReducedMotion } from "motion/react";

export type WaitPhase = "idle" | "connecting" | "slow" | "failed";

interface LoadingOverlayProps {
  readonly phase: WaitPhase;
  readonly message?: string | null;
  readonly onRetry?: () => void;
}

const EASE = [0.22, 1, 0.36, 1] as const;

const COPY: Record<Exclude<WaitPhase, "idle">, { title: string; hint: string }> = {
  connecting: {
    title: "Menghubungkan ke layanan",
    hint: "Mencocokkan pertanyaan Anda dengan basis pengetahuan peradilan.",
  },
  slow: {
    title: "Koneksi sedang lambat",
    hint: "Layanan masih memproses. Anda dapat menunggu atau mencoba lagi.",
  },
  failed: {
    title: "Koneksi gagal",
    hint: "Tidak dapat menghubungi layanan FAQ. Periksa koneksi internet Anda, lalu coba lagi.",
  },
};

export function LoadingOverlay({ phase, message, onRetry }: LoadingOverlayProps) {
  const reduced = useReducedMotion();
  const visible = phase !== "idle";
  const copy = visible ? COPY[phase] : null;

  return (
    <AnimatePresence>
      {visible && copy && (
        <motion.div
          key="loading-overlay"
          role="status"
          aria-live="polite"
          initial={reduced ? { opacity: 0 } : { opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.3, ease: EASE }}
          className="fixed inset-0 z-[60] grid place-items-center bg-scrim px-5 backdrop-blur-md"
        >
          <motion.div
            initial={reduced ? false : { opacity: 0, y: 18, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={reduced ? undefined : { opacity: 0, y: 10, scale: 0.98 }}
            transition={{ duration: 0.44, ease: EASE }}
            className="surface-panel w-full max-w-sm px-7 py-8 text-center"
          >
            <div className="relative mx-auto grid h-20 w-20 place-items-center">
              <OrbitMark failed={phase === "failed"} />
            </div>

            <p className="mt-6 text-[15px] font-semibold text-text-primary">
              {copy.title}
            </p>
            <p className="mt-2 text-[12.5px] leading-relaxed text-text-secondary">
              {/* Pesan dari lapisan HTTP dipakai bila ada, sebab lebih spesifik;
                  jika kosong, keterangan bawaan di atas yang tampil. */}
              {message ?? copy.hint}
            </p>

            {/* Tiga titik berjalan: tanda proses masih hidup, bukan macet. */}
            {phase !== "failed" && (
              <div className="mt-5 flex items-center justify-center gap-1.5">
                <span className="typing-dot h-1.5 w-1.5 rounded-full bg-gold-400" />
                <span className="typing-dot h-1.5 w-1.5 rounded-full bg-gold-400" />
                <span className="typing-dot h-1.5 w-1.5 rounded-full bg-gold-400" />
              </div>
            )}

            <AnimatePresence>
              {(phase === "slow" || phase === "failed") && onRetry && (
                <motion.button
                  type="button"
                  onClick={onRetry}
                  initial={reduced ? false : { opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: "auto" }}
                  exit={{ opacity: 0, height: 0 }}
                  transition={{ duration: 0.32, ease: EASE }}
                  className="mt-6 inline-flex min-h-11 w-full items-center justify-center gap-2 overflow-hidden rounded-full border border-gold-400/45 bg-gold-400/12 px-5 text-[13px] font-semibold text-gold-300 transition-colors duration-300 hover:bg-gold-400/20"
                >
                  Coba lagi
                </motion.button>
              )}
            </AnimatePresence>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

/** Cincin berputar + inti yang bernadi; berhenti menjadi tanda seru saat gagal. */
function OrbitMark({ failed }: { failed: boolean }) {
  const reduced = useReducedMotion();

  return (
    <>
      {!failed && (
        <>
          <motion.span
            className="absolute inset-0 rounded-full border border-line-strong"
            animate={reduced ? undefined : { rotate: 360 }}
            transition={{ duration: 2.4, repeat: Infinity, ease: "linear" }}
            style={{ borderTopColor: "var(--color-gold-400)", borderRightColor: "transparent" }}
          />
          <motion.span
            className="absolute inset-2.5 rounded-full border border-mint-400/30"
            animate={reduced ? undefined : { rotate: -360 }}
            transition={{ duration: 3.4, repeat: Infinity, ease: "linear" }}
            style={{ borderBottomColor: "var(--color-mint-400)", borderLeftColor: "transparent" }}
          />
        </>
      )}
      <motion.span
        className={`grid h-9 w-9 place-items-center rounded-full text-[13px] font-bold ${
          failed ? "bg-amber-400/20 text-amber-400" : "bg-brand-500/18 text-brand-300"
        }`}
        animate={
          reduced || failed ? undefined : { scale: [1, 1.08, 1], opacity: [0.85, 1, 0.85] }
        }
        transition={{ duration: 1.9, repeat: Infinity, ease: "easeInOut" }}
      >
        {failed ? "!" : "SP"}
      </motion.span>
    </>
  );
}
