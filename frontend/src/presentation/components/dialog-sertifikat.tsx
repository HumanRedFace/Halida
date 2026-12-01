/**
 * Presentasi — dialog pratinjau dokumen ukuran penuh.
 *
 * KENAPA MEMAKAI PORTAL KE <body>
 *   Dialog ini dulu ditulis langsung di dalam `<section>` galeri. Akibatnya
 *   `position: fixed`-nya tetap terkurung oleh leluhur yang punya `transform`,
 *   `filter`, atau `will-change` — dan setiap kartu galeri dibungkus animasi
 *   `Reveal` yang memakai `transform`. Itulah sebabnya dialog bisa tergulir
 *   bersama halaman dan menabrak header: koordinat "fixed"-nya dihitung
 *   terhadap kartu, bukan terhadap layar. Portal memindahkan dialog ke luar
 *   pohon itu, sehingga `fixed` benar-benar berarti layar.
 *
 * KENAPA GULIR HALAMAN DIKUNCI SAAT TERBUKA
 *   Dengan portal pun, roda tetikus di atas latar gelap akan menggulir panel di
 *   belakangnya. Selama dialog terbuka, halaman di belakang harus diam: itu
 *   yang membedakan dialog dari sekadar lapisan yang mengambang.
 *
 * KENAPA GAMBAR DIBATASI `max-h`, BUKAN DIBERI LEBAR PENUH
 *   Piagam ini ada yang tegak (674×1022). Bila lebarnya dipaksa penuh, tingginya
 *   melewati tinggi layar dan kepala serta kaki dokumen terpotong. Batas tinggi
 *   pada gambar (bukan pada wadahnya) membuat dokumen SELALU utuh terlihat,
 *   berapa pun rasionya — dan itu yang diminta: "tampilan card terlihat lebih
 *   besar, tapi jangan sampai tertutup atas dan bawahnya".
 */

"use client";

import Image from "next/image";
import { useCallback, useEffect, useRef } from "react";
import { createPortal } from "react-dom";

import type { Sertifikat } from "@/domain/profil-pengadilan";

interface DialogSertifikatProps {
  readonly dokumen: Sertifikat;
  readonly indeks: number;
  readonly total: number;
  readonly onTutup: () => void;
  readonly onGeser: (arah: 1 | -1) => void;
}

/** Tombol bundar untuk kontrol dialog — satu bentuk, dua pemakaian. */
function TombolBundar({
  label,
  onClick,
  children,
}: {
  readonly label: string;
  readonly onClick: () => void;
  readonly children: React.ReactNode;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      aria-label={label}
      className="grid h-11 w-11 shrink-0 place-items-center rounded-full border border-line-strong bg-surface-1/80 text-text-secondary transition-colors hover:bg-surface-3/70 hover:text-text-primary"
    >
      {children}
    </button>
  );
}

