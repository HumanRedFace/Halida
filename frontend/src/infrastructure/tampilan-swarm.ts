/**
 * Infrastructure — kendali tampilan selama animasi Swarm Rebuild berjalan.
 *
 * Tiga hal yang tidak dipunyai mesin pihak ketiga, dan semuanya soal apa yang
 * DILIHAT pengunjung:
 *   1. Menutup kedipan saat mesin memindai halaman (`tutupKedipanPindai`).
 *   2. Menggulir halaman mengikuti pembangunan (`bangunSeluruhHalaman`).
 *   3. Mengembalikan halaman ke atas sebelum animasi ditutup
 *      (`gulirKeAtasHalus`).
 *
 * Semuanya bekerja pada `#panel-dashboard` — panel yang punya scroll sendiri,
 * karena root halaman sengaja `overflow-hidden` dan tidak bisa digulir.
 */

import { mesinSwarm } from "./mesin-swarm";

/** Panel yang bisa digulir. Root halaman tidak bisa — ia `overflow-hidden`. */
const PANEL = "#panel-dashboard";

/** Id tirai. Dipakai untuk mengenali dan mencegah tirai ganda. */
const ID_TIRAI = "tirai-pindai-swarm";

/**
 * Tutup kedipan halaman saat mesin memindai isinya.
 *
 * MASALAH YANG DIPERBAIKI
 *   Sebelum menggambar apa pun, `swarm.js` menjalankan `scan()`: ia menggulir
 *   halaman ke dasar dalam 28 langkah cepat untuk "memotret" isi bawah, lalu
 *   mengembalikan posisi gulir ke atas. Langkah-langkah itu terjadi dalam
 *   ~840 ms dan halaman pada saat itu SUDAH dikosongkan.
 *
 *   Akibatnya, pada layar yang lebar (halaman setinggi 3057 px), pengunjung
 *   melihat halaman kosong melompat dari atas ke bawah lalu kembali — persis
 *   "dari atas tiba-tiba langsung di bawah". Terukur di filmstrip: bingkai ke-0
 *   gulir 0 px, bingkai ke-1 gulir 3057 px, bingkai ke-2 kembali 0 px.
 *
 * CARA MENUTUPNYA
 *   Mesin memakai elemen gulir yang sama dengan panel kita, jadi
 *   `overflow: hidden` tidak bisa dipakai — itu akan membuat `scan()` gagal
 *   mengukur dan animasinya kehilangan seluruh isi bawah.
 *
 *   Yang dipakai: tirai warna latar halaman yang menutupi SELURUH layar. Mesin
 *   sendiri sudah memasang tirai serupa (`view.bg`), tetapi tirai itu baru
 *   menyala setelah jeda 520 ms — sesudah `unhidePage()` dan tepat sebelum
 *   `scan()`. Jedanya yang terlalu tipis, dan tirai mesin memudar masuk sehingga
 *   gulirnya masih sempat terlihat.
 *
 *   Tirai ini dipasang SEBELUM mesin dimulai dan dilepas setelah `scan()`
 *   selesai, jadi tidak ada satu bingkai pun yang memperlihatkan halaman
 *   bergulir. Ia tidak menghalangi klik (pointer-events: none) dan berhenti
 *   sendiri bila animasi dibatalkan pengunjung.
 *
 * Mengembalikan fungsi pelepas.
 */
export function tutupKedipanPindai(): () => void {
  /** Perkiraan lama `scan()`: 28 langkah x (1 bingkai + 30 ms) + 750 ms diam. */
  const LAMA_TIRAI_MS = 1800;

  // Tirai ganda hanya akan memperlambat pemudaran; cukup satu.
  if (document.getElementById(ID_TIRAI)) return () => undefined;

  const latar = warnaLatarHalaman();

  const tirai = document.createElement("div");
  // Id dipakai untuk mengenali tirai ini saat menguji, dan untuk mencegah
  // tirai ganda bila animasi dipicu dua kali.
  tirai.id = ID_TIRAI;
  tirai.setAttribute("aria-hidden", "true");
  Object.assign(tirai.style, {
    position: "fixed",
    inset: "0",
    zIndex: "2147483000",
    background: latar,
    pointerEvents: "none",
    opacity: "1",
    transition: "opacity 180ms ease",
  });
  document.body.appendChild(tirai);

  const lepas = (): void => {
    if (!tirai.isConnected) return;
    tirai.style.opacity = "0";
    globalThis.setTimeout(() => tirai.remove(), 200);
  };

  const id = globalThis.setTimeout(lepas, LAMA_TIRAI_MS);

  return () => {
    globalThis.clearTimeout(id);
    lepas();
  };
}

