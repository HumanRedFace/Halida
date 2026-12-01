/**
 * Presentasi — navigasi atas berbasis irisan dashboard.
 *
 * Kenapa tombol, bukan tautan `#anchor`?
 *   Tautan jangkar memindahkan pandangan ke bagian lain pada dokumen yang sama,
 *   sehingga halaman tetap panjang dan pengguna tetap harus menggulir. Di sini
 *   setiap menu MENGGANTI isi panel, bukan menggulir ke sana. Tinggi halaman
 *   tetap satu layar.
 *
 * Kenapa `aria-current` dan bukan hanya warna aktif?
 *   Penanda visual saja tidak terbaca pembaca layar. `aria-current="page"`
 *   memberi tahu panel mana yang sedang ditampilkan tanpa mengandalkan warna.
 *
 * KENAPA MENU PENUH HANYA MUNCUL SEJAK `md`, DAN HAMBURGER DI BAWAHNYA
 *   Enam menu teks pernah dipaksa muat di 320 px dengan memendekkan labelnya
 *   ("Dasbor", "Tanya", "Cara", "Info"). Enam menu itu memang muat secara
 *   geometris, tetapi hasilnya baris label setengah kata yang berdempetan
 *   dengan tombol tema — terbaca sebagai baris yang penuh sesak, bukan menu.
 *   Di bawah 768 px kini dipakai satu tombol garis-tiga di KIRI toggle tema.
 *   Menu lengkap tetap tampil utuh sejak 768 px ke atas.
 */

"use client";

import { AnimatePresence, motion, useScroll, useTransform } from "motion/react";
import { useEffect, useRef, useState } from "react";

import type { PanelId, PanelNavigation } from "@/application/use-panel-navigation";
import type { Theme } from "@/domain/theme";
import { BrandMark } from "@/presentation/components/brand-mark";
import { ThemeToggle } from "@/presentation/components/theme-toggle";
import { cn } from "@/lib/id";

/**
 * Urutan menu mengikuti alur kunjungan: kenali instansinya (Dashboard), tanya
 * (Konsultasi), telusuri (Topik), pahami (Cara Kerja), nilai (Metrik), lalu
 * batas tanggung jawabnya (Tentang).
 */
const NAV_ITEMS: readonly { id: PanelId; label: string; ringkas: string }[] = [
  { id: "dashboard", label: "Dashboard", ringkas: "Profil instansi, biodata, dan sertifikasi" },
  { id: "konsultasi", label: "Konsultasi", ringkas: "Tanya asisten dalam bahasa sehari-hari" },
  { id: "topik", label: "Topik", ringkas: "Telusuri pertanyaan yang sering diajukan" },
  { id: "cara-kerja", label: "Cara Kerja", ringkas: "Alur jawaban dari pertanyaan ke rujukan" },
  { id: "metrik", label: "Metrik", ringkas: "Kinerja model dan kesehatan layanan" },
  { id: "tentang", label: "Tentang", ringkas: "Batas tanggung jawab dan sumber data" },
];

interface NavBarProps {
  readonly theme: Theme;
  readonly onToggleTheme: () => void;
  readonly themeReady: boolean;
  readonly navigation: PanelNavigation;
}

/**
 * Menu gulir untuk layar sempit.
 *
 * Dibuka dari tombol garis-tiga, ditutup dengan Escape, klik di luar, atau
 * setelah memilih menu. `aria-expanded` dan `aria-controls` dipasang supaya
 * pembaca layar tahu tombol ini membuka apa.
 */
function MenuSempit({
  terbuka,
  onTutup,
  navigation,
}: {
  readonly terbuka: boolean;
  readonly onTutup: () => void;
  readonly navigation: PanelNavigation;
}) {
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!terbuka) return;

    function saatTombol(event: KeyboardEvent) {
      if (event.key === "Escape") {
        event.preventDefault();
        onTutup();
      }
    }
    function saatKlikLuar(event: PointerEvent) {
      if (!panelRef.current?.contains(event.target as Node)) onTutup();
    }

    document.addEventListener("keydown", saatTombol);
    // `pointerdown` didengar pada fase tangkap: klik pada tombol garis-tiga
    // sendiri harus diabaikan, kalau tidak menu tertutup lalu langsung terbuka.
    document.addEventListener("pointerdown", saatKlikLuar);
    return () => {
      document.removeEventListener("keydown", saatTombol);
      document.removeEventListener("pointerdown", saatKlikLuar);
    };
  }, [terbuka, onTutup]);

  return (
    <AnimatePresence>
      {terbuka ? (
        <motion.div
          ref={panelRef}
          id="menu-sempit"
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.2, ease: [0.22, 1, 0.36, 1] }}
          className="absolute inset-x-3 top-[calc(100%+0.25rem)] z-50 overflow-hidden rounded-2xl border border-line-strong bg-surface-1/97 p-1.5 shadow-panel backdrop-blur-xl md:hidden"
        >
          <ul className="flex flex-col">
            {NAV_ITEMS.map((item) => {
              const aktif = navigation.active === item.id;
              return (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => {
                      navigation.go(item.id);
                      onTutup();
                    }}
                    aria-current={aktif ? "page" : undefined}
                    className={cn(
                      "flex w-full flex-col items-start gap-0.5 rounded-xl px-3 py-2.5 text-left transition-colors",
                      aktif
                        ? "bg-surface-3/70 text-text-primary"
                        : "text-text-secondary hover:bg-surface-3/45 hover:text-text-primary",
                    )}
                  >
                    <span className="flex w-full items-center justify-between text-[13px] font-semibold">
                      {item.label}
                      {aktif ? (
                        <span className="font-mono text-[9px] uppercase tracking-[0.16em] text-gold-400">
                          aktif
                        </span>
                      ) : null}
                    </span>
                    <span className="text-[11px] font-normal leading-snug text-text-tertiary">
                      {item.ringkas}
                    </span>
                  </button>
                </li>
              );
            })}
          </ul>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}

