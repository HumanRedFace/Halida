/**
 * Balon pesan percakapan: pertanyaan warga, indikator berpikir, dan jawaban.
 *
 * Kenapa dipisahkan
 * -----------------
 * Berkas ini menampung seluruh TAMPILAN satu pesan; `chat-panel.tsx` menampung
 * ALUR (kirim, gulir, keadaan). Sebelumnya keduanya menyatu dalam 565 baris, dan
 * setiap perubahan kecil pada tampilan jawaban memaksa membuka berkas yang juga
 * berisi logika pengiriman.
 *
 * Tidak ada keadaan di sini: semuanya fungsi murni atas prop.
 */

import { AnimatePresence, motion } from "motion/react";

import {
  bandLabel,
  bandTone,
  bolehDinilai,
  confidencePercent,
  type ChatMessage,
  type SocialReplyKind,
} from "@/domain/models";
import { kirimUmpanBalik } from "@/infrastructure/api-client";
import { cn } from "@/lib/id";
import { ConfidenceMeter } from "@/presentation/components/confidence-meter";
import { FeedbackBar } from "@/presentation/components/feedback-bar";
import { OfficeCard } from "@/presentation/components/office-card";

const LABEL_SOSIAL: Record<SocialReplyKind, string | null> = {
  greeting: null,
  thanks: null,
  farewell: null,
  how_are_you: null,
  identity: "Asisten digital",
};

const TONE_CLASS: Record<ReturnType<typeof bandTone>, string> = {
  primary: "border-mint-400/35 bg-mint-400/10 text-mint-400",
  warning: "border-amber-400/35 bg-amber-400/10 text-amber-400",
  muted: "border-text-secondary/28 bg-text-tertiary/5 text-text-secondary",
};

/**
 * Apakah sebuah pesan pendek kemungkinan hanya sapaan?
 *
 * Dipakai HANYA untuk memilih apakah indikator "sedang mengetik" pantas tampil.
 * Indikator itu meniru jeda berpikir manusia; menampilkannya untuk kata "hi"
 * justru merusak kesan natural — petugas tidak perlu berpikir untuk menjawab
 * sapaan. Ini bukan pengganti deteksi di server: keputusan menjawab tetap
 * sepenuhnya milik server, dan salah tebak di sini hanya berarti indikator tetap
 * tampil seperti biasa.
 */
const SAPAAN_RINGKAS = /^(hi|hai|hallo?|helo|hello|hy|pagi|siang|sore|malam|assalamualaikum|salam|permisi|tes|test|p|ok)\b/i;

export function hanyaSapaan(text: string): boolean {
  const bersih = text.trim();
  if (bersih.length > 24) return false;
  return SAPAAN_RINGKAS.test(bersih);
}

/**
 * Ambil teks pesan pengguna terdekat sebelum sebuah placeholder.
 *
 * Placeholder asisten selalu disisipkan tepat setelah pesan pengguna, tetapi
 * mencarinya ke belakang lebih tahan terhadap perubahan urutan di masa depan
 * daripada mengandalkan indeks.
 */
export function pertanyaanSebelum(messages: readonly ChatMessage[], placeholderId: string): string {
  const posisi = messages.findIndex((item) => item.id === placeholderId);
  if (posisi < 1) return "";
  for (let i = posisi - 1; i >= 0; i -= 1) {
    const kandidat = messages[i];
    if (kandidat?.role === "user") return kandidat.text;
  }
  return "";
}

export function UserBubble({ message }: { message: ChatMessage }) {
  return (
    <div className="flex justify-end">
      <div className="max-w-[85%] rounded-2xl rounded-br-md bg-gradient-to-br from-brand-500/90 to-brand-600/90 px-4 py-2.5 text-[13px] leading-relaxed text-brand-ink shadow-md shadow-brand-600/20">
        {message.text}
      </div>
    </div>
  );
}

export function ThinkingBubble() {
  return (
    <div className="flex items-center gap-2.5 rounded-2xl rounded-bl-md border border-line-subtle bg-surface-2/55 px-4 py-3 w-fit">
      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-brand-300" />
      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-brand-300" />
      <span className="typing-dot h-1.5 w-1.5 rounded-full bg-brand-300" />
      <span className="ml-1 text-[11.5px] text-text-tertiary">Menganalisis pertanyaan…</span>
    </div>
  );
}