/**
 * Warna latar halaman, untuk tirai.
 *
 * Diambil dari halaman, bukan ditulis tetap putih: pada tema gelap tirai putih
 * akan terlihat sebagai kilatan yang justru lebih mengganggu daripada gulirnya.
 */
function warnaLatarHalaman(): string {
  const dariVariabel = getComputedStyle(document.documentElement)
    .getPropertyValue("--warna-latar")
    .trim();
  if (dariVariabel) return dariVariabel;

  const dariBody = getComputedStyle(document.body).backgroundColor;
  // `rgba(0, 0, 0, 0)` berarti transparan — tidak bisa dipakai sebagai tirai.
  return dariBody && dariBody !== "rgba(0, 0, 0, 0)" ? dariBody : "#ffffff";
}

/**
 * Bangun SELURUH halaman, dengan gulir yang MENGIKUTI pembangunan.
 *
 * KENAPA GULIR TIDAK BOLEH BERLARI SENDIRI
 *   Mesin hanya membangun apa yang terlihat di viewport. Kalau halaman digulir
 *   cepat ke dasar, semua lapisan di atas ditinggalkan kosong dan yang
 *   dikerjakan hanya bagian bawah — pengunjung melihat layar putih, lalu
 *   tiba-tiba footer yang terbangun. Itu keluhan yang sebenarnya:
 *   "belum sempat rebuild tapi scroll sudah jalan, jadi tampilan putih aja".
 *   Terukur: pada gulir 900 px/detik, halaman sudah di dasar sementara baru
 *   99 dari 233 lapisan selesai.
 *
 * CARA YANG BENAR: GULIR DIKENDALIKAN OLEH PEKERJAAN
 *   Halaman hanya maju setelah sejumlah lapisan benar-benar selesai. Jadi
 *   kecepatan gulir otomatis sama dengan kecepatan membangun: yang terlihat
 *   selalu bagian yang sedang dikerjakan, bukan bagian kosong yang belum
 *   disentuh.
 *
 *   Langkahnya dihitung dari tinggi halaman dibagi jumlah lapisan, sehingga
 *   gulir selesai kira-kira bersamaan dengan lapisan terakhir — bukan jauh
 *   sebelum atau sesudahnya.
 *
 * KENAPA ADA DORONGAN CADANGAN
 *   Bila di satu posisi tidak ada lagi lapisan yang bisa dikerjakan (semua
 *   tugas di sekitar sudah selesai, sisanya menunggu area di bawah terlihat),
 *   pembangunan berhenti dan gulir ikut berhenti. Dorongan kecil setelah
 *   beberapa saat tanpa kemajuan membuka area berikutnya agar tidak macet.
 *
 * Mengembalikan fungsi pembatal.
 */
export function bangunSeluruhHalaman(saatSelesai: () => void): () => void {
  /**
   * Berapa lapisan harus selesai sebelum halaman maju satu langkah.
   *
   * Terlalu kecil: gulir maju terlalu sering sehingga tetap mendahului.
   * Terlalu besar: halaman terasa diam lalu melompat. Tiga lapisan membuat
   * gerakan tetap terlihat mengalir pada 8-38 agen.
   */
  const AMBANG_LAPISAN = 3;

  /** Setelah sekian lama tanpa kemajuan, dorong agar area berikutnya terlihat. */
  const JEDA_DORONG_MS = 900;

  /** Berapa jauh dorongan cadangan, piksel. */
  const DORONG_PX = 120;

  /** Batas diam di dasar sebelum menyerah dan menutup animasi. */
  const BATAS_DIAM_DI_DASAR_MS = 4000;

  let bingkai = 0;
  let berhenti = false;
  let lapisanTerakhir = 0;
  let waktuMajuTerakhir = performance.now();
  let langkahPiksel = 0;
  let tibaDiDasar: number | null = null;

  const langkah = (): void => {
    if (berhenti) return;

    const app = mesinSwarm()?.app;
    // Mesin dibongkar (pengguna menutup animasi lebih dulu): berhenti diam-diam.
    if (!app) return;

    // Mesin menyatakan selesai: seluruh lapisan terbangun.
    if (app.complete) {
      berhenti = true;
      saatSelesai();
      return;
    }

    const el = document.querySelector<HTMLElement>(PANEL);
    const total = app.engine?.tasks?.length ?? 0;
    if (!el || total === 0) {
      bingkai = requestAnimationFrame(langkah);
      return;
    }

    if (langkahPiksel === 0) langkahPiksel = hitungLangkah(el, total);

    const selesai = app.engine?.doneCount ?? 0;
    const kemajuan = selesai - lapisanTerakhir;
    const sisa = el.scrollHeight - el.clientHeight - el.scrollTop;

    if (kemajuan >= AMBANG_LAPISAN) {
      // Cukup lapisan selesai di area ini: maju satu langkah.
      lapisanTerakhir = selesai;
      waktuMajuTerakhir = performance.now();
      tibaDiDasar = null;
      if (sisa > 1) maju(el, langkahPiksel);
    } else if (performance.now() - waktuMajuTerakhir > JEDA_DORONG_MS) {
      // Tidak ada kemajuan: area ini habis, buka area berikutnya.
      waktuMajuTerakhir = performance.now();
      tibaDiDasar = null;
      if (sisa > 1) maju(el, DORONG_PX);
    }

    if (sisa <= 1) {
      // Sudah di dasar: tunggu lapisan terakhir, lalu tutup.
      if (tibaDiDasar === null) tibaDiDasar = performance.now();
      if (performance.now() - tibaDiDasar >= BATAS_DIAM_DI_DASAR_MS) {
        // Pagar, bukan target: jangan menahan halaman selamanya bila ada
        // lapisan yang tidak pernah selesai.
        berhenti = true;
        saatSelesai();
        return;
      }
    } else {
      tibaDiDasar = null;
    }

    bingkai = requestAnimationFrame(langkah);
  };

  bingkai = requestAnimationFrame(langkah);

  return () => {
    berhenti = true;
    cancelAnimationFrame(bingkai);
  };
}

