/**
 * Halaman utama — dashboard satu layar dengan perpindahan panel lewat menu atas.
 *
 * Kenapa irisan (satu panel tampil) dan bukan satu dokumen panjang?
 *   Halaman lama menumpuk lima bagian secara vertikal. Untuk sampai ke metrik,
 *   pengguna harus menggulir melewati hero, percakapan, dan delapan belas kartu
 *   topik. Di sini tinggi halaman tetap satu layar: menu atas MENGGANTI panel,
 *   bukan memindahkan pandangan ke bagian lain.
 *
 * Kenapa panel tetap di-mount saat tidak aktif?
 *   Riwayat percakapan harus selamat saat pengguna melirik panel Metrik lalu
 *   kembali ke Konsultasi. Membongkar komponen akan menghapus riwayat itu.
 *   Karena itu panel non-aktif disembunyikan dengan `hidden`, bukan di-unmount.
 *
 * Kenapa footer ada DI DALAM setiap panel, bukan satu bilah tetap di bawah
 *   Footer memuat alamat, jam layanan, dan kontak — enam baris yang, bila
 *   dipasang tetap, memakan ~30% layar ponsel dan mendesak panel Konsultasi
 *   yang justru ruang kerja utama. Ditempatkan di ujung isi setiap panel, ia
 *   tampil seragam di semua halaman begitu pengunjung menggulir sampai bawah,
 *   tanpa memakan ruang baca selama belum dibutuhkan.
 */

"use client";

import { useFaqChat } from "@/application/use-faq-chat";
import { usePanelNavigation, type PanelId } from "@/application/use-panel-navigation";
import { useSwarmOtomatis } from "@/application/use-swarm-otomatis";
import { useTheme } from "@/application/use-theme";
import { useTopicCatalog } from "@/application/use-topic-catalog";
import { AboutPanel } from "@/presentation/components/about-panel";
import { ChatPanel } from "@/presentation/components/chat-panel";
import { DashboardPanel } from "@/presentation/components/dashboard-panel";
import { HowItWorks } from "@/presentation/components/how-it-works";
import { LoadingOverlay } from "@/presentation/components/loading-overlay";
import { MetricsPanel } from "@/presentation/components/metrics-panel";
import { NavBar } from "@/presentation/components/nav-bar";
import { SiteFooter } from "@/presentation/components/site-footer";
import { TopicGrid } from "@/presentation/components/topic-grid";
import { cn } from "@/lib/id";

export default function HomePage() {
  const { catalog, health, metrics, loading } = useTopicCatalog();
  const { theme, isReady: themeReady, toggle: toggleTheme } = useTheme();
  const controller = useFaqChat();
  const navigation = usePanelNavigation();

  // Pembuka utama: halaman dikosongkan lalu dibangun ulang oleh kawanan kursor.
  // Hanya sekali per kunjungan (lihat penjelasan di hook-nya), dan hanya setelah
  // katalog topik serta foto selesai dimuat — kalau tidak, yang dibangun ulang
  // adalah kerangka kosong tanpa gambar.
  useSwarmOtomatis({
    panelAktif: navigation.active,
    dataSiap: !loading && (catalog?.topics.length ?? 0) > 0,
  });

  function pickTopic(question: string) {
    void controller.ask(question);
    navigation.go("konsultasi");
  }

  return (
    <div className="relative z-10 flex h-dvh flex-col overflow-hidden">
        <NavBar
          theme={theme}
          onToggleTheme={toggleTheme}
          themeReady={themeReady}
          navigation={navigation}
        />

      {/* Tinggi isi dikunci pada sisa layar setelah header. Dengan begitu
          halaman tidak pernah lebih tinggi dari satu layar; panel yang isinya
          panjang menggulir DI DALAM dirinya sendiri, sehingga menu atas tetap
          terlihat dan halaman tidak ikut bergeser.

          Kenapa tidak ada `max-w-6xl` di sini?
            Batas 1152px menyisakan ~190px kosong di kiri dan kanan pada layar
            lebar. Panel Konsultasi adalah ruang kerja utama, jadi ia memakai
            seluruh lebar yang ada. Panel lain yang isinya teks tetap membatasi
            dirinya sendiri ke `max-w-6xl` agar baris tidak terlalu panjang. */}
      <main
        id="panel-isi"
        className="w-full flex-1 overflow-hidden px-3 pb-3 pt-2.5 sm:px-5 sm:pb-4 sm:pt-4"
      >
        <Panel id="dashboard" aktif={navigation.active === "dashboard"}>
          <DashboardPanel navigation={navigation} />
        </Panel>

        <Panel id="konsultasi" aktif={navigation.active === "konsultasi"}>
          <ChatPanel controller={controller} />
          <SiteFooter navigation={navigation} />
        </Panel>

        <Panel id="topik" aktif={navigation.active === "topik"}>
          <TopicGrid catalog={catalog} loading={loading} onPick={pickTopic} />
          <SiteFooter navigation={navigation} />
        </Panel>

        <Panel id="cara-kerja" aktif={navigation.active === "cara-kerja"}>
          <HowItWorks />
          <SiteFooter navigation={navigation} />
        </Panel>

        <Panel id="metrik" aktif={navigation.active === "metrik"}>
          <MetricsPanel health={health} metrics={metrics} />
          <SiteFooter navigation={navigation} />
        </Panel>

        <Panel id="tentang" aktif={navigation.active === "tentang"}>
          <AboutPanel health={health} />
          <SiteFooter navigation={navigation} />
        </Panel>
      </main>

      {/* Satu layar tunggu untuk seluruh halaman: permintaan katalog dan
          pertanyaan sama-sama dapat tersendat pada koneksi buruk. */}
      <LoadingOverlay
        phase={controller.waitPhase}
        message={controller.error}
        onRetry={() => void controller.retry()}
      />
    </div>
  );
}

interface PanelProps {
  readonly id: PanelId;
  readonly aktif: boolean;
  readonly children: React.ReactNode;
}

/**
 * Pembungkus satu irisan panel.
 *
 * `hidden` dipakai — bukan melepas komponen — agar keadaan di dalamnya (riwayat
 * chat, gulir, isian kotak tanya) tetap hidup saat pengguna berpindah panel.
 *
 * Panel aktif mengisi seluruh tinggi yang tersedia dan menggulir sendiri. Tanpa
 * `min-h-0`, anak flex menolak mengecil dan halaman ikut memanjang — persis
 * masalah "scroll berlebihan" yang ingin dihilangkan.
 *
 * `id` diberi awalan `panel-` karena jangkar "Lompat ke isi" di layout harus
 * menuju panel yang SEDANG tampil. Enam panel ada di DOM sekaligus; hanya satu
 * yang terlihat, jadi tanpa penanda per-panel, tautan lompat bisa mendarat di
 * elemen tersembunyi.
 */
function Panel({ id, aktif, children }: PanelProps) {
  return (
    <div
      id={`panel-${id}`}
      className={cn(
        "panel-masuk h-full min-h-0 overflow-y-auto",
        aktif ? "block" : "hidden",
      )}
      aria-hidden={aktif ? undefined : true}
    >
      {children}
    </div>
  );
}
