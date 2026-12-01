/**
 * Infrastructure — suara mesin Swarm Rebuild.
 *
 * Mesin memakai Web Audio untuk menirukan bunyi papan ketik dan alat gambar
 * saat kawasannya bekerja. Semua yang berhubungan dengan itu ada di sini:
 * menyalakan pilihannya, membuka blokir peramban, dan memberi tahu pengunjung
 * bila audionya masih tertahan.
 */

import { mesinSwarm } from "./mesin-swarm";

/**
 * Pastikan suara menyala dan tidak tertahan peramban.
 *
 * DUA HAL YANG BERBEDA, DAN KEDUANYA PERLU
 *   1. `setOn(true)` — pilihan pengguna di dalam mesin. Sejak awal `swarm.js`
 *      sudah menyalakannya (`soundPref = true`), tetapi tombol M dan tombol
 *      speaker bisa mematikannya dan pilihan itu bertahan di variabel modul.
 *      Memanggil `setOn(true)` memastikan animasi berikutnya tetap bersuara.
 *
 *   2. `resume()` — izin peramban. Kebijakan autoplay Chrome/Safari melarang
 *      audio berbunyi sebelum ada interaksi pengguna (klik, ketukan, tombol).
 *      `AudioContext` yang dibuat tanpa interaksi berstatus "suspended", dan
 *      tidak ada kode yang bisa memaksa statusnya menjadi "running" tanpa
 *      interaksi itu. Yang bisa dilakukan: memanggil `resume()` pada setiap
 *      kesempatan — saat animasi mulai, dan saat pengguna menyentuh halaman.
 *
 * KENAPA DIPANGGIL BERULANG, BUKAN SEKALI
 *   `resume()` pada konteks yang masih "suspended" tidak berefek. Ia baru
 *   berhasil setelah interaksi terjadi. Jadi pendengar dipasang sekali dan
 *   dilepas sendiri setelah suara benar-benar berbunyi — supaya tidak ada
 *   pendengar yang tertinggal di halaman.
 */
export function nyalakanSuaraSwarm(): () => void {
  const suara = mesinSwarm()?.app?.sfx;
  if (!suara) return () => undefined;

  // Pilihan mesin: selalu nyala.
  try {
    suara.setOn(true);
  } catch {
    // Mesin sudah dibongkar; tidak ada yang perlu dilakukan.
  }

  const lepas = (): void => {
    for (const jenis of JENIS_SENTUHAN) document.removeEventListener(jenis, coba, true);
  };

  const coba = (): void => {
    const s = mesinSwarm()?.app?.sfx;
    if (!s) {
      lepas();
      return;
    }
    try {
      s.resume();
    } catch {
      // Konteks sudah ditutup.
    }
    // Berhenti mendengarkan begitu audio benar-benar berjalan.
    if (!s.blocked) lepas();
  };

  for (const jenis of JENIS_SENTUHAN) document.addEventListener(jenis, coba, true);

  // Satu percobaan langsung: bila halaman sudah pernah disentuh sebelumnya,
  // audio bisa langsung berbunyi tanpa menunggu sentuhan berikutnya.
  coba();

  tampilkanPetunjukSuara(() => mesinSwarm()?.app?.sfx?.blocked === true);

  return lepas;
}

/** Kejadian yang oleh peramban dihitung sebagai interaksi pengguna. */
const JENIS_SENTUHAN = ["pointerdown", "keydown", "touchstart", "click"] as const;

/**
 * Tampilkan banner "ketuk untuk menyalakan suara" selama audio masih tertahan.
 *
 * KENAPA PERLU, PADAHAL MESIN SUDAH PUNYA TOMBOLNYA
 *   Tombol speaker mesin berada di toolbar animasi. Toolbar itu bisa
 *   disembunyikan, dan label "Tap for sound" hanya muncul setelah pembaruan
 *   toolbar berikutnya. Pengunjung yang melihat animasi tanpa suara akan
 *   menyimpulkan efeknya rusak — itu keluhan yang sebenarnya bukan bug, tetapi
 *   tetap merugikan. Banner ini menjelaskan keadaannya dalam bahasa manusia.
 *
 * KENAPA HANYA MUNCUL BILA TERTAHAN
 *   Kalau audionya sudah boleh berbunyi (pengunjung pernah berinteraksi dengan
 *   situs ini), tidak ada yang perlu dijelaskan. Menampilkan banner saat suara
 *   sudah jalan justru mengganggu.
 */
function tampilkanPetunjukSuara(masihTertahan: () => boolean): void {
  if (document.getElementById(ID_BANNER)) return;

  const banner = document.createElement("div");
  banner.id = ID_BANNER;
  banner.setAttribute("role", "status");
  banner.textContent = "Ketuk di mana saja untuk menyalakan suara";
  Object.assign(banner.style, GAYA_BANNER);
  document.body.appendChild(banner);

  const buang = (): void => {
    banner.style.opacity = "0";
    globalThis.setTimeout(() => banner.remove(), 260);
  };

  // Muncul hanya bila benar-benar tertahan — diperiksa setelah satu bingkai,
  // karena `sfx` baru ada setelah mesin dipasang.
  requestAnimationFrame(() => {
    if (masihTertahan()) banner.style.opacity = "1";
    else banner.remove();
  });

  // Hilang pada sentuhan pertama, apa pun hasilnya: kalau audionya berhasil
  // dibuka, pesannya sudah tidak berlaku.
  const tutup = (): void => {
    for (const jenis of JENIS_SENTUHAN) document.removeEventListener(jenis, tutup, true);
    buang();
  };
  for (const jenis of JENIS_SENTUHAN) document.addEventListener(jenis, tutup, true);
}

/** Id elemen, dipakai juga untuk mencegah banner ganda. */
const ID_BANNER = "petunjuk-suara-swarm";

/**
 * Gaya banner.
 *
 * Ditulis sebagai objek, bukan kelas CSS, karena elemen ini dibuat di luar
 * React dan hanya boleh ada selama beberapa detik. Menaruhnya di `globals.css`
 * berarti gayanya ikut termuat di semua halaman untuk elemen yang jarang muncul.
 */
const GAYA_BANNER: Partial<CSSStyleDeclaration> = {
  position: "fixed",
  left: "50%",
  bottom: "76px",
  transform: "translateX(-50%)",
  zIndex: "2147483647",
  padding: "10px 18px",
  borderRadius: "999px",
  background: "rgba(17,24,39,0.92)",
  color: "#fff",
  font: "500 13px/1.4 ui-sans-serif, system-ui, sans-serif",
  boxShadow: "0 8px 24px rgba(0,0,0,0.28)",
  pointerEvents: "none",
  transition: "opacity 220ms ease",
  opacity: "0",
};
