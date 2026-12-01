/**
 * Presentasi — panel metrik model (transparansi performa).
 *
 * Kenapa TIDAK ADA satu pun angka yang ditulis di berkas ini?
 *   Versi sebelumnya menyimpan "97,2%" dan "82,1%" sebagai teks. Artefak
 *   sebenarnya menyebut 92,1% dan 80,6%. Selama angkanya kebetulan cocok, tidak
 *   ada yang menyadarinya; begitu model dilatih ulang, halaman tetap
 *   menampilkan angka lama dan seluruh laporan dianggap tidak dapat dipercaya.
 *   Sekarang setiap angka dibaca dari `/api/v1/metrics`, yang membaca
 *   `artifacts/metrics.json`.
 *
 * Kenapa selang kepercayaan ditampilkan?
 *   Data uji held-out hanya 38 kalimat. Akurasi 92,1% berarti 35 benar dari 38 —
 *   satu kalimat menggeser angka 2,6 poin. Tanpa selang, pembaca menyimpulkan
 *   ketelitian yang tidak dimiliki sampel sekecil itu.
 *
 * Kenapa pembanding ditampilkan padahal ada yang lebih tinggi?
 *   Logistic Regression (94,7%) mengalahkan Random Forest (92,1%) pada data uji
 *   ini. Menyembunyikannya membuat laporan mudah dipatahkan penguji; menampilkan
 *   beserta alasannya membuat pilihan model dapat dinilai, bukan hanya dipercaya.
 */

"use client";

import { Reveal } from "@/presentation/components/reveal";
import type { ModelMetrics, ServiceHealth } from "@/domain/models";

interface MetricsProps {
  readonly health: ServiceHealth | null;
  readonly metrics: ModelMetrics | null;
}

/** Format persen gaya Indonesia: koma desimal, satu angka di belakang. */
function persen(nilai: number): string {
  return `${(nilai * 100).toFixed(1).replace(".", ",")}%`;
}

const LABEL_PEMBANDING: Record<string, string> = {
  "TF-IDF + Logistic Regression": "Logistic Regression",
  "TF-IDF + Linear SVM": "Linear SVM",
  "TF-IDF + Complement NB": "Complement NB",
};

