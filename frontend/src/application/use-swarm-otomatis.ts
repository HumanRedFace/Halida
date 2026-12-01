/**
 * Application — jalankan Swarm Rebuild otomatis saat dashboard pertama dibuka.
 *
 * KENAPA SEKALI PER MUAT HALAMAN, BUKAN SEKALI PER SESI
 *   Animasi ini MENGOSONGKAN halaman. Kalau ia menembak tiap kali pengunjung
 *   kembali ke Dashboard dari panel lain, halaman yang sedang dibaca akan
 *   hilang di bawah mereka — itu bukan pembuka lagi, itu gangguan.
 *
 *   Penandanya sengaja disimpan sebagai variabel TINGKAT MODUL, bukan di
 *   `sessionStorage`. Percobaan pertama memakai `sessionStorage` dan gagal:
 *   nilai itu bertahan melewati muat ulang, sehingga menekan F5 — yang justru
 *   cara paling wajar orang ingin melihat animasinya lagi — tidak memicu apa
 *   pun. Variabel modul dievaluasi ulang setiap kali halaman dimuat, jadi
 *   perilakunya persis seperti yang diinginkan:
 *     - berpindah antar-panel dalam satu muat halaman: tidak memicu ulang;
 *     - menekan F5: memicu ulang;
 *     - membuka tab baru: memicu ulang.
 *
 * KENAPA MENUNGGU DATA DAN GAMBAR
 *   Mesin merekam cetak biru halaman dari keadaan DOM saat ia mulai: posisi
 *   kotak, teks, dan area gambar. Bila dijalankan sebelum katalog topik termuat
 *   atau sebelum foto gedung selesai diunduh, gambar belum punya ukuran dan
 *   area foto serta sembilan sertifikat terekam sebagai kotak kosong. Kawanan
 *   kursor lalu "membangun" halaman yang salah.
 *
 * KENAPA ADA BATAS WAKTU
 *   Satu permintaan atau satu gambar yang menggantung tidak boleh menahan
 *   pembuka selamanya. Setelah batas lewat, animasi tetap dijalankan; hiasan
 *   yang sedikit tidak lengkap lebih baik daripada halaman yang tidak pernah
 *   dibangun ulang.
 *
 * KENAPA `requestAnimationFrame` DUA KALI
 *   Satu bingkai belum tentu cukup: React menyelesaikan pengecatan pada bingkai
 *   berikutnya. Dua bingkai memastikan tata letak akhir — tinggi hero, jumlah
 *   baris galeri — sudah terpasang saat mesin mengambil ukurannya.
 */

"use client";

import { useEffect, useRef, useState } from "react";
import { duaBingkai, tungguGambarSiap } from "@/infrastructure/kesiapan-halaman";
import { mesinSwarm, muatMesinSwarm } from "@/infrastructure/mesin-swarm";
import { nyalakanSuaraSwarm } from "@/infrastructure/suara-swarm";
import { bangunSeluruhHalaman, gulirKeAtasHalus, tutupKedipanPindai } from "@/infrastructure/tampilan-swarm";

/** Batas tunggu katalog, milidetik. */
const BATAS_TUNGGU_DATA = 8000;

/**
 * Jeda sebelum kembali ke halaman asli, milidetik.
 *
 * Mesin menampilkan "Rebuilt by N agents in X s" di toolbarnya. Kembali terlalu
 * cepat membuat kalimat itu tak sempat terbaca; terlalu lama membuat pengunjung
 * menunggu tanpa alasan. Dua detik cukup untuk membacanya sekali.
 */
const JEDA_GO_LIVE = 2000;

/**
 * Apakah pembuka sudah diputar pada muat halaman ini.
 *
 * `let` di tingkat modul: hidup selama dokumen hidup, hilang saat halaman
 * dimuat ulang. Itu tepat — lihat blok KENAPA SEKALI PER MUAT HALAMAN.
 */
let sudahDiputarPadaMuatIni = false;

/**
 * Pembatal pemantauan penyelesaian dan pelepasan pendengar suara.
 *
 * Disimpan di tingkat modul, bukan di dalam efek, karena animasi hidup lebih
 * lama daripada efek React yang memulainya: efek selesai segera setelah skrip
 * dimuat, sedangkan animasinya baru berjalan beberapa detik lagi.
 */
let lepasPemantau: (() => void) | null = null;
let lepasPendengarSuara: (() => void) | null = null;
let lepasTirai: (() => void) | null = null;

interface Opsi {
  /** Panel yang sedang tampil. Animasi hanya dipicu di dashboard. */
  readonly panelAktif: string;
  /** Benar bila katalog topik sudah selesai dimuat. */
  readonly dataSiap: boolean;
}