export function DialogSertifikat({
  dokumen,
  indeks,
  total,
  onTutup,
  onGeser,
}: DialogSertifikatProps) {
  const panelRef = useRef<HTMLDivElement>(null);

  /** Fokus berpindah ke panel saat dibuka, agar Escape dan Tab bekerja. */
  useEffect(() => {
    panelRef.current?.focus();
  }, []);

  /**
   * Kunci gulir halaman selama dialog terbuka.
   *
   * `overflow: hidden` pada <html> saja tidak cukup: sebagian peramban tetap
   * menggulir elemen di belakangnya. Karena itu posisi gulir dipertahankan dan
   * `position: fixed` dipakai pada body, lalu dikembalikan tepat seperti semula
   * saat ditutup — tanpa langkah pemulihan, halaman melompat ke atas.
   */
  useEffect(() => {
    const html = document.documentElement;
    const { body } = document;
    const gulirSebelum = globalThis.scrollY;
    const gayaHtml = html.style.overflow;
    const gayaBody = body.style.overflow;

    html.style.overflow = "hidden";
    body.style.overflow = "hidden";

    return () => {
      html.style.overflow = gayaHtml;
      body.style.overflow = gayaBody;
      globalThis.scrollTo(0, gulirSebelum);
    };
  }, []);

  const saatTombol = useCallback(
    (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onTutup();
      } else if (event.key === "ArrowRight") {
        event.preventDefault();
        onGeser(1);
      } else if (event.key === "ArrowLeft") {
        event.preventDefault();
        onGeser(-1);
      }
    },
    [onTutup, onGeser],
  );

  useEffect(() => {
    document.addEventListener("keydown", saatTombol);
    return () => document.removeEventListener("keydown", saatTombol);
  }, [saatTombol]);

  // Dirender ke <body> supaya `fixed` tidak terkurung leluhur ber-transform.
  if (typeof document === "undefined") return null;

  return createPortal(
    <div
      role="dialog"
      aria-modal="true"
      aria-label={`${dokumen.judul}, ${dokumen.penerbit}, ${dokumen.tahun}`}
      className="fixed inset-0 z-[100] flex items-center justify-center bg-scrim p-2 backdrop-blur-md sm:p-4"
      onClick={(event) => {
        if (event.target === event.currentTarget) onTutup();
      }}
    >
      {/* Panel setinggi layar yang bisa menyusut: `max-h` + flex kolom membuat
          kepala dan kaki selalu terlihat, dan hanya badannya yang bergulir. */}
      <div
        ref={panelRef}
        tabIndex={-1}
        className="surface-raised relative flex max-h-[calc(100dvh-1rem)] w-full max-w-5xl flex-col overflow-hidden outline-none sm:max-h-[calc(100dvh-2rem)]"
      >
        <div className="flex shrink-0 items-start justify-between gap-3 border-b border-line-subtle px-4 py-2.5 sm:px-5 sm:py-3">
          <div className="min-w-0">
            <p className="truncate text-[12.5px] font-semibold text-text-primary">{dokumen.judul}</p>
            <p className="truncate text-[11px] text-text-tertiary">
              {dokumen.penerbit} · {dokumen.tahun}
            </p>
          </div>
          <TombolBundar label="Tutup pratinjau" onClick={onTutup}>
            <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" aria-hidden>
              <path d="M6 6l12 12M18 6 6 18" />
            </svg>
          </TombolBundar>
        </div>

        {/* Badan: gambar dibatasi TINGGI, bukan lebar, sehingga dokumen tegak
            maupun melebar sama-sama utuh terkandung. `object-contain` menjaga
            rasio aslinya. */}
        <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain bg-surface-base/60 p-2 sm:p-4">
          <Image
            src={`/sertifikasi/${dokumen.berkas}.webp`}
            alt={`${dokumen.judul} — ${dokumen.penerbit} (${dokumen.tahun})`}
            width={dokumen.lebar}
            height={dokumen.tinggi}
            sizes="(max-width: 1024px) 98vw, 1000px"
            className="mx-auto block h-auto max-h-[calc(100dvh-11rem)] w-auto max-w-full rounded-lg object-contain"
            priority
          />
          <p className="mx-auto mt-2 max-w-3xl text-[12px] leading-relaxed text-text-secondary">
            {dokumen.ringkas}
          </p>
        </div>

        <div className="flex shrink-0 items-center justify-between gap-3 border-t border-line-subtle px-4 py-2 sm:px-5">
          <div className="flex gap-2">
            <TombolBundar label="Dokumen sebelumnya" onClick={() => onGeser(-1)}>
              <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <path d="M14 6l-6 6 6 6" />
              </svg>
            </TombolBundar>
            <TombolBundar label="Dokumen berikutnya" onClick={() => onGeser(1)}>
              <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <path d="M10 6l6 6-6 6" />
              </svg>
            </TombolBundar>
          </div>
          <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-text-tertiary">
            {indeks + 1} / {total}
          </p>
        </div>
      </div>
    </div>,
    document.body,
  );
}
