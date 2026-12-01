/**
 * Presentasi — penjelasan cara kerja sistem dalam bahasa awam.
 */

"use client";

import { Reveal, Stagger, StaggerItem } from "@/presentation/components/reveal";

const STEPS = [
  {
    step: "01",
    title: "Pertanyaan diterima",
    body: "Anda menulis pertanyaan dengan bahasa sehari-hari. Sistem tidak menuntut istilah hukum yang rumit.",
    detail: "Normalisasi teks: singkatan dan ragam lisan dipetakan ke bentuk baku, lalu salah ketik ringan dikoreksi dengan jarak Damerau-Levenshtein maksimal satu suntingan.",
  },
  {
    step: "02",
    title: "Teks diubah menjadi vektor",
    body: "Setiap kata penting diberi bobot menggunakan TF-IDF, sehingga kata yang jarang namun khas — seperti “prodeo” atau “verstek” — lebih menentukan.",
    detail: "Dua lapis TF-IDF: n-gram kata 1–2 untuk makna, dan n-gram karakter 2–5 untuk menangkap salah ketik dan singkatan.",
  },
  {
    step: "03",
    title: "Random Forest memilih topik",
    body: "Ratusan pohon keputusan memberi suara, lalu probabilitas tiap topik dihitung. Topik dengan suara terbanyak dipilih.",
    detail: "500 estimator, kriteria Gini, max_features log2 — dipilih lewat 5-fold cross-validation pada data latih.",
  },
  {
    step: "04",
    title: "Jawaban disajikan dengan rujukan",
    body: "Jawaban diambil dari basis pengetahuan yang dikurasi manusia, bukan hasil karangan model, lengkap dengan rujukan peraturannya.",
    detail: "Kebijakan ambang keyakinan: tinggi ≥ 65% jawab langsung, sedang ≥ 35% tambah saran topik, rendah → alihkan ke bantuan manusia.",
  },
] as const;

export function HowItWorks() {
  return (
    <section className="relative px-5 pb-2 pt-6 sm:px-8 sm:pt-8">
      <div className="mx-auto w-full max-w-6xl">
        <Reveal>
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-gold-400/80">
            Cara kerja
          </p>
          <h2 className="judul-patah mt-2.5 max-w-2xl text-[1.75rem] font-semibold leading-tight tracking-tight text-text-primary sm:text-3xl lg:text-4xl">
            Dari kalimat sehari-hari menjadi jawaban yang dapat dipertanggungjawabkan
          </h2>
        </Reveal>

        <Stagger className="mt-11 grid gap-4 md:grid-cols-2">
          {STEPS.map((item) => (
            <StaggerItem key={item.step} className="h-full">
              <article className="card-hover group relative h-full overflow-hidden rounded-[var(--radius-card)] border border-line-subtle bg-surface-2/50 p-6">
                <span className="pointer-events-none absolute -right-2 -top-5 font-serif text-[5.5rem] font-bold leading-none text-brand-300/8 transition-colors duration-500 group-hover:text-brand-300/14">
                  {item.step}
                </span>
                <h3 className="relative text-[15px] font-semibold text-text-primary">{item.title}</h3>
                <p className="relative mt-2.5 text-[13px] leading-relaxed text-text-secondary">
                  {item.body}
                </p>
                <p className="relative mt-4 border-t border-line-subtle pt-3 font-mono text-[11px] leading-relaxed text-text-tertiary">
                  {item.detail}
                </p>
              </article>
            </StaggerItem>
          ))}
        </Stagger>
      </div>
    </section>
  );
}
