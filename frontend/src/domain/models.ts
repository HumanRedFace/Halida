/**
 * Lapisan domain (frontend) — tipe & aturan murni.
 * Tidak boleh mengimpor React, fetch, atau apa pun dari infrastructure.
 */

/**
 * Pita keyakinan. `tentative` dipakai saat model ragu (skor di bawah ambang
 * sedang) tetapi pertanyaannya terbukti membicarakan wilayah layanan: jawaban
 * tetap disajikan dengan kalimat pembuka yang menyatakan keraguan, bukan
 * ditolak. Tanpa pita ini, pertanyaan sah berskor 0,34 dijawab dengan teks
 * penolakan padahal jawabannya tersedia.
 */
export type ConfidenceBand = "high" | "medium" | "tentative" | "low";

export interface Topic {
  readonly intent: string;
  readonly topic: string;
  readonly questionCount: number;
  readonly sampleQuestion: string;
}

/**
 * Satu kelompok butir di dalam jawaban.
 *
 * Ada karena jawaban berbentuk daftar (berkas apa saja, di mana memperolehnya)
 * tidak boleh dipaksa menjadi satu paragraf bertitik-koma. Daftar yang rapi
 * dibaca jauh lebih cepat daripada kalimat panjang — dan pertanyaan seperti ini
 * justru yang paling sering ditanyakan masyarakat.
 */
export interface AnswerSection {
  readonly title: string;
  readonly points: readonly string[];
}

/**
 * Data kantor pengadilan untuk kartu "datang langsung".
 *
 * Tautan rute dan peta datang dari server dalam bentuk jadi. Klien TIDAK
 * menyusunnya sendiri: satu sumber URL berarti web, Android, dan bot pesan
 * mengarahkan ke gedung yang sama. Menyusunnya di sini akan menggandakan aturan
 * dan cepat atau lambat salah di salah satu klien.
 */
export interface Kantor {
  readonly id: string;
  readonly nama: string;
  readonly jenis: string;
  readonly alamat: string;
  readonly alamatSingkat: string;
  readonly kota: string;
  readonly provinsi: string;
  readonly koordinat: string;
  readonly tautanRute: string;
  readonly tautanPeta: string;
  readonly foto: string | null;
  readonly fotoAlt: string | null;
  readonly kodePos: string | null;
  /** null berarti BELUM TERVERIFIKASI — sembunyikan, jangan tampilkan "tutup". */
  readonly jamLayanan: string | null;
  readonly telepon: string | null;
  readonly tautanTelepon: string | null;
  readonly catatanJam: string | null;
  readonly catatanKunjungan: string | null;
}

/** Alasan sistem mengarahkan ke kantor; menentukan judul kartu. */
export type AlasanArahan =
  | "lokasi"
  | "jam"
  | "di luar wilayah"
  | "topik belum ada";

export interface ArahanKantor {
  readonly alasan: AlasanArahan;
  readonly pesan: string;
  readonly kantor: Kantor;
}

export interface Answer {
  readonly answer: string;
  readonly intent: string | null;
  readonly topic: string | null;
  readonly confidence: number;
  readonly band: ConfidenceBand;
  readonly isFallback: boolean;
  readonly sourceFaqId: string | null;
  readonly alternatives: readonly Topic[];
  readonly references: readonly string[];
  /** Rincian berbutir; kosong berarti jawaban cukup dibaca sebagai paragraf. */
  readonly sections: readonly AnswerSection[];
  readonly suggestions: readonly string[];
  /** Jenis balasan sosial; null/undefined berarti jawaban FAQ biasa. */
  readonly social: SocialReplyKind | null;
  /** Kartu alamat + tombol rute; null berarti tidak ada arahan. */
  readonly arahanKantor: ArahanKantor | null;
}

/**
 * Jenis balasan yang layak dinilai pengguna.
 *
 * Hanya jawaban FAQ berisi yang dinilai. Sapaan tidak perlu dinilai — tidak ada
 * isi yang bisa salah — dan jawaban kosong tidak dapat dinilai karena tidak ada
 * yang dibaca. Membiarkan tombol muncul di semua tempat melatih pengguna untuk
 * mengabaikannya.
 */
