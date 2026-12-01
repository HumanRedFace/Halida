/**
 * Presentasi — panel Tentang (satu layar, tanpa gulir panjang).
 *
 * Kenapa dipisah dari MetricsPanel?
 *   Metrik adalah klaim tentang performa model, sementara Tentang adalah klaim
 *   tentang batas tanggung jawab sistem. Menyatukannya membuat pembaca sulit
 *   membedakan "seberapa akurat" dari "sampai mana boleh dipakai".
 */

"use client";

import { Reveal } from "@/presentation/components/reveal";
import type { ServiceHealth } from "@/domain/models";

interface AboutPanelProps {
  readonly health: ServiceHealth | null;
}

const BATAS = [
  {
    label: "Bukan pemberi nasihat hukum",
    body: "Sistem memandu langkah awal dan menjelaskan prosedur. Keputusan dan strategi hukum tetap milik advokat atau petugas Posbakum.",
  },
  {
    label: "Jawaban berasal dari kurasi manual",
    body: "Seluruh jawaban ditulis dan dirujuk ke peraturan oleh penyusun basis pengetahuan. Model hanya memilih topik, tidak mengarang jawaban.",
  },
  {
    label: "Setiap topik punya rujukan peraturan",
    body: "Di luar topik itu sistem akan menolak menjawab dan menyarankan topik terdekat, bukan menebak.",
  },
] as const;

export function AboutPanel({ health }: AboutPanelProps) {
  return (
    <section className="px-5 py-10 sm:px-8">
      <div className="mx-auto w-full max-w-6xl">
        <Reveal>
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-gold-400/80">
            Tentang sistem
          </p>
          <h2 className="judul-patah mt-2.5 max-w-3xl text-[1.6rem] font-semibold leading-tight tracking-tight text-text-primary sm:text-2xl lg:text-3xl">
            Pendampingan awal, bukan pengganti pendamping hukum
          </h2>
          <p className="mt-3 max-w-3xl text-[13.5px] leading-relaxed text-text-secondary">
            SIPERDATA menjawab pertanyaan prosedural yang paling sering ditanyakan masyarakat
            sebelum datang ke pengadilan. Ia menyaring kebingungan awal supaya waktu petugas
            layanan dan waktu masyarakat tidak habis untuk pertanyaan yang sama berulang kali.
          </p>
        </Reveal>

        <div className="mt-7 grid gap-3.5 md:grid-cols-3">
          {BATAS.map((item, index) => (
            <Reveal key={item.label} delay={0.04 * index}>
              <article className="surface-panel h-full p-5">
                <h3 className="text-[13px] font-semibold text-text-primary">{item.label}</h3>
                <p className="mt-2 text-[12.5px] leading-relaxed text-text-secondary">
                  {item.body}
                </p>
              </article>
            </Reveal>
          ))}
        </div>

        <Reveal delay={0.14}>
          <dl className="mt-4 grid grid-cols-2 gap-3 rounded-xl border border-line-subtle bg-surface-1/40 p-4 sm:grid-cols-4">
            {[
              { label: "Topik aktif", value: String(health?.intents ?? 0) },
              { label: "Basis jawaban", value: "Kurasi manual" },
              { label: "Metode", value: "TF-IDF + Random Forest" },
              { label: "Sifat", value: "Pendampingan awal" },
            ].map((row) => (
              <div key={row.label}>
                <dt className="text-[10.5px] uppercase tracking-wider text-text-tertiary">
                  {row.label}
                </dt>
                <dd className="mt-1 text-[12.5px] font-medium text-text-primary/95">
                  {row.value}
                </dd>
              </div>
            ))}
          </dl>
        </Reveal>
      </div>
    </section>
  );
}