export function AssistantBubble({
  message,
  pertanyaan,
  onPick,
}: {
  message: ChatMessage;
  pertanyaan: string;
  onPick: (question: string) => void;
}) {
  const answer = message.answer;
  if (!answer) return null;

  // Balasan sosial (sapaan, terima kasih, pamit) bukan hasil klasifikasi, jadi
  // tidak boleh menampilkan badge topik maupun meter keyakinan. Angka
  // "keyakinan 100%" pada ucapan "halo" akan terasa seperti mesin.
  const isSocial = answer.social !== null;
  const judulSosial = isSocial ? LABEL_SOSIAL[answer.social as SocialReplyKind] : null;

  return (
    <div className="space-y-3">
      <div className="rounded-2xl rounded-bl-md border border-line-subtle bg-surface-2/60 px-4 py-4 sm:px-5">
        {isSocial ? (
          judulSosial && (
            <div className="mb-2.5 flex items-center gap-2">
              <span className="rounded-full bg-mint-400/12 px-2.5 py-0.5 text-[10.5px] font-medium text-mint-400">
                {judulSosial}
              </span>
            </div>
          )
        ) : (
          answer.topic &&
            ( // Nama kantor tetap tampil sebagai label topik, tetapi lencana
              // "Keyakinan tinggi · 100%" DISEMBUNYIKAN. Untuk arahan kantor,
              // angka itu tidak berarti apa pun: "alamat kantornya di Jalan
              // Sudirman" bukan hasil tebakan yang bisa benar atau salah, jadi
              // menampilkan probabilitas di atasnya justru menyesatkan. Nilai
              // 100% hanya menyatakan bahwa datanya pasti, bukan bahwa modelnya
              // yakin.
              <div className="mb-3 flex flex-wrap items-center gap-2">
                <span className="rounded-full bg-brand-500/16 px-3 py-1 text-[11px] font-semibold text-brand-300">
                  {answer.topic}
                </span>
                {!(answer.arahanKantor && answer.sourceFaqId === null) && (
                  <span
                    className={cn(
                      "rounded-full border px-2.5 py-0.5 text-[10.5px] font-medium",
                      TONE_CLASS[bandTone(answer.band)],
                    )}
                  >
                    {bandLabel(answer.band)} · {confidencePercent(answer.confidence)}%
                  </span>
                )}
              </div>
            )
        )}
        {/*
          Jawaban berbentuk daftar TIDAK boleh dirender sebagai satu paragraf
          bertitik-koma. Kalau `sections` ada, paragraf pembuka ditampilkan
          lebih dulu sebagai pengantar, lalu setiap bagian menjadi daftar
          berbutir bernomor. Kalau tidak ada, perilaku lama dipertahankan.
        */}
        {/* Ukuran teks jawaban NAIK dari 13,5/14,5 px ke 15/18 px saat kolom
            dilebarkan ke 1088 px. Pelebaran TANPA menaikkan huruf membuat satu
            baris mencapai 118 karakter (diukur di docs/audit_panjang_baris.py)
            — terlalu panjang untuk dibaca. Dengan 18 px barisnya turun ke ~95
            karakter, dan hurufnya justru lebih mudah dibaca di layar lebar.
            Angka 95 itu hasil ukur, bukan perkiraan: lihat audit tersebut. */}
        <p className="whitespace-pre-line text-[15px] leading-[1.72] text-text-primary/95 lg:text-[17px] lg:leading-[1.74]">
          {answer.answer}
        </p>
        {answer.sections.map((bagian) => (
          <section key={bagian.title} className="mt-4 first:mt-3">
            <h4 className="text-[12px] font-semibold uppercase tracking-wider text-brand-300">
              {bagian.title}
            </h4>
            <ul className="mt-2 space-y-1.5">
              {bagian.points.map((butir, urutan) => (
                <li
                  key={butir}
                  className="flex gap-2.5 text-[13px] leading-[1.7] text-text-primary/95 lg:text-[14px]"
                >
                  {/* Nomor membantu saat pengguna menyebutkan butir ke petugas. */}
                  <span
                    aria-hidden
                    className="mt-0.5 inline-flex h-4.5 w-4.5 shrink-0 items-center justify-center rounded-full bg-brand-500/16 text-[10px] font-semibold text-brand-300"
                  >
                    {urutan + 1}
                  </span>
                  <span>{butir}</span>
                </li>
              ))}
            </ul>
          </section>
        ))}
        {!isSocial && <ConfidenceMeter answer={answer} />}
        {/*
          Kartu kantor diletakkan SETELAH isi jawaban tetapi SEBELUM tombol
          penilaian. Urutannya disengaja: warga membaca jawaban lebih dulu, lalu
          melihat jalan keluar bila jawaban itu belum menjawab kebutuhannya.
          Menaruhnya di atas jawaban akan menutupi isi yang mungkin sudah benar.

          Meter keyakinan tidak ditampilkan untuk arahan kantor (lihat
          ConfidenceMeter) karena lokasi gedung bukan soal probabilitas.
        */}
        {answer.arahanKantor && <OfficeCard arahan={answer.arahanKantor} />}
        {bolehDinilai(answer) && (
          <FeedbackBar
            onNilai={(membantu) =>
              kirimUmpanBalik({
                question: pertanyaan,
                helpful: membantu,
                intent: answer.intent,
                topic: answer.topic,
                confidence: answer.confidence,
                band: answer.band,
              })
            }
          />
        )}
        {answer.references.length > 0 && (
          <div className="mt-3.5 border-t border-line-subtle pt-3">
            <p className="text-[10.5px] font-semibold uppercase tracking-wider text-text-tertiary">
              Rujukan
            </p>
            <ul className="mt-1.5 space-y-0.5">
              {answer.references.map((reference) => (
                <li key={reference} className="text-[11.5px] leading-relaxed text-text-secondary">
                  · {reference}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <AnimatePresence>
        {answer.alternatives.length > 0 && (
          <motion.div
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.4, delay: 0.12 }}
            className="rounded-xl border border-line-subtle bg-surface-2/40 px-4 py-3"
          >
            <p className="text-[10.5px] font-semibold uppercase tracking-wider text-text-tertiary">
              {answer.isFallback ? "Topik yang mungkin Anda maksud" : "Topik terkait"}
            </p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {answer.alternatives.map((topic) => (
                <button
                  key={topic.intent}
                  type="button"
                  onClick={() => onPick(topic.sampleQuestion)}
                  className="rounded-full border border-line-strong bg-surface-2/60 px-3 py-1.5 text-[11.5px] text-text-secondary transition-colors hover:border-gold-400/40 hover:text-text-primary"
                >
                  {topic.topic}
                </button>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
