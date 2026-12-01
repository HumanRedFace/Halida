/**
 * Presentasi — tombol penilaian jawaban.
 *
 * Kenapa tombol ini ada
 *   Akurasi klasifikasi tidak sama dengan "jawaban ini berguna bagiku". Tanpa
 *   suara pengguna, perbaikan hanya bersandar pada tebakan pengembang. Satu
 *   klik sudah cukup untuk memberi tahu bahwa ada yang salah — dan pertanyaan
 *   yang ditandai itulah bahan kerja berikutnya.
 *
 * Kenapa memakai dua tombol, bukan skala 1–5
 *   Skala bintang memaksa warga menimbang nuansa yang tidak mereka butuhkan.
 *   Yang berguna bagi sistem hanya satu hal: jawaban ini membantu atau tidak.
 *   Pertanyaan lanjutan ("apa yang kurang?") akan menambah gesekan; lebih baik
 *   pengguna menulis pertanyaan berikutnya, dan itu sendiri sudah menjadi sinyal.
 *
 * Kenapa setelah dinilai tombol menghilang
 *   Menilai dua kali tidak menambah informasi, dan tombol yang tetap ada
 *   mengundang klik iseng yang mengotori data.
 */

"use client";

import { useState } from "react";

import { cn } from "@/lib/id";

type Keadaan = "menunggu" | "mengirim" | "selesai" | "gagal";

interface FeedbackBarProps {
  readonly onNilai: (membantu: boolean) => Promise<boolean>;
}

export function FeedbackBar({ onNilai }: FeedbackBarProps) {
  const [keadaan, setKeadaan] = useState<Keadaan>("menunggu");

  async function pilih(membantu: boolean) {
    if (keadaan === "mengirim") return;
    setKeadaan("mengirim");
    const tersimpan = await onNilai(membantu);
    // Gagal tersimpan tetap dianggap selesai dari sudut pandang pengguna:
    // menampilkan galat untuk hal yang tidak bisa mereka perbaiki hanya
    // menambah kebisingan. Yang penting tombolnya tidak bisa diklik berulang.
    setKeadaan(tersimpan ? "selesai" : "gagal");
  }

  if (keadaan === "selesai") {
    return (
      <p className="mt-3 text-[11px] leading-relaxed text-mint-400/90">
        Terima kasih. Penilaian Anda membantu perbaikan jawaban berikutnya.
      </p>
    );
  }

  return (
    <div className="mt-3 border-t border-line-subtle pt-3">
      <span className="text-[10.5px] uppercase tracking-wider text-text-tertiary">
        {keadaan === "gagal" ? "Penilaian belum tersimpan" : "Apakah ini membantu?"}
      </span>
      {/*
        Tombol disusun sebagai dua kolom penuh, bukan deretan pil kecil.

        Ukuran sebelumnya `px-3 py-1 text-[11px]` menghasilkan tinggi 26 px.
        Itu gagal ambang sentuh WCAG 2.5.8 level AA (minimum 24 px — hanya lewat
        2 px) dan jauh di bawah 44 px yang disarankan. Diukur di 390 px, lebar
        tombolnya pun hanya 119 px. Untuk jempol, 26 px berarti sering salah
        tekan di antara dua tombol yang bersebelahan.

        Dengan `w-full` pada layar sempit, tiap tombol menjadi dua kolom besar
        yang terpisah jelas; pada layar lebih lebar keduanya tetap sejajar.
      */}
      <div className="mt-2 grid grid-cols-2 gap-2">
        <Tombol
          label="Membantu"
          tone="setuju"
          disabled={keadaan === "mengirim"}
          onClick={() => void pilih(true)}
        />
        <Tombol
          label="Belum membantu"
          tone="tolak"
          disabled={keadaan === "mengirim"}
          onClick={() => void pilih(false)}
        />
      </div>
    </div>
  );
}

const TINGGI_SENTUH = "min-h-11"; // 44 px — ambang sasaran sentuh yang disarankan.

function Tombol({
  label,
  tone,
  disabled,
  onClick,
}: {
  readonly label: string;
  readonly tone: "setuju" | "tolak";
  readonly disabled: boolean;
  readonly onClick: () => void;
}) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={onClick}
      className={cn(
        // `min-h-11` = 44 px, `py-2` memberi ruang untuk dua baris teks pada
        // layar sangat sempit. `w-full` membuat keduanya mengisi kolom grid.
        "w-full rounded-lg border px-3 py-2 text-[12px] font-medium",
        TINGGI_SENTUH,
        "transition-colors disabled:opacity-50",
        "focus-visible:outline-2 focus-visible:outline-offset-2",
        tone === "setuju"
          ? "border-mint-400/30 text-mint-400/90 hover:bg-mint-400/10 focus-visible:outline-mint-400"
          : "border-amber-400/30 text-amber-400/90 hover:bg-amber-400/10 focus-visible:outline-amber-400",
      )}
    >
      {label}
    </button>
  );
}
