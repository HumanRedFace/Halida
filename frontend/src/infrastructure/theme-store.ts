/**
 * Lapisan infrastructure — sumber kebenaran tema untuk React.
 *
 * Bentuknya store eksternal (bukan state komponen) karena tema hidup di dua
 * tempat yang bukan milik React: atribut `data-theme` pada <html> yang dipasang
 * skrip bootstrap, dan preferensi sistem operasi. Dengan useSyncExternalStore,
 * React membaca nilai itu apa adanya tanpa perlu menyalinnya ke state lewat
 * effect — pola yang memicu render ganda dan ditolak aturan lint.
 */

import { isTheme, oppositeTheme, resolveInitialTheme, type Theme } from "@/domain/theme";
import { persistTheme, readStoredTheme } from "./theme-storage";

const LIGHT_QUERY = "(prefers-color-scheme: light)";

type Listener = () => void;
const listeners = new Set<Listener>();

function prefersLight(): boolean {
  return globalThis.matchMedia?.(LIGHT_QUERY).matches ?? false;
}

/** Tema yang sedang berlaku, dibaca dari atribut yang dipasang bootstrap. */
function currentTheme(): Theme {
  const attribute = document.documentElement.getAttribute("data-theme");
  return isTheme(attribute) ? attribute : resolveInitialTheme(readStoredTheme(), prefersLight());
}

function applyTheme(theme: Theme): void {
  document.documentElement.setAttribute("data-theme", theme);
}

function emit(): void {
  listeners.forEach((listener) => listener());
}

export function subscribeTheme(listener: Listener): () => void {
  listeners.add(listener);

  // Selama pengguna belum memilih sendiri, perubahan setelan sistem diikuti
  // secara langsung — tanpa ini, halaman hanya benar pada saat dimuat.
  const query = globalThis.matchMedia?.(LIGHT_QUERY);
  const onSystemChange = () => {
    if (readStoredTheme() === null) {
      applyTheme(prefersLight() ? "light" : "dark");
      emit();
    }
  };
  query?.addEventListener("change", onSystemChange);

  return () => {
    listeners.delete(listener);
    query?.removeEventListener("change", onSystemChange);
  };
}

export function getThemeSnapshot(): Theme {
  return currentTheme();
}

/** Nilai saat dirender di server: tema bawaan, sebelum preferensi diketahui. */
export function getServerThemeSnapshot(): Theme {
  return "dark";
}

export function setTheme(theme: Theme): void {
  applyTheme(theme);
  persistTheme(theme);
  emit();
}

export function flipTheme(theme: Theme): void {
  setTheme(oppositeTheme(theme));
}
