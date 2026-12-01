/**
 * Presentasi — panel percakapan FAQ.
 * Komponen ini hanya mengatur tampilan; seluruh I/O ada di lapisan application
 * (useFaqChat) dan infrastructure (api-client).
 */

"use client";

import { AnimatePresence, motion } from "motion/react";
import { useEffect, useRef, useState } from "react";

import type { ChatController } from "@/application/use-faq-chat";
import { SUGGESTED_QUESTIONS } from "@/domain/models";
import { cn } from "@/lib/id";
import {
  AssistantBubble,
  ThinkingBubble,
  UserBubble,
  hanyaSapaan,
  pertanyaanSebelum,
} from "@/presentation/components/chat-bubbles";

/**
 * Label kecil untuk balasan sosial.
 *
 * Sengaja BUKAN badge "Asisten" atau "AI": pengguna sudah tahu ini asisten, dan
 * label berulang di setiap gelembung membuat percakapan terasa seperti formulir.
 * Label di sini hanya penanda halus saat balasan bukan jawaban FAQ.
 */
export interface ChatPanelProps {
  readonly controller: ChatController;
}

export function ChatPanel({ controller }: ChatPanelProps) {
  const { messages, busy, error, ask, retry, reset, dismissError } = controller;
  const [draft, setDraft] = useState("");
  const scrollRef = useRef<HTMLDivElement>(null);
  // Balasan terakhir perlu dirujuk untuk menggulir ke AWAL jawaban, bukan ke
  // dasar percakapan. Tanpa ini, jawaban panjang selalu tampil terpotong di
  // bagian atasnya dan pembaca harus menggulir balik untuk mulai membaca.
  const balasanTerakhirRef = useRef<HTMLDivElement>(null);
  // Bukan panjang array yang dilacak: balasan asisten MENGGANTIKAN pesan
  // `pending` dengan id yang sama, sehingga `messages.length` tidak berubah.
  // Yang berubah adalah status pending -> selesai. Karena itu keadaan terakhir
  // disimpan sebagai (id, pending), bukan sekadar jumlah pesan.
  const keadaanTerakhir = useRef<{ id: string | null; pending: boolean }>({
    id: null,
    pending: false,
  });

  useEffect(() => {
    const node = scrollRef.current;
    if (!node) return;

    const terakhir = messages.at(-1);
    const sebelumnya = keadaanTerakhir.current;
    keadaanTerakhir.current = {
      id: terakhir?.id ?? null,
      pending: Boolean(terakhir?.pending),
    };

    const balasanBaru =
      terakhir?.role === "assistant" &&
      !terakhir.pending &&
      (sebelumnya.id !== terakhir.id || sebelumnya.pending);

    if (balasanBaru && balasanTerakhirRef.current) {
      // Gulirkan AWAL jawaban ke puncak area baca.
      //
      // KENAPA BUKAN scrollIntoView({ block: "start" })
      //   Sudah dicoba dan gagal: halaman ini punya dua konteks gulir (body dan
      //   panel percakapan), dan scrollIntoView memilih yang salah sehingga
      //   posisinya tetap mentok di dasar percakapan — persis masalah yang
      //   hendak diperbaiki. Selisih bounding box dihitung sendiri terhadap
      //   kontainer gulir, jadi hasilnya tidak bergantung pada tebakan peramban.
      const kartu = balasanTerakhirRef.current.getBoundingClientRect();
      const area = node.getBoundingClientRect();
      const geser = kartu.top - area.top - 8; // 8 px ruang napas di atas
      node.scrollTo({ top: node.scrollTop + geser, behavior: "smooth" });
      return;
    }

    // Bukan balasan baru (mis. pengguna baru mengirim pertanyaan atau indikator
    // mengetik muncul): tetap ikuti bagian terbawah.
    node.scrollTo({ top: node.scrollHeight, behavior: "smooth" });
  }, [messages]);

  async function submit(question: string) {
    const value = question.trim();
    if (!value || busy) return;
    setDraft("");
    await ask(value);
  }

  return (
    <section className="relative h-full">
      {/* Kenapa tanpa `max-w-4xl`?
          Pada layar 1280px batas itu menyisakan 192px kosong di kiri dan kanan,
          padahal panel ini adalah ruang kerja utama — pengguna membaca jawaban
          panjang dan mengetik pertanyaan di sini. Semua lebar dipakai.
          Kenapa `h-full` + rantai flex?
          Tanpa rantai tinggi penuh, kartu hanya setinggi isinya (~443px) dan
          menyisakan ruang kosong di bawah. Dengan rantai ini kartu mengisi
          seluruh panel, dan HANYA daftar pesan yang menggulir — kepala panel
          serta kolom tanya tetap terlihat. Ruang tanya yang tumbuh juga ikut
          terpakai: kolom pesan menyusut, bukan mendorong halaman memanjang. */}
      <div className="flex h-full min-h-0 w-full flex-col">
        <div className="surface-raised flex min-h-0 flex-1 flex-col overflow-hidden">
          {/* Kepala panel */}
          <div className="flex shrink-0 items-center justify-between gap-3 border-b border-line-subtle px-5 py-4 sm:px-7">
            <div className="flex items-center gap-3">
              <span className="relative grid h-9 w-9 place-items-center rounded-full bg-brand-500/18 ring-1 ring-inset ring-brand-300/30">
                <svg
                  viewBox="0 0 24 24"
                  className="h-4.5 w-4.5 text-brand-300"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.7"
                  aria-hidden="true"
                >
                  <path
                    d="M4 6.5A2.5 2.5 0 016.5 4h11A2.5 2.5 0 0120 6.5v8a2.5 2.5 0 01-2.5 2.5H9l-5 4v-4A2.5 2.5 0 014 14.5z"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </span>
              <div>
                <p className="text-[13.5px] font-semibold text-text-primary">Sofie</p>
                <p className="text-[11px] text-text-secondary">
                  Asisten pendamping SIPERDATA · bahasa sehari-hari diperbolehkan
                </p>
              </div>
            </div>
            {messages.length > 0 && (
              <button
                type="button"
                onClick={reset}
                className="rounded-full border border-text-secondary/25 px-3 py-1.5 text-[11px] font-medium text-text-secondary transition-colors hover:border-text-secondary/40 hover:text-text-primary"
              >
                Mulai ulang
              </button>
            )}
          </div>

          {/* Badan: percakapan saja.
              Panel daftar topik di sisi kiri DIHAPUS TOTAL. Di layar ponsel
              daftar itu memakan lebar yang dibutuhkan teks jawaban, dan pada
              lebar < 1024 px ia memang sudah disembunyikan sendiri — jadi yang
              tersisa hanya beban tata letak tanpa manfaat. Katalog topik tetap
              dapat diakses lewat menu "Topik" di navigasi atas.
              `flex-1` + `min-h-0` tetap dipertahankan supaya kolom menyusut,
              bukan mendorong halaman memanjang. */}
          <div className="flex min-h-0 flex-1 gap-0 overflow-hidden px-0 lg:gap-3 lg:px-3 lg:pt-3">
            <div className="flex min-h-0 flex-1 flex-col">
          {/* Alur pesan. `flex-1` + `min-h-0` membuatnya mengisi sisa tinggi
              dan menyusut saat kolom tanya tumbuh — bukan memaksa halaman
              memanjang. `max-h` lama dilepas karena tinggi sudah dikendalikan
              rantai flex; menyisakan keduanya membuat batas saling bertabrakan.

              Isinya dibungkus `mx-auto max-w-[64rem]` (1024 px). Permukaan
              panel tetap selebar layar, tetapi KOLOM TEKSNYA dibatasi.

              KENAPA 1024 px, BUKAN 768 px
              Batas lama 768 px menyisakan ~23 % lebar layar kosong di KIRI dan
              KANAN pada monitor 1440 px — diukur, dan itulah keluhan pengguna:
              panel terasa sempit. 1024 px memangkasnya jadi ~14 % per sisi,
              jadi teks memakai 33 % lebar lebih banyak.

              ANGKA PANJANG BARIS (diukur, docs/audit_panjang_baris.py)
              Pada huruf 18 px, 1024 px menghasilkan ~111 karakter per baris.
              Itu DI ATAS pita nyaman 45-90 karakter. Ini pertukaran yang
              dipilih sadar: mengisi lebar layar dan memperbesar huruf tidak
              bisa keduanya tercapai tanpa baris memanjang. Batas tetap ADA —
              tanpa batas, monitor ultrawide melewati 200 karakter per baris
              dan mata kehilangan tempat saat berpindah baris.

              Kalau baris terasa terlalu panjang, turunkan angka ini ke
              `max-w-[58rem]` (928 px, ~100 karakter) — cukup ubah SATU tempat,
              yaitu wadah pesan di bawah; wadah input wajib memakai angka sama. */}
          <div
            ref={scrollRef}
            className="chat-scroll min-h-[8rem] flex-1 overflow-y-auto px-5 py-5 sm:px-7"
          >
            <div className="mx-auto w-full max-w-[64rem] space-y-4">
            {messages.length === 0 && (
              <div className="space-y-5">
                <p className="text-sm leading-relaxed text-text-secondary">
                  Selamat datang. Tuliskan pertanyaan Anda seperti berbicara biasa — misalnya
                  “saya mau cerai, syaratnya apa?”. Atau pilih salah satu contoh berikut:
                </p>
                <div className="grid gap-2 sm:grid-cols-2 xl:grid-cols-3">
                  {SUGGESTED_QUESTIONS.map((question, index) => (
                    <button
                      key={question}
                      type="button"
                      onClick={() => void submit(question)}
                      className="masuk card-hover min-h-11 rounded-xl border border-line-subtle bg-surface-2/50 px-4 py-3 text-left text-[12.5px] leading-snug text-text-secondary hover:text-text-primary"
                      style={{ "--masuk-delay": `${0.1 + index * 0.05}s` } as React.CSSProperties}
                    >
                      {question}
                    </button>
                  ))}
                </div>
              </div>
            )}

            <AnimatePresence initial={false}>
              {messages.map((message) => (
                <motion.div
                  key={message.id}
                  ref={
                    message.role === "assistant" && message.id === messages.at(-1)?.id
                      ? balasanTerakhirRef
                      : undefined
                  }
                  initial={{ opacity: 0, y: 16, scale: 0.985 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0 }}
                  transition={{ duration: 0.42, ease: [0.22, 1, 0.36, 1] }}
                >
                  {message.role === "user" ? (
                    <UserBubble message={message} />
                  ) : message.pending ? (
                    // Untuk sapaan, jangan tampilkan indikator mengetik: balasan
                    // sapaan seketika, dan animasi "berpikir" di situ terasa palsu.
                    hanyaSapaan(pertanyaanSebelum(messages, message.id)) ? null : (
                      <ThinkingBubble />
                    )
                  ) : (
                    <AssistantBubble
                      message={message}
                      pertanyaan={pertanyaanSebelum(messages, message.id)}
                      onPick={(q) => void submit(q)}
                    />
                  )}
                </motion.div>
              ))}
            </AnimatePresence>
          </div>

          {/* Kesalahan */}
          <AnimatePresence>
            {error && (
              <motion.div
                initial={{ opacity: 0, height: 0 }}
                animate={{ opacity: 1, height: "auto" }}
                exit={{ opacity: 0, height: 0 }}
                className="overflow-hidden border-t border-amber-400/25 bg-amber-400/8"
              >
                <div className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 sm:px-7">
                  <p className="text-[12.5px] text-amber-400">{error}</p>
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => void retry()}
                      className="rounded-full bg-amber-400/20 px-3 py-1.5 text-[11px] font-semibold text-amber-400"
                    >
                      Coba lagi
                    </button>
                    <button
                      type="button"
                      onClick={dismissError}
                      className="rounded-full px-3 py-1.5 text-[11px] font-medium text-text-secondary"
                    >
                      Tutup
                    </button>
                  </div>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
            </div>

          {/* Kolom masukan */}
          <form
            onSubmit={(event) => {
              event.preventDefault();
              void submit(draft);
            }}
            /* Tanpa `bg-*`. Sebelumnya kelas ini memasang `bg-surface-1/70`
               (putih 70 %) di atas kartu yang kekuningan, sehingga kaki kartu
               terukur (255,253,252) sementara isi percakapan (241,238,228) —
               selisih 14 satuan pada kanal merah, terlihat sebagai pita putih
               di bawah. Kaki kartu sekarang memakai latar yang sama dengan
               kartu; yang memisahkannya hanya garis tipis, bukan perubahan
               warna. */
            className="shrink-0 border-t border-line-subtle px-4 py-3.5 sm:px-6 sm:py-4"
          >
            {/* Isi kolom masukan disejajarkan dengan kolom percakapan
                (`max-w-5xl`). Tanpa ini, kotak tanya selebar panel sementara
                jawaban di atasnya lebih sempit — terlihat seperti dua kolom
                yang tidak sengaja tidak sejajar. Angka batasnya WAJIB sama
                dengan wadah pesan di atas; kalau salah satu diubah sendiri,
                keduanya langsung tidak sejajar. */}
            <div className="mx-auto w-full max-w-[64rem]">
            <div className="flex items-end gap-2.5">
              <div className="relative flex-1">
                <textarea
                  value={draft}
                  onChange={(event) => setDraft(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" && !event.shiftKey) {
                      event.preventDefault();
                      void submit(draft);
                    }
                  }}
                  rows={1}
                  maxLength={500}
                  disabled={busy}
                  placeholder="Tulis pertanyaan Anda…"
                  aria-label="Pertanyaan untuk asisten pendampingan"
                  className="w-full resize-none rounded-2xl border border-line-strong bg-surface-1/70 px-4 py-3.5 text-[13.5px] leading-relaxed text-text-primary placeholder:text-text-tertiary transition-colors focus:border-brand-accent focus:outline-none disabled:opacity-60 lg:text-[14px]"
                />
              </div>
              <button
                type="submit"
                disabled={busy || draft.trim().length < 3}
                className={cn(
                  "grid h-12 w-12 shrink-0 place-items-center rounded-2xl transition-all duration-300",
                  busy || draft.trim().length < 3
                    ? "cursor-not-allowed bg-surface-3/60 text-text-tertiary/60"
                    : "bg-gradient-to-br from-brand-500 to-brand-600 text-brand-ink shadow-lg shadow-brand-600/35 hover:scale-105",
                )}
                aria-label="Kirim pertanyaan"
              >
                {busy ? (
                  <span className="h-4 w-4 animate-spin rounded-full border-2 border-brand-ink/30 border-t-brand-ink" />
                ) : (
                  <svg
                    viewBox="0 0 24 24"
                    className="h-4.5 w-4.5"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.9"
                    aria-hidden="true"
                  >
                    <path d="M4 12h15M13 6l6 6-6 6" strokeLinecap="round" strokeLinejoin="round" />
                  </svg>
                )}
              </button>
            </div>
            {/*
              11,5 px, bukan 10,5 px. Ini teks instruksional — dibaca, bukan
              sekadar hiasan — dan pada 10,5 px ia termasuk yang terkecil di
              halaman. Batas bawah yang dipakai: label bisa kecil, petunjuk
              jangan. (Angka 11,5 tetap di bawah pedoman 12 px; menaikkannya ke
              12 px membuat tiga baris teks ini mendesak tinggi kolom masukan di
              layar 360 px, jadi 11,5 px adalah kompromi yang dipilih sadar.)
            */}
            <p className="mt-1.5 text-[11.5px] leading-relaxed text-text-tertiary">
              Informasi bersifat pendampingan awal, bukan nasihat hukum resmi. Untuk kasus
              spesifik, konsultasikan dengan Posbakum atau advokat.
            </p>
            </div>
          </form>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
