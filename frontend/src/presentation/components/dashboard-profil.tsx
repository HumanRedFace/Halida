/**
 * Presentasi — biodata & lingkup tugas pengadilan (bagian kedua Dashboard).
 *
 * KENAPA TIGA KOLOM, BUKAN SATU KOLOM PANJANG
 *   Teks profil ini tiga paragraf. Bila ditumpuk lurus selebar panel, barisnya
 *   mencapai ~120 karakter dan mata kehilangan tempat saat berpindah baris.
 *   Kolom kiri memuat narasi (dibatasi ~66 karakter per baris), kolom kanan
 *   memuat fakta ringkas yang dipindai, bukan dibaca.
 *
 * KENAPA RINCIAN LINGKUP DITULIS SEBAGAI DAFTAR
 *   Pertanyaan warga berbentuk "apakah urusan saya masuk di sini?". Daftar
 *   pendek menjawab lebih cepat daripada kalimat yang menyambung ketiganya.
 */

"use client";

import { PROFIL, LINGKUP_INTRO, LINGKUP_TUGAS, type LingkupTugas } from "@/domain/profil-pengadilan";
import { Reveal } from "@/presentation/components/reveal";

const IKON_LINGKUP: Record<LingkupTugas["kode"], React.ReactNode> = {
  perdata: (
    <svg viewBox="0 0 24 24" className="h-4.5 w-4.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M12 3v16M7 21h10M5 8h14M5 8l-2.5 5h5L5 8Zm14 0-2.5 5h5L19 8Z" />
    </svg>
  ),
  pidana: (
    <svg viewBox="0 0 24 24" className="h-4.5 w-4.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M12 3 4.5 6v5.5c0 4.4 3.1 8.3 7.5 9.5 4.4-1.2 7.5-5.1 7.5-9.5V6L12 3Z" />
      <path d="m9 12 2 2 4-4" />
    </svg>
  ),
  layanan: (
    <svg viewBox="0 0 24 24" className="h-4.5 w-4.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M3 9.5 12 4l9 5.5M5 10v8h14v-8M9.5 18v-5h5v5" />
    </svg>
  ),
};

/** Satu butir fakta ringkas di kolom kanan. */
function Fakta({ label, nilai }: { readonly label: string; readonly nilai: string }) {
  return (
    <div className="border-l border-line-subtle pl-3">
      <dt className="font-mono text-[9.5px] uppercase tracking-[0.16em] text-text-tertiary">
        {label}
      </dt>
      <dd className="mt-0.5 text-[12.5px] font-medium leading-snug text-text-primary/95">
        {nilai}
      </dd>
    </div>
  );
}

export function DashboardProfil() {
  return (
    <section aria-labelledby="judul-profil" className="relative">
      <div className="grid gap-4 lg:grid-cols-[1.45fr_1fr]">
        {/* ---------- Narasi ---------- */}
        <Reveal>
          <article className="surface-panel h-full p-5 sm:p-6">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.22em] text-gold-400/85">
              Biodata instansi
            </p>
            <h2
              id="judul-profil"
              className="judul-patah mt-2.5 text-[1.25rem] font-semibold leading-tight tracking-tight text-text-primary sm:text-[1.45rem]"
            >
              Pengadilan Negeri Balikpapan Kelas 1A
            </h2>

            <div className="mt-3.5 max-w-[66ch] space-y-3 text-[12.5px] leading-relaxed text-text-secondary sm:text-[13px]">
              <p>{PROFIL.ringkas}</p>
              <p>{PROFIL.peran}</p>
              <p className="border-l-2 border-gold-400/45 pl-3 text-text-primary/90">
                {PROFIL.kedudukan}
              </p>
            </div>
          </article>
        </Reveal>

        {/* ---------- Fakta ringkas ---------- */}
        <Reveal delay={0.08}>
          <aside className="surface-raised h-full p-5 sm:p-6">
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.22em] text-gold-400/85">
              Ringkasan
            </p>
            <dl className="mt-3.5 space-y-3">
              <Fakta label="Kelas" nilai="1A" />
              <Fakta label="Lingkungan" nilai="Peradilan Umum" />
              <Fakta label="Wilayah hukum" nilai="Kota Balikpapan, Kalimantan Timur" />
              <Fakta label="Zona waktu" nilai="WITA (UTC+8)" />
              <Fakta label="Induk" nilai={PROFIL.yurisdiksi} />
            </dl>
          </aside>
        </Reveal>
      </div>

      {/* ---------- Lingkup tugas ---------- */}
      <Reveal delay={0.12}>
        <div className="mt-7">
          <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
            <h3 className="judul-patah text-[1.05rem] font-semibold tracking-tight text-text-primary sm:text-[1.15rem]">
              Lingkup tugas &amp; kewenangan
            </h3>
            <span className="hairline hidden w-32 lg:block" />
          </div>
          <p className="mt-1.5 max-w-2xl text-[12.5px] leading-relaxed text-text-secondary">
            {LINGKUP_INTRO}
          </p>

          <div className="mt-4 grid gap-3 md:grid-cols-3">
            {LINGKUP_TUGAS.map((butir) => (
              <article
                key={butir.kode}
                className="card-hover group relative h-full overflow-hidden rounded-[var(--radius-card)] border border-line-subtle bg-surface-2/55 p-5"
              >
                <span className="pointer-events-none absolute -right-6 -top-7 font-serif text-[5rem] font-bold leading-none text-brand-300/8 transition-colors duration-500 group-hover:text-gold-400/12">
                  {butir.kode === "perdata" ? "01" : butir.kode === "pidana" ? "02" : "03"}
                </span>
                <span className="relative grid h-9 w-9 place-items-center rounded-lg border border-gold-400/30 bg-gold-400/10 text-gold-300">
                  {IKON_LINGKUP[butir.kode]}
                </span>
                <h4 className="relative mt-3 text-[13.5px] font-semibold text-text-primary">
                  {butir.judul}
                </h4>
                <p className="relative mt-1.5 text-[12px] leading-relaxed text-text-secondary">
                  {butir.isi}
                </p>
                <ul className="relative mt-3 space-y-1.5 border-t border-line-subtle pt-3">
                  {butir.rincian.map((baris) => (
                    <li key={baris} className="flex items-start gap-1.5 text-[11.5px] leading-snug text-text-tertiary">
                      <span aria-hidden className="mt-[0.45rem] block h-1 w-1 shrink-0 rounded-full bg-gold-400/70" />
                      {baris}
                    </li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
        </div>
      </Reveal>
    </section>
  );
}
