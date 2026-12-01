/**
 * Lapisan application — hook tema.
 * Meneruskan store eksternal ke React; tidak menyimpan salinan state sendiri.
 */

"use client";

import { useCallback, useSyncExternalStore } from "react";

import {
  flipTheme,
  getServerThemeSnapshot,
  getThemeSnapshot,
  subscribeTheme,
} from "@/infrastructure/theme-store";

interface UseThemeResult {
  readonly theme: "dark" | "light";
  readonly isReady: boolean;
  readonly toggle: () => void;
}

export function useTheme(): UseThemeResult {
  const theme = useSyncExternalStore(
    subscribeTheme,
    getThemeSnapshot,
    getServerThemeSnapshot,
  );

  const toggle = useCallback(() => flipTheme(theme), [theme]);

  return { theme, isReady: true, toggle };
}
