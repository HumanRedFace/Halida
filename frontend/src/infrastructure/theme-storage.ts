/**
 * Lapisan infrastructure — penyimpanan preferensi tema.
 * Satu-satunya berkas yang boleh menyentuh localStorage.
 */

import { isTheme, THEME_STORAGE_KEY, type Theme } from "@/domain/theme";

/** Membaca tema tersimpan; null bila belum ada atau nilainya rusak. */
export function readStoredTheme(): Theme | null {
  try {
    const raw = globalThis.localStorage.getItem(THEME_STORAGE_KEY);
    return isTheme(raw) ? raw : null;
  } catch {
    // Mode privat / penyimpanan diblokir: perlakukan sebagai "belum memilih".
    return null;
  }
}

/** Menyimpan pilihan pengguna. Gagal menyimpan tidak boleh menjatuhkan UI. */
export function persistTheme(theme: Theme): void {
  try {
    globalThis.localStorage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // Diabaikan dengan sengaja: tema tetap berlaku untuk sesi ini.
  }
}
