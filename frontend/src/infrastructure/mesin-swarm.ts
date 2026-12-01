/**
 * Infrastructure — mesin Swarm Rebuild: pemuatan dan bentuk antarmukanya.
 *
 * Satu-satunya tempat yang menyentuh jaringan untuk urusan mesin ini. Lapisan
 * application memakai fungsi di sini tanpa perlu tahu bahwa skripnya dimuat
 * lewat elemen `<script>`.
 *
 * KENAPA SATU PROMISE DISIMPAN DI MODUL
 *   Ada dua pemantik: tombol di footer (enam panel punya footer sendiri) dan
 *   pemuatan otomatis saat dashboard pertama dibuka. Tanpa penyimpanan di
 *   tingkat modul, tiap pemantik menyisipkan `<script>` sendiri, mesin berjalan
 *   berkali-kali, dan snapshot saling menimpa.
 */

/** Alamat skrip. Rutenya memeriksa SHA-256 sebelum menyajikan. */
const ALAMAT_MESIN = "/api/swarm";

/**
 * Antarmuka yang dipasang `swarm.js` ke `window`.
 *
 * Hanya bagian yang dipakai proyek ini. Skripnya sendiri memasang lebih banyak
 * (`toggle`, `debug`), tetapi menyebutkannya di sini berarti mengunci bentuk
 * internal pihak ketiga yang tidak kita kendalikan.
 */
export interface MesinSwarm {
  readonly start: () => void;
  readonly stop: (reveal: boolean) => void;
  readonly app: AplikasiSwarm | null;
}

/**
 * Bagian dalam aplikasi yang dibaca proyek ini.
 *
 * Semua properti bertanda `?` karena ini bukan API resmi: `swarm.js` pihak
 * ketiga dan bentuk dalamnya bisa berubah tanpa pemberitahuan. Setiap pemakaian
 * harus siap menerima `undefined` dan tidak boleh menjatuhkan halaman.
 */
export interface AplikasiSwarm {
  /** `true` setelah kawanan selesai membangun ulang seluruh lapisan. */
  readonly complete?: boolean;
  /** Mesin suara. `on` menyala sejak awal; peramban tetap bisa memblokirnya. */
  readonly sfx?: SuaraSwarm;
  /** Mesin animasi: status pekerjaan per lapisan. */
  readonly engine?: MesinAnimasiSwarm;
}

/** Bagian mesin animasi yang dibaca proyek ini. */
export interface MesinAnimasiSwarm {
  /** Berapa lapisan yang sudah selesai digambar. */
  readonly doneCount?: number;
  /** Seluruh lapisan yang harus dibangun. Panjangnya = total lapisan. */
  readonly tasks?: readonly unknown[];
}

/** Mesin suara milik `swarm.js`. */
export interface SuaraSwarm {
  readonly on: boolean;
  /** `true` bila AudioContext ada tetapi belum diizinkan berbunyi. */
  readonly blocked: boolean;
  readonly setOn: (on: boolean) => void;
  readonly resume: () => void;
}

// Promise pemuatan disimpan agar pemanggilan kedua tidak mengunduh ulang.
let pemuatan: Promise<void> | null = null;

/** Mesin yang sudah terpasang di halaman, bila ada. */
export function mesinSwarm(): MesinSwarm | undefined {
  return (globalThis as unknown as { __swarmRebuild?: MesinSwarm }).__swarmRebuild;
}

/**
 * Muat mesin sekali.
 *
 * Skrip disisipkan sebagai elemen `<script>`, bukan `import()`. `swarm.js`
 * adalah skrip lama yang menempelkan dirinya ke `window` dan langsung berjalan
 * saat dieksekusi; ia bukan modul ES dan tidak mengekspor apa pun. `import()`
 * akan memperlakukannya sebagai modul lalu gagal tanpa pesan yang jelas.
 *
 * Skrip itu MENJALANKAN DIRINYA SENDIRI begitu termuat (`start()` di akhir
 * berkasnya). Karena itu jangan memanggil `start()` lagi setelah fungsi ini
 * selesai — dan jangan memanggilnya sebelum halaman siap, karena yang direkam
 * adalah keadaan halaman pada saat itu.
 */
export function muatMesinSwarm(): Promise<void> {
  if (pemuatan) return pemuatan;

  pemuatan = new Promise<void>((selesai, gagal) => {
    const skrip = document.createElement("script");
    skrip.src = ALAMAT_MESIN;
    skrip.async = true;
    skrip.onload = () => selesai();
    skrip.onerror = () => {
      // Pemuatan gagal tidak boleh disimpan; kalau disimpan, percobaan
      // berikutnya akan memakai promise yang sudah ditolak selamanya.
      pemuatan = null;
      gagal(new Error("Mesin Swarm Rebuild gagal dimuat."));
    };
    document.body.appendChild(skrip);
  });

  return pemuatan;
}