export function bolehDinilai(answer: Answer): boolean {
  return !answer.social && answer.sourceFaqId !== null;
}

/**
 * Jenis balasan sosial dari server.
 *
 * Ada di domain (bukan di komponen) karena aturan "kapan meter keyakinan boleh
 * tampil" adalah aturan tampilan yang bergantung pada makna, bukan pada HTTP.
 */
export type SocialReplyKind =
  | "greeting"
  | "thanks"
  | "farewell"
  | "how_are_you"
  | "identity";

export interface TopicCatalog {
  readonly totalTopics: number;
  readonly totalUtterances: number;
  readonly topics: readonly Topic[];
}

export interface ServiceHealth {
  readonly status: "ok" | "degraded";
  readonly modelReady: boolean;
  readonly intents: number;
  readonly modelAccuracy: number | null;
  readonly totalEntries: number;
  readonly version: string;
}

/**
 * Selang kepercayaan 95 % untuk akurasi.
 *
 * Ada karena data uji held-out hanya 38 kalimat: satu kalimat menggeser angka
 * 2,6 poin. Menampilkan "92,1 %" tanpa selang membuat pembaca menyimpulkan
 * ketelitian yang tidak dimiliki sampel sekecil itu.
 */
export interface ConfidenceInterval {
  readonly bawah: number;
  readonly atas: number;
}

/**
 * Metrik model, dibaca dari berkas hasil pelatihan lewat `/api/v1/metrics`.
 *
 * Angka-angka ini TIDAK ditulis di komponen. Versi sebelumnya menyimpan
 * "97,2%" sebagai teks, sementara artefak menyebut 92,1% — selisih yang tidak
 * ketahuan sampai laporan dibandingkan dengan berkasnya.
 */
export interface ModelMetrics {
  readonly scenario: string;
  readonly accuracy: number;
  readonly macroF1: number;
  readonly cvMacroF1Mean: number;
  readonly cvMacroF1Std: number;
  readonly testSize: number;
  readonly interval: ConfidenceInterval | null;
  /** Akurasi pembanding; dilaporkan apa adanya, termasuk yang lebih tinggi. */
  readonly comparators: Readonly<Record<string, number>>;
  readonly topicCount: number;
  readonly curatedUtterances: number;
  readonly trainingRows: number;
  readonly source: string;
}

export interface ChatMessage {
  readonly id: string;
  readonly role: "user" | "assistant";
  readonly text: string;
  readonly answer?: Answer;
  readonly pending?: boolean;
}

/** Ambang keyakinan untuk pewarnaan UI — satu sumber angka, bukan tersebar. */
export const CONFIDENCE_THRESHOLDS = { high: 0.65, medium: 0.35 } as const;

export function confidencePercent(confidence: number): number {
  return Math.round(Math.min(1, Math.max(0, confidence)) * 100);
}

export function bandLabel(band: ConfidenceBand): string {
  switch (band) {
    case "high":
      return "Keyakinan tinggi";
    case "medium":
      return "Keyakinan sedang";
    case "tentative":
      return "Perkiraan topik";
    default:
      return "Keyakinan rendah";
  }
}

export function bandTone(band: ConfidenceBand): "primary" | "warning" | "muted" {
  switch (band) {
    case "high":
      return "primary";
    case "medium":
    case "tentative":
      return "warning";
    default:
      return "muted";
  }
}

export const SUGGESTED_QUESTIONS: readonly string[] = [
  "Apa syarat mengajukan gugatan perdata?",
  "Berapa panjar biaya perkara?",
  "Apakah saya bisa berperkara gratis?",
  "Bagaimana alur pendaftaran perkara?",
  "Apakah mediasi wajib sebelum sidang?",
  "Bagaimana cara mengajukan gugatan cerai?",
];
