/**
 * Presentasi — katalog topik pendampingan.
 */

"use client";

import { Stagger, StaggerItem } from "@/presentation/components/reveal";
import type { TopicCatalog } from "@/domain/models";

interface TopicGridProps {
  readonly catalog: TopicCatalog | null;
  readonly loading: boolean;
  readonly onPick: (question: string) => void;
}

export function TopicGrid({ catalog, loading, onPick }: TopicGridProps) {
  return (
    <section className="relative px-5 pb-2 pt-6 sm:px-8 sm:pt-8">
      <div className="mx-auto w-full max-w-6xl">
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-gold-400/80">
              Basis pengetahuan
            </p>
            <h2 className="judul-patah mt-2.5 text-[1.75rem] font-semibold leading-tight tracking-tight text-text-primary sm:text-3xl lg:text-4xl">
              {catalog ? `${catalog.totalTopics} topik pendampingan` : "Topik pendampingan"}
            </h2>
            <p className="mt-3 max-w-xl text-[14px] leading-relaxed text-text-secondary">
              Setiap topik dikurasi manual dengan rujukan peraturan yang jelas. Klik topik untuk
              langsung mengajukan pertanyaannya.
            </p>
          </div>
          <div className="hairline hidden w-40 lg:block" />
        </div>

        {/* Panel ini harus muat satu layar: tinggi kartu dibatasi dan daftarnya
            digulir di dalam panel sendiri, bukan memanjangkan halaman. */}
        <Stagger className="topic-scroll mt-6 grid max-h-[calc(100dvh-15rem)] gap-3 overflow-y-auto pb-2 pr-1 sm:grid-cols-2 lg:grid-cols-3">
          {loading &&
            Array.from({ length: 6 }).map((_, index) => (
              <div
                key={`skeleton-${index}`}
                className="surface-panel shimmer h-[7.5rem] opacity-60"
              />
            ))}

          {!loading &&
            catalog?.topics.map((topic) => (
              <StaggerItem key={topic.intent}>
                <button
                  type="button"
                  onClick={() => onPick(topic.sampleQuestion)}
                  className="card-hover group h-full w-full rounded-[var(--radius-card)] border border-line-subtle bg-surface-2/50 p-5 text-left"
                >
                  <div className="flex items-start justify-between gap-3">
                    <span className="rounded-md bg-brand-500/12 px-2 py-0.5 font-mono text-[10px] tracking-wide text-brand-300/80">
                      {topic.intent}
                    </span>
                    <span className="text-[10px] text-text-tertiary">
                      {topic.questionCount} variasi
                    </span>
                  </div>
                  <h3 className="mt-3 text-[14px] font-semibold leading-snug text-text-primary">
                    {topic.topic}
                  </h3>
                  <p className="mt-2 line-clamp-2 text-[12px] leading-relaxed text-text-tertiary">
                    {topic.sampleQuestion}
                  </p>
                  <span className="mt-3 inline-flex items-center gap-1.5 text-[11px] font-medium text-gold-400/0 transition-colors duration-300 group-hover:text-gold-400">
                    Tanyakan ini
                    <svg
                      viewBox="0 0 16 16"
                      className="h-3 w-3 transition-transform duration-300 group-hover:translate-x-0.5"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="1.8"
                      aria-hidden="true"
                    >
                      <path d="M3 8h10M9 4l4 4-4 4" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  </span>
                </button>
              </StaggerItem>
            ))}
        </Stagger>
      </div>
    </section>
  );
}
