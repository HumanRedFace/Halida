/**
 * Lapisan domain — tema tampilan.
 * Aturan murni: tidak menyentuh DOM, localStorage, atau React.
 */

export type Theme = "dark" | "light";

export const THEME_STORAGE_KEY = "siperdata:theme";

/** Tema bawaan bila pengguna belum pernah memilih dan sistem tidak memberi petunjuk. */
export const DEFAULT_THEME: Theme = "dark";

export function isTheme(value: unknown): value is Theme {
  return value === "dark" || value === "light";
}

/** Kebalikan tema — dipakai tombol sebagai satu-satunya aksi. */
export function oppositeTheme(theme: Theme): Theme {
  return theme === "dark" ? "light" : "dark";
}

/**
 * Pilih tema awal. Urutan prioritas: pilihan tersimpan → preferensi sistem →
 * bawaan. Pilihan tersimpan didahulukan karena pengguna yang pernah menekan
 * tombol tentu lebih tahu daripada setelan sistem.
 */
export function resolveInitialTheme(
  stored: string | null,
  prefersLight: boolean,
): Theme {
  if (isTheme(stored)) {
    return stored;
  }
  return prefersLight ? "light" : DEFAULT_THEME;
}

/**
 * Skrip yang disisipkan ke <head> dan dijalankan SEBELUM halaman dilukis.
 *
 * Tanpa ini, halaman sempat dilukis dengan tema gelap lalu berkedip ke tema
 * terang pilihan pengguna. Karena berjalan sebelum React hidup, skrip ini
 * sengaja ditulis sebagai string mandiri tanpa impor.
 */
export const THEME_BOOTSTRAP_SCRIPT = `(function(){try{
var k="${THEME_STORAGE_KEY}",s=localStorage.getItem(k);
var t=(s==="dark"||s==="light")?s:(window.matchMedia("(prefers-color-scheme: light)").matches?"light":"dark");
document.documentElement.setAttribute("data-theme",t);
}catch(e){
document.documentElement.setAttribute("data-theme","dark");
}})();`;