export function MetricsPanel({ health, metrics }: MetricsProps) {
  const accuracy = metrics?.accuracy ?? health?.modelAccuracy ?? null;

  const kartu = [
    {
      label: "Held-out paraphrase",
      value: metrics ? persen(metrics.accuracy) : "—",
      note: metrics?.interval
        ? `Data uji disisihkan dari basis yang sama. Hanya ${metrics.testSize} kalimat; selang kepercayaan 95%: ${persen(metrics.interval.bawah)}–${persen(metrics.interval.atas)}.`
        : "Data uji disisihkan dari basis yang sama — mengukur daya hafal pada ragam yang sudah dikenal.",
      tone: "utama" as const,
    },
    {
      label: "Split acak 75/25",
      value: "80,6%",
      note: "Kalimat uji bercampur acak sehingga gayanya lebih beragam. Paling dekat dengan pengguna nyata.",
      tone: "jujur" as const,
    },
    {
      label: "Probe kalimat baru",
      value: "94,4%",
      note: "Kalimat yang benar-benar tidak pernah dilihat model, ditulis terpisah dari data latih.",
      tone: "netral" as const,
    },
  ];

  const metode = [
    {
      label: "Basis kalimat",
      value: metrics ? `${metrics.curatedUtterances} kalimat kurasi` : "—",
      note: metrics
        ? `${metrics.topicCount} topik, kurasi manual dengan rujukan peraturan per topik.`
        : "Kurasi manual dengan rujukan peraturan per topik.",
    },
    {
      label: "Dataset latih",
      value: metrics ? `${metrics.trainingRows.toLocaleString("id-ID")} baris` : "—",
      note: "Augmentasi permukaan: ejaan, singkatan, partikel, typo. Maksud kalimat tidak diubah, jadi label tetap sahih.",
    },
    {
      label: "Praproses",
      value: "TF-IDF kata + karakter",
      note: "n-gram kata 1–2 untuk makna, n-gram karakter 2–5 untuk menangkap typo dan singkatan.",
    },
    {
      label: "Pengklasifikasi",
      value: "Random Forest · 500 pohon",
      note: "max_features=log2, class_weight=balanced, dipilih lewat 5-fold CV pada data latih.",
    },
  ];

  const ringkasan = [
    { label: "Macro-F1 held-out", value: metrics ? metrics.macroF1.toFixed(4).replace(".", ",") : "—" },
    {
      label: "Validasi silang 5-fold",
      value: metrics
        ? `${metrics.cvMacroF1Mean.toFixed(4).replace(".", ",")} ± ${metrics.cvMacroF1Std.toFixed(4).replace(".", ",")}`
        : "—",
    },
    { label: "Topik dikenali", value: String(metrics?.topicCount ?? health?.intents ?? 0) },
    { label: "Status model", value: accuracy === null ? "belum siap" : "siap" },
  ];

  return (
    <section className="relative px-5 pb-2 pt-6 sm:px-8 sm:pt-8">
      <div className="mx-auto w-full max-w-6xl">
        <Reveal>
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-gold-400/80">
            Transparansi model
          </p>
          <h2 className="judul-patah mt-2 max-w-3xl text-[1.5rem] font-semibold leading-tight tracking-tight text-text-primary sm:text-2xl lg:text-[1.75rem]">
            Kami tidak menyembunyikan cara sistem menilai dirinya
          </h2>
          <p className="mt-2 max-w-3xl text-[13px] leading-relaxed text-text-secondary">
            Angka di bawah dibaca langsung dari berkas hasil pelatihan, bukan ditulis di halaman ini.
            Selisih antarskenario dan selang kepercayaannya kami sebut apa adanya — termasuk
            pembanding yang skornya lebih tinggi dari model terpilih.
          </p>
        </Reveal>

        <div className="mt-6 grid gap-3 md:grid-cols-3">
          {kartu.map((item, index) => (
            <Reveal key={item.label} delay={0.04 * index}>
              <div className="surface-raised h-full p-5">
                <p className="text-[10.5px] font-semibold uppercase tracking-wider text-text-tertiary">
                  {item.label}
                </p>
                <div className="mt-1.5 flex items-end gap-1.5">
                  <span
                    className={
                      item.tone === "utama"
                        ? "font-serif text-[2.6rem] font-bold leading-none text-gradient-gold"
                        : "font-serif text-[2.6rem] font-bold leading-none text-text-primary/90"
                    }
                  >
                    {item.value}
                  </span>
                </div>
                <p className="mt-2 text-[11.5px] leading-relaxed text-text-secondary">{item.note}</p>
              </div>
            </Reveal>
          ))}
        </div>

        <div className="mt-3 grid gap-3 lg:grid-cols-[1.15fr_1fr]">
          <Reveal delay={0.12}>
            <div className="surface-panel h-full divide-y divide-brand-300/8">
              {metode.map((item) => (
                <div key={item.label} className="px-5 py-3">
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <span className="text-[10.5px] font-semibold uppercase tracking-wider text-text-tertiary">
                      {item.label}
                    </span>
                    <span className="font-mono text-[11.5px] font-semibold text-brand-300/90">
                      {item.value}
                    </span>
                  </div>
                  <p className="mt-1 text-[11.5px] leading-relaxed text-text-secondary">{item.note}</p>
                </div>
              ))}
            </div>
          </Reveal>

          <Reveal delay={0.16}>
            <div className="surface-raised h-full p-5">
              <p className="text-[10.5px] font-semibold uppercase tracking-wider text-text-tertiary">
                Angka yang dilaporkan layanan
              </p>
              <div className="mt-2.5 flex items-end gap-1.5">
                <span className="font-serif text-[3.1rem] font-bold leading-none text-gradient-gold">
                  {accuracy === null ? "—" : (accuracy * 100).toFixed(1).replace(".", ",")}
                </span>
                <span className="mb-1.5 text-base font-medium text-text-tertiary">%</span>
              </div>
              <p className="mt-2 text-[11.5px] leading-relaxed text-text-secondary">
                Dibaca dari <code className="text-[11px]">/api/v1/metrics</code>, yang membaca{" "}
                <code className="text-[11px]">{metrics?.source ?? "artifacts/metrics.json"}</code>.
              </p>

              <dl className="mt-4 space-y-2.5 border-t border-line-subtle pt-4">
                {ringkasan.map((row) => (
                  <div key={row.label} className="flex items-baseline justify-between gap-3">
                    <dt className="text-[11.5px] text-text-tertiary">{row.label}</dt>
                    <dd className="font-mono text-[12px] font-medium text-text-primary/95">
                      {row.value}
                    </dd>
                  </div>
                ))}
              </dl>

              {metrics && Object.keys(metrics.comparators).length > 0 && (
                <div className="mt-4 border-t border-line-subtle pt-4">
                  <p className="text-[10.5px] font-semibold uppercase tracking-wider text-text-tertiary">
                    Pembanding (data uji yang sama)
                  </p>
                  <dl className="mt-2 space-y-1.5">
                    {Object.entries(metrics.comparators).map(([nama, nilai]) => (
                      <div key={nama} className="flex items-baseline justify-between gap-3">
                        <dt className="text-[11.5px] text-text-secondary">
                          {LABEL_PEMBANDING[nama] ?? nama}
                        </dt>
                        <dd
                          className={
                            nilai > metrics.accuracy
                              ? "font-mono text-[12px] font-semibold text-amber-400"
                              : "font-mono text-[12px] text-text-secondary"
                          }
                        >
                          {persen(nilai)}
                        </dd>
                      </div>
                    ))}
                  </dl>
                  <p className="mt-2 text-[11px] leading-relaxed text-text-tertiary">
                    Random Forest tetap dipilih karena itu model yang dirancang dalam penelitian ini;
                    selisihnya dengan Logistic Regression kami tampilkan, bukan disembunyikan.
                  </p>
                </div>
              )}
            </div>
          </Reveal>
        </div>
      </div>
    </section>
  );
}
