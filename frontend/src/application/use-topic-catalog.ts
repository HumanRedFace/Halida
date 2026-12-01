/**
 * Lapisan application — hook katalog topik, status layanan, dan metrik model.
 *
 * Kenapa metrik diambil di sini, bukan di panelnya sendiri?
 *   Katalog, status, dan metrik dibaca sekali saat halaman dimuat. Mengambilnya
 *   terpisah berarti tiga siklus muat dan tiga tempat menangani galat. Di sini
 *   ketiganya berbagi satu keadaan `loading` dan satu jalur galat.
 */

"use client";

import { useCallback, useEffect, useState } from "react";

import type { ModelMetrics, ServiceHealth, TopicCatalog } from "@/domain/models";
import { fetchHealth, fetchMetrics, fetchTopics } from "@/infrastructure/api-client";

interface CatalogState {
  readonly catalog: TopicCatalog | null;
  readonly health: ServiceHealth | null;
  readonly metrics: ModelMetrics | null;
  readonly loading: boolean;
  readonly error: string | null;
  readonly reload: () => void;
}

export function useTopicCatalog(): CatalogState {
  const [catalog, setCatalog] = useState<TopicCatalog | null>(null);
  const [health, setHealth] = useState<ServiceHealth | null>(null);
  const [metrics, setMetrics] = useState<ModelMetrics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState(0);

  const reload = useCallback(() => setReloadToken((token) => token + 1), []);

  useEffect(() => {
    let cancelled = false;

    async function load() {
      try {
        // `fetchMetrics` mengembalikan null (bukan melempar) bila artefak metrik
        // belum ada: katalog dan status tetap harus tampil meski panel Metrik
        // belum punya angka.
        const [nextCatalog, nextHealth, nextMetrics] = await Promise.all([
          fetchTopics(),
          fetchHealth(),
          fetchMetrics(),
        ]);
        if (cancelled) return;
        setCatalog(nextCatalog);
        setHealth(nextHealth);
        setMetrics(nextMetrics);
        setError(null);
      } catch (caught) {
        if (cancelled) return;
        setError(caught instanceof Error ? caught.message : "Gagal memuat katalog topik.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [reloadToken]);

  return { catalog, health, metrics, loading, error, reload };
}