export function NavBar({ theme, onToggleTheme, themeReady, navigation }: NavBarProps) {
  const [menuTerbuka, setMenuTerbuka] = useState(false);
  const { scrollY } = useScroll();
  const background = useTransform(
    scrollY,
    [0, 120],
    [
      "color-mix(in oklab, var(--color-surface-base) 0%, transparent)",
      "color-mix(in oklab, var(--color-surface-1) 86%, transparent)",
    ],
  );
  const borderColor = useTransform(
    scrollY,
    [0, 120],
    [
      "color-mix(in oklab, var(--color-line-strong) 0%, transparent)",
      "var(--color-line-subtle)",
    ],
  );

  // Menu sempit menutup dirinya sendiri lewat `onTutup` setiap kali sebuah
  // menu dipilih, jadi tidak perlu efek yang memantau `navigation.active`.
  // Efek seperti itu juga dilarang aturan lint proyek ini: memanggil setState
  // di dalam efek memicu render berantai untuk hal yang sudah ditangani
  // penangan peristiwa.

  return (
    <motion.header
      style={{ backgroundColor: background, borderBottomColor: borderColor }}
      className="sticky top-0 z-40 border-b px-3 backdrop-blur-xl sm:px-6"
    >
      <nav className="relative mx-auto flex h-[4.25rem] w-full max-w-6xl items-center justify-between gap-2">
        <button
          type="button"
          onClick={() => navigation.go("dashboard")}
          className="flex min-h-11 shrink-0 items-center transition-opacity hover:opacity-85"
          aria-label="SIPERDATA — kembali ke Dashboard"
        >
          <BrandMark />
        </button>

        {/* Menu penuh: hanya sejak 768 px. Di bawah itu, label setengah kata
            hanya menghasilkan baris yang penuh sesak (lihat catatan berkas). */}
        <ul className="hidden flex-1 items-center justify-end gap-0.5 md:flex">
          {NAV_ITEMS.map((item) => {
            const aktif = navigation.active === item.id;
            return (
              <li key={item.id} className="shrink-0">
                <button
                  type="button"
                  onClick={() => navigation.go(item.id)}
                  aria-current={aktif ? "page" : undefined}
                  aria-label={item.label}
                  className={cn(
                    "relative inline-flex min-h-11 items-center rounded-full px-2.5 text-[12px] font-medium transition-colors duration-300 lg:px-3",
                    aktif
                      ? "text-text-primary"
                      : "text-text-secondary hover:bg-surface-3/50 hover:text-text-primary",
                  )}
                >
                  {aktif && (
                    <motion.span
                      layoutId="nav-pil"
                      transition={{ type: "spring", stiffness: 420, damping: 34 }}
                      className="absolute inset-0 -z-10 rounded-full bg-surface-3/70 ring-1 ring-inset ring-line-subtle"
                    />
                  )}
                  {item.label}
                </button>
              </li>
            );
          })}
        </ul>

        {/* Kelompok kanan: hamburger DULU, baru toggle tema.
            Urutan ini yang diminta: saat layar menyempit, garis tiga berada di
            samping toggle — bukan menggantikan posisinya. */}
        <div className="flex shrink-0 items-center gap-1">
          <button
            type="button"
            onClick={() => setMenuTerbuka((kini) => !kini)}
            aria-expanded={menuTerbuka}
            aria-controls="menu-sempit"
            aria-label={menuTerbuka ? "Tutup menu navigasi" : "Buka menu navigasi"}
            className="grid h-11 w-11 place-items-center rounded-full border border-line-subtle text-text-secondary transition-colors hover:bg-surface-3/50 hover:text-text-primary md:hidden"
          >
            {/* Dua keadaan digambar dengan tiga garis yang sama: saat terbuka,
                garis atas dan bawah berputar menjadi silang. Ini isyarat
                "tutup" yang lebih jelas daripada garis tiga yang statis. */}
            <span className="relative block h-3.5 w-4.5">
              <motion.span
                animate={menuTerbuka ? { rotate: 45, y: 6.25 } : { rotate: 0, y: 0 }}
                transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
                className="absolute left-0 top-0 block h-[1.5px] w-full origin-center rounded-full bg-current"
              />
              <motion.span
                animate={menuTerbuka ? { opacity: 0, scaleX: 0.4 } : { opacity: 1, scaleX: 1 }}
                transition={{ duration: 0.16 }}
                className="absolute left-0 top-1/2 block h-[1.5px] w-full -translate-y-1/2 rounded-full bg-current"
              />
              <motion.span
                animate={menuTerbuka ? { rotate: -45, y: -6.25 } : { rotate: 0, y: 0 }}
                transition={{ duration: 0.22, ease: [0.22, 1, 0.36, 1] }}
                className="absolute bottom-0 left-0 block h-[1.5px] w-full origin-center rounded-full bg-current"
              />
            </span>
          </button>

          <ThemeToggle theme={theme} onToggle={onToggleTheme} isReady={themeReady} />
        </div>

        <MenuSempit
          terbuka={menuTerbuka}
          onTutup={() => setMenuTerbuka(false)}
          navigation={navigation}
        />
      </nav>
    </motion.header>
  );
}
