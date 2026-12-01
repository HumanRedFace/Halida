/**
 * Infrastructure — kesiapan halaman sebelum animasi dimulai.
 *
 * Mesin mengambil "cetak biru" halaman dari keadaan DOM saat ia mulai: posisi
 * kotak, teks, dan area gambar. Karena itu halaman harus benar-benar siap
 * sebelum animasinya dipicu, dan yang menentukannya ada di sini.
 */

/** Batas tunggu gambar, milidetik. Lewat dari ini halaman dianggap cukup siap. */
const BATAS_TUNGGU_GAMBAR_MS = 4000;

/** Satu gambar dianggap siap bila sudah selesai DAN punya ukuran nyata. */
function gambarSiap(gambar: HTMLImageElement): boolean {
  return gambar.complete && gambar.naturalWidth > 0;
}

/**
 * Tunggu sampai seluruh gambar di halaman selesai dimuat.
 *
 * KENAPA INI PENTING UNTUK ANIMASI INI
 *   Gambar yang belum selesai dimuat belum punya ukuran, sehingga area foto
 *   gedung dan sembilan sertifikat akan terekam sebagai kotak kosong — lalu
 *   kawanan kursor "membangun" halaman yang salah.
 *
 * KENAPA ADA BATAS WAKTU
 *   Satu gambar yang gagal dimuat tidak boleh menahan animasi selamanya.
 *   Setelah batas lewat, halaman dianggap cukup siap dan animasi tetap jalan;
 *   lebih baik satu area kosong daripada pembuka yang tidak pernah muncul.
 *
 * KENAPA `naturalWidth > 0` DIPERIKSA, BUKAN `complete` SAJA
 *   `complete` juga bernilai `true` untuk gambar yang gagal dimuat. Tanpa
 *   pemeriksaan ukuran, gambar rusak akan dianggap siap dan terekam kosong.
 */
export async function tungguGambarSiap(): Promise<void> {
  const tunggu = async (): Promise<void> => {
    const belum = [...document.images].filter((g) => !gambarSiap(g));
    if (belum.length === 0) return;

    await Promise.all(
      belum.map(
        (g) =>
          new Promise<void>((selesai) => {
            // `once` supaya pendengar tidak menumpuk bila gambar dipakai ulang.
            g.addEventListener("load", () => selesai(), { once: true });
            g.addEventListener("error", () => selesai(), { once: true });
          }),
      ),
    );
  };

  const batas = new Promise<void>((selesai) => {
    globalThis.setTimeout(selesai, BATAS_TUNGGU_GAMBAR_MS);
  });

  await Promise.race([tunggu(), batas]);
}

/**
 * Tunggu dua bingkai.
 *
 * KENAPA PERLU
 *   Setelah React merender panel, perubahan itu belum tentu sudah menyentuh
 *   layar. Dua bingkai memberi peramban satu kesempatan penuh untuk menata dan
 *   menggambar, sehingga animasi merekam halaman yang sudah jadi — bukan
 *   halaman yang masih setengah tata letak.
 */
export function duaBingkai(): Promise<void> {
  return new Promise((selesai) => {
    requestAnimationFrame(() => requestAnimationFrame(() => selesai()));
  });
}
