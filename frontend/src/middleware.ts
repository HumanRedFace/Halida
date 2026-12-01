/**
 * Header keamanan untuk halaman web (bukan API).
 *
 * Kenapa middleware, bukan `next.config.ts`
 * -----------------------------------------
 * `headers()` di next.config bisa mengirim CSP statis, tetapi CSP statis untuk
 * Next.js hampir selalu berakhir dengan `'unsafe-inline'` pada `script-src` —
 * dan begitu itu ditulis, CSP praktis berhenti melindungi dari XSS: penyerang
 * cukup menyisipkan skrip inline dan peramban akan menjalankannya.
 *
 * Karena itu nonce dipakai: setiap permintaan mendapat nilai acak baru, dan
 * hanya skrip yang membawa nonce itu yang boleh berjalan. Skrip yang disisipkan
 * penyerang tidak akan pernah tahu nilai nonce-nya.
 *
 * Satu kompromi yang harus disebut terus terang: `style-src` masih
 * `'unsafe-inline'`. Tailwind dan Next menulis gaya lewat atribut `style`
 * (termasuk `--masuk-delay` untuk animasi masuk), dan menegakkannya dengan
 * nonce pada `style-src` akan memaksa penulisan ulang seluruh animasi menjadi
 * kelas statis. Risiko XSS lewat CSS jauh lebih kecil daripada lewat skrip,
 * jadi ini dipilih sadar — bukan karena terlewat.
 */

import { NextResponse, type NextRequest } from "next/server";

/** Alamat API yang boleh dihubungi dari peramban (`connect-src`). */
function alamatApi(): string[] {
  const dasar = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8010";
  const hasil = new Set<string>([dasar]);
  try {
    // Bentuk WebSocket dari alamat yang sama, dipakai HMR saat pengembangan.
    const url = new URL(dasar);
    hasil.add(`${url.protocol === "https:" ? "wss" : "ws"}://${url.host}`);
  } catch {
    // Alamat tidak valid: biarkan apa adanya; CSP akan menolaknya, dan itu
    // memang yang seharusnya terjadi.
  }
  return Array.from(hasil);
}

function bangunCsp(nonce: string): string {
  const pengembangan = process.env.NODE_ENV !== "production";

  const arahan: Record<string, string[]> = {
    "default-src": ["'self'"],
    // `strict-dynamic` membuat peramban modern mengabaikan `'self'` di daftar
    // ini dan hanya mempercayai skrip yang dimuat oleh skrip ber-nonce. Itu
    // persis yang dibutuhkan Next.js: satu skrip ber-nonce memuat potongan
    // berikutnya secara dinamis.
    "script-src": [
      "'self'",
      `'nonce-${nonce}'`,
      "'strict-dynamic'",
      ...(pengembangan ? ["'unsafe-eval'"] : []),
    ],
    "style-src": ["'self'", "'unsafe-inline'"],
    "img-src": ["'self'", "data:", "blob:"],
    "font-src": ["'self'", "data:"],
    "connect-src": ["'self'", ...alamatApi(), ...(pengembangan ? ["ws:", "wss:"] : [])],
    "worker-src": ["'self'", "blob:"],
    "manifest-src": ["'self'"],
    "object-src": ["'none'"],
    "base-uri": ["'self'"],
    "form-action": ["'self'"],
    "frame-ancestors": ["'none'"],
    ...(pengembangan ? {} : { "upgrade-insecure-requests": [] }),
  };

  return Object.entries(arahan)
    .map(([nama, nilai]) => (nilai.length ? `${nama} ${nilai.join(" ")}` : nama))
    .join("; ");
}

export function middleware(request: NextRequest) {
  const nonce = Buffer.from(crypto.randomUUID()).toString("base64");
  const csp = bangunCsp(nonce);

  // Nonce diteruskan lewat header permintaan supaya `layout.tsx` bisa
  // memasukkannya ke tag <script> inline (pemasangan tema sebelum React hidup).
  const kepalaPermintaan = new Headers(request.headers);
  kepalaPermintaan.set("x-nonce", nonce);
  kepalaPermintaan.set("Content-Security-Policy", csp);

  const respons = NextResponse.next({ request: { headers: kepalaPermintaan } });
  respons.headers.set("Content-Security-Policy", csp);
  // `nosniff`: peramban tidak boleh menebak tipe berkas dari isinya.
  respons.headers.set("X-Content-Type-Options", "nosniff");
  // `DENY`: halaman ini tidak boleh dibingkai situs lain (clickjacking).
  respons.headers.set("X-Frame-Options", "DENY");
  respons.headers.set("Referrer-Policy", "strict-origin-when-cross-origin");
  respons.headers.set(
    "Permissions-Policy",
    "geolocation=(), microphone=(), camera=(), payment=(), usb=()",
  );
  respons.headers.set("Cross-Origin-Opener-Policy", "same-origin");
  return respons;
}

export const config = {
  // Jangan sisipkan header ke aset statis: tidak ada gunanya, dan CSP pada
  // berkas gambar/CSS bisa memicu peringatan konsol yang membingungkan.
  matcher: [
    {
      source: "/((?!_next/static|_next/image|favicon.ico|gambar/).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
