import type { Metadata, Viewport } from "next";
import { headers } from "next/headers";

import "./globals.css";
import { THEME_BOOTSTRAP_SCRIPT } from "@/domain/theme";
import { Aurora } from "@/presentation/components/aurora";

export const metadata: Metadata = {
  title: "SIPERDATA — FAQ Interaktif Pendampingan Peradilan",
  description:
    "Layanan FAQ interaktif berbasis Natural Language Processing (TF-IDF + Random Forest) untuk pendampingan awal proses peradilan bagi masyarakat.",
  keywords: [
    "FAQ peradilan",
    "pendampingan hukum",
    "NLP",
    "TF-IDF",
    "Random Forest",
    "bantuan hukum",
  ],
  authors: [{ name: "Halida" }],
  icons: {
    icon: [
      { url: "/icon-32.png", sizes: "32x32", type: "image/png" },
      { url: "/icon-192.png", sizes: "192x192", type: "image/png" },
      { url: "/icon-512.png", sizes: "512x512", type: "image/png" },
    ],
    apple: [{ url: "/apple-touch-icon.png", sizes: "180x180" }],
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  /* Warna bilah peramban mengikuti tema, agar tidak ada pita gelap di atas
     halaman terang pada perangkat seluler. */
  themeColor: [
    { media: "(prefers-color-scheme: dark)", color: "#070b18" },
    { media: "(prefers-color-scheme: light)", color: "#f7f4ec" },
  ],
};

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // Nonce CSP dibuat oleh `src/middleware.ts` dan diteruskan lewat header
  // permintaan. Skrip tema di bawah WAJIB memakai nonce ini: tanpa itu, CSP
  // memblokirnya, dan halaman sempat dilukis dengan tema terang sebelum React
  // hidup — kedipan putih yang justru alasan skrip ini ada.
  //
  // `headers()` membuat layout ini dinamis (dirender per permintaan). Itu
  // memang harga yang dibayar untuk nonce; tanpa nonce, CSP-nya harus
  // `'unsafe-inline'` yang praktis tidak melindungi apa pun.
  const nonce = (await headers()).get("x-nonce") ?? undefined;

  return (
    <html lang="id" suppressHydrationWarning>
      <head>
        {/* Dijalankan sebelum React hidup: memasang tema pada <html> sehingga
            halaman tidak sempat dilukis dengan tema yang salah. */}
        <script nonce={nonce} dangerouslySetInnerHTML={{ __html: THEME_BOOTSTRAP_SCRIPT }} />
      </head>
      <body className="min-h-dvh antialiased">
        <Aurora />
        {/* Jangkar menuju wadah panel, bukan ke kotak tanya: panel Konsultasi
            belum tentu yang sedang tampil, dan melompat ke elemen tersembunyi
            membuat fokus keyboard hilang dari pandangan. */}
        <a
          href="#panel-isi"
          className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-brand-500 focus:px-4 focus:py-2 focus:text-sm focus:text-brand-ink"
        >
          Lompat ke isi halaman
        </a>
        {children}
      </body>
    </html>
  );
}