export function useSwarmOtomatis({ panelAktif, dataSiap }: Opsi): void {
  // Dipakai saat data dan gambar sudah siap, atau saat batas waktu habis.
  const [siapDipaksa, setSiapDipaksa] = useState(false);
  // Satu pemuatan seumur komponen, walau efek berjalan berkali-kali.
  const sedangBerjalan = useRef(false);

  // Jaring pengaman waktu: bila katalog tidak kunjung siap, tetap jalankan.
  useEffect(() => {
    if (dataSiap) return;
    const id = globalThis.setTimeout(() => setSiapDipaksa(true), BATAS_TUNGGU_DATA);
    return () => globalThis.clearTimeout(id);
  }, [dataSiap]);

  useEffect(() => {
    if (sedangBerjalan.current) return;
    if (sudahDiputarPadaMuatIni) return;
    if (panelAktif !== "dashboard") return;
    if (!dataSiap && !siapDipaksa) return;

    // Mesin sudah terpasang lewat pemantik lain (tombol di footer). Menjalankan
    // lagi akan membuat dua lapisan saling menimpa.
    if (mesinSwarm()) {
      sedangBerjalan.current = true;
      sudahDiputarPadaMuatIni = true;
      return;
    }

    sedangBerjalan.current = true;
    // Ditandai SEBELUM dimuat: bila pengguna berpindah panel tepat saat skrip
    // sedang diunduh, efek tidak boleh memulai percobaan kedua.
    sudahDiputarPadaMuatIni = true;

    let dibatalkan = false;

    const jalankan = async (): Promise<void> => {
      await tungguGambarSiap();
      if (dibatalkan) return;

      await duaBingkai();
      if (dibatalkan) return;

      // ---- Tutup kedipan fase pindai ----
      // `muatMesinSwarm` menjalankan skrip, dan skrip langsung memulai
      // animasinya: mengosongkan halaman, lalu menggulir ke dasar untuk
      // memotret isi bawah sebelum kembali ke atas. Tanpa tirai ini, gulir
      // cepat itu terlihat sebagai halaman melompat ke bawah.
      lepasTirai?.();
      lepasTirai = tutupKedipanPindai();

      try {
        await muatMesinSwarm();
      } catch {
        // Skrip gagal dimuat. Ini hiasan, bukan fungsi layanan: halaman
        // dibiarkan apa adanya dan penanda dicabut agar bisa dicoba lagi
        // (misalnya lewat tombol di footer).
        lepasTirai?.();
        lepasTirai = null;
        sudahDiputarPadaMuatIni = false;
        return;
      }

      if (dibatalkan) return;

      // ---- Suara ----
      // Mesin sebenarnya sudah menyalakan suaranya sendiri, tetapi peramban
      // menahan audio sampai ada interaksi pengguna. Pemanggilan ini memastikan
      // pilihannya menyala dan memasang pendengar yang membuka blokir itu pada
      // sentuhan pertama — tanpa itu, animasi berjalan dalam diam.
      lepasPendengarSuara?.();
      lepasPendengarSuara = nyalakanSuaraSwarm();

      // ---- Kembali ke halaman asli setelah selesai ----
      // Mesin hanya menampilkan tombol "Go live" saat selesai; ia tidak pernah
      // kembali sendiri. Anda meminta SELURUH halaman dashboard terbangun dulu,
      // jadi halaman perlu digulir sampai dasar — tetapi digulir dengan dua
      // penjaga agar tidak terlihat melompat: hanya maju setelah area yang
      // terlihat selesai, dan langkahnya kecil serta berkelanjutan.
      // Sesudah itu halaman dikembalikan ke atas dengan halus, baru ditutup.
      lepasPemantau?.();
      lepasPemantau = bangunSeluruhHalaman(() => {
        // Kembalikan halaman ke atas SEBELUM animasi dilepas, dan lakukan dengan
        // halus. Bila melompat, pengunjung melihat halaman berkedip dari dasar
        // ke puncak — persis jenis lompatan yang dikeluhkan.
        gulirKeAtasHalus().then(() => {
          const jeda = globalThis.setTimeout(() => {
            // `stop(true)` = kembali ke halaman asli. Bila pengguna sudah
            // menekan Esc lebih dulu, mesinnya sudah null dan ini tidak
            // melakukan apa pun.
            const mesin = mesinSwarm();
            if (!mesin) return;
            try {
              mesin.stop(true);
            } catch {
              // Mesin sudah dibongkar; halaman sudah kembali sendiri.
            }
          }, JEDA_GO_LIVE);

          // Bila halaman ditinggalkan sebelum jeda habis, jangan tinggalkan
          // timer yang menembak di halaman lain.
          const bersihkan = (): void => globalThis.clearTimeout(jeda);
          globalThis.addEventListener("pagehide", bersihkan, { once: true });
        });
      });
    };

    void jalankan();

    return () => {
      dibatalkan = true;
    };
  }, [panelAktif, dataSiap, siapDipaksa]);
}