/** Geser panel ke bawah sejauh `piksel`, tidak melewati dasar. */
function maju(el: HTMLElement, piksel: number): void {
  el.scrollTop = Math.min(el.scrollTop + piksel, el.scrollHeight);
}

/**
 * Jarak gulir yang sepadan dengan satu kelompok lapisan.
 *
 * Dihitung sekali di awal, bukan diperbarui tiap bingkai: tinggi halaman tidak
 * berubah selama animasi (lapisan digambar di atas kanvas, bukan di alur
 * dokumen), jadi menghitung ulang hanya menambah kerja tanpa manfaat.
 */
function hitungLangkah(el: HTMLElement, totalLapisan: number): number {
  const maksScroll = Math.max(1, el.scrollHeight - el.clientHeight);
  const jumlahLangkah = Math.max(1, Math.floor(totalLapisan / 3));
  // Minimal 40 px supaya halaman tidak terasa diam pada dokumen pendek.
  return Math.max(40, Math.ceil(maksScroll / jumlahLangkah));
}

/**
 * Kembalikan panel dashboard ke atas dengan halus, lalu selesai.
 *
 * KENAPA TIDAK `scrollTo({ top: 0 })` SAJA
 *   Itu melompat. Animasi meninggalkan halaman di dasar (3057 px); lompat
 *   langsung ke 0 terlihat sebagai kedipan, dan itulah salah satu keluhan
 *   "tiba-tiba langsung di bawah/atas". Gulir halus terbaca sebagai gerakan
 *   yang disengaja.
 *
 * KENAPA KECEPATAN TETAP, BUKAN DURASI TETAP
 *   Percobaan pertama memakai durasi tetap 320 ms. Untuk jarak 3057 px itu
 *   berarti ~9500 px/detik — terukur 1754 px hanya dalam 120 ms, yang di layar
 *   tampak sebagai kabur, bukan gulir. Dengan kecepatan tetap, jarak pendek
 *   selesai cepat dan jarak panjang tidak dipaksa kilat.
 *
 * KENAPA LINEAR, BUKAN KURVA PERCEPATAN
 *   Kurva kubik menaruh hampir seluruh gerakan di awal sehingga puncaknya
 *   terlihat seperti lompatan, meski durasinya sama.
 *
 * KENAPA `behavior: "smooth"` TIDAK CUKUP
 *   Durasinya ditentukan peramban dan bisa diabaikan bila pengguna mematikan
 *   animasi lewat preferensi sistem. Dengan menggerakkan posisi sendiri,
 *   kecepatannya pasti dan tetap jalan di semua pengaturan.
 */
export function gulirKeAtasHalus(): Promise<void> {
  /** Piksel per detik. */
  const KECEPATAN = 1500;
  /** Batas lama, milidetik — supaya jarak sangat panjang tidak terasa lambat. */
  const MAKS_MS = 2600;

  return new Promise((selesai) => {
    const el = document.querySelector<HTMLElement>(PANEL);
    if (!el || el.scrollTop <= 0) {
      selesai();
      return;
    }

    const awal = el.scrollTop;
    const durasi = Math.max(1, Math.min(MAKS_MS, (awal / KECEPATAN) * 1000));
    const mulai = performance.now();

    const langkah = (): void => {
      const maju = Math.min(1, (performance.now() - mulai) / durasi);
      el.scrollTop = awal * (1 - maju);
      if (maju < 1) requestAnimationFrame(langkah);
      else selesai();
    };

    requestAnimationFrame(langkah);
  });
}
