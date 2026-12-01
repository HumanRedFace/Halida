/**
 * Application — keadaan panel aktif dashboard.
 *
 * Kenapa irisan (slice) dan bukan scroll?
 *   Halaman lama adalah satu dokumen panjang; pengguna harus menggulir melewati
 *   seluruh isi untuk sampai ke metrik. Di sini hanya SATU panel yang tampil,
 *   sehingga perpindahan terjadi lewat menu di atas dan tinggi halaman tidak
 *   pernah melebihi satu layar.
 *
 * Kenapa `useSyncExternalStore`, bukan `useState` + `useEffect`?
 *   Hash URL adalah keadaan di luar React. Menyalinnya ke `useState` di dalam
 *   effect memicu render berantai (dan ditolak aturan `react-hooks`), sekaligus
 *   membuat dua sumber kebenaran yang bisa berbeda. `useSyncExternalStore`
 *   membaca langsung dari sumbernya, punya cadangan nilai untuk render server,
 *   dan otomatis ikut berubah saat hash berubah.
 *
 * Kenapa ada event khusus?
 *   `history.replaceState` TIDAK memicu `hashchange`. Tanpa pemberitahuan
 *   manual, tombol menu akan mengubah hash tetapi tidak mengubah panel.
 */

"use client";

import { useCallback, useSyncExternalStore } from "react";

export const PANEL_IDS = [
  "dashboard",
  "konsultasi",
  "topik",
  "cara-kerja",
  "metrik",
  "tentang",
] as const;

export type PanelId = (typeof PANEL_IDS)[number];

/**
 * Dashboard adalah halaman awal.
 *
 * Sebelumnya Konsultasi dibuka lebih dulu. Itu masuk akal ketika halaman hanya
 * berisi alat tanya, tetapi pengunjung yang belum tahu ini pengadilan mana —
 * atau apakah layanan ini resmi — langsung dihadapkan pada kotak pertanyaan
 * tanpa konteks. Dashboard memberi konteks itu lebih dahulu: siapa instansinya,
 * apa kewenangannya, dan bukti pengakuan yang dimilikinya.
 */
export const DEFAULT_PANEL: PanelId = "dashboard";

const PANEL_EVENT = "siperdata:panel";

function isPanelId(value: string): value is PanelId {
  return (PANEL_IDS as readonly string[]).includes(value);
}

/** Baca panel aktif dari hash URL. Aman dipanggil di server. */
function readPanel(): PanelId {
  if (typeof window === "undefined") return DEFAULT_PANEL;
  const hash = window.location.hash.replace("#", "");
  return isPanelId(hash) ? hash : DEFAULT_PANEL;
}

/** Nilai saat render server: selalu panel awal, agar hidrasi tidak berbeda. */
function serverPanel(): PanelId {
  return DEFAULT_PANEL;
}

function subscribe(onChange: () => void): () => void {
  window.addEventListener("hashchange", onChange);
  window.addEventListener(PANEL_EVENT, onChange);
  return () => {
    window.removeEventListener("hashchange", onChange);
    window.removeEventListener(PANEL_EVENT, onChange);
  };
}

export interface PanelNavigation {
  readonly active: PanelId;
  readonly go: (panel: PanelId) => void;
}

export function usePanelNavigation(): PanelNavigation {
  const active = useSyncExternalStore(subscribe, readPanel, serverPanel);

  const go = useCallback((panel: PanelId) => {
    window.history.replaceState(null, "", `#${panel}`);
    // Beri tahu pelanggan bahwa hash berubah lewat jalur yang tidak memicu
    // `hashchange`, sehingga menu dan isi tetap sinkron.
    window.dispatchEvent(new Event(PANEL_EVENT));
    // Kembalikan pandangan ke awal isi panel: tanpa ini, pembaca layar dan
    // pengguna keyboard tetap berada di posisi gulir panel sebelumnya.
    document.getElementById("panel-isi")?.scrollIntoView({ block: "start" });
  }, []);

  return { active, go };
}
