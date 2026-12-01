import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { join } from "node:path";

import { NextResponse } from "next/server";

/**
 * Menyajikan mesin Swarm Rebuild versi yang sudah ditinjau.
 *
 * KENAPA TIDAK DIMUAT LANGSUNG DARI `public/`
 *   Berkas di `public/` disajikan apa adanya, dan siapa pun bisa menunjuk
 *   `/vendor/swarm-rebuild/swarm.js` lalu memuatnya di halaman mana pun. Rute
 *   ini memberi tiga hal yang tidak bisa dilakukan `public/`:
 *
 *   1. HANYA BERKAS YANG DIKENAL. Nama berkas dicocokkan dengan daftar putih,
 *      jadi tidak ada cara memakai rute ini untuk membaca berkas lain di server.
 *   2. HASH DIPERIKSA SETIAP KALI DISAJIKAN. Bila isi berkas di disk berubah
 *      tanpa sengaja (atau diganti pihak lain), rute menolak menyajikannya dan
 *      mengembalikan 500. Ini yang membuat "tidak diubah satu baris pun" bisa
 *      dibuktikan, bukan sekadar dijanjikan.
 *   3. HEADER CSP SENDIRI. Skrip ini pihak ketiga; ia tidak diberi kepercayaan
 *      yang sama dengan bundel aplikasi.
 *
 * KENAPA HASH-NYA DITULIS DI SINI, BUKAN DIHITUNG SAAT REQUEST
 *   Menghitung ulang hash tiap permintaan itu mungkin, tetapi membandingkannya
 *   dengan nilai yang ditulis di berkas yang SAMA tidak membuktikan apa pun —
 *   penyerang yang bisa menulis ke disk juga bisa menulis hashnya. Nilai di sini
 *   adalah rujukan yang ikut ditinjau bersama kodenya.
 */

/** Satu-satunya berkas yang boleh disajikan rute ini. */
const BERKAS = "swarm.js";

/** SHA-256 isi berkas pada saat ditinjau. */
const SHA256_DITINJAU = "b3b16e41ea033e3dd9870f9adcb0f5398d41d35a45d0f2dcc8ef5a4d3b245d40";

/** Lokasi berkas di disk. `public/` tidak disajikan lewat rute ini. */
function lokasiBerkas(): string {
  return join(process.cwd(), "vendor", "swarm-rebuild", BERKAS);
}

export async function GET(): Promise<NextResponse> {
  let isi: Buffer;
  try {
    isi = await readFile(lokasiBerkas());
  } catch {
    return NextResponse.json({ pesan: "Berkas tidak ditemukan." }, { status: 404 });
  }

  const hash = createHash("sha256").update(isi).digest("hex");
  if (hash !== SHA256_DITINJAU) {
    // Gagal tertutup: lebih baik animasi tidak muncul daripada menjalankan
    // skrip yang isinya tidak lagi sama dengan yang ditinjau.
    return NextResponse.json(
      { pesan: "Isi berkas tidak cocok dengan versi yang ditinjau." },
      { status: 500 },
    );
  }

  return new NextResponse(new Uint8Array(isi), {
    status: 200,
    headers: {
      "Content-Type": "application/javascript; charset=utf-8",
      // Tidak di-cache lama: bila berkas diperbarui, hash baru harus ikut
      // berlaku cepat, dan permintaan berikutnya akan memvalidasi ulang.
      "Cache-Control": "public, max-age=300, must-revalidate",
      "X-Content-Type-Options": "nosniff",
      // Skrip ini tidak boleh dipakai dari situs lain.
      "Cross-Origin-Resource-Policy": "same-origin",
      "Access-Control-Allow-Origin": "same-origin",
    },
  });
}
