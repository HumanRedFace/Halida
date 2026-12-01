/**
 * Lapisan infrastructure (frontend) — komunikasi HTTP.
 * Semua URL dasar & bentuk transportasi berada di sini; komponen tidak
 * boleh memanggil fetch secara langsung.
 */

import type {
  AlasanArahan,
  Answer,
  ArahanKantor,
  ModelMetrics,
  ServiceHealth,
  SocialReplyKind,
  Topic,
  TopicCatalog,
} from "@/domain/models";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8010";

const TIMEOUT_MS = 12_000;

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

type Json = Record<string, unknown>;

/**
 * Petakan string dari server ke union yang sempit.
 *
 * Server bisa mengirim nilai baru yang belum dikenal klien versi ini. Mengembalikan
 * null untuk nilai asing (bukan melempar galat) membuat UI tetap berjalan dan
 * sekadar memperlakukan balasan itu sebagai jawaban biasa.
 */
const SOCIAL_KINDS: readonly SocialReplyKind[] = [
  "greeting",
  "thanks",
  "farewell",
  "how_are_you",
  "identity",
];

function toSocialKind(value: string | null | undefined): SocialReplyKind | null {
  if (!value) return null;
  return SOCIAL_KINDS.includes(value as SocialReplyKind) ? (value as SocialReplyKind) : null;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);

  try {
    const response = await fetch(`${API_BASE}${path}`, {
      ...init,
      signal: controller.signal,
      headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
      cache: "no-store",
    });

    if (!response.ok) {
      const detail = await safeDetail(response);
      throw new ApiError(detail, response.status);
    }
    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError("Permintaan melebihi batas waktu. Periksa koneksi Anda.", 408);
    }
    // Pesan untuk pengguna awam: jangan menyebut "server" — mereka tidak
      // mengelolanya. Yang bisa mereka lakukan adalah memeriksa jaringan.
      throw new ApiError("Tidak dapat menghubungi layanan FAQ. Periksa koneksi internet Anda.", 0);
  } finally {
    clearTimeout(timer);
  }
}

async function safeDetail(response: Response): Promise<string> {
  try {
    const payload = (await response.json()) as Json;
    const detail = payload.detail;
    return typeof detail === "string" ? detail : `Permintaan gagal (${response.status}).`;
  } catch {
    return `Permintaan gagal (${response.status}).`;
  }
}

interface AnswerPayload {
  answer: string;
  intent: string | null;
  topic: string | null;
  confidence: number;
  band: "high" | "medium" | "tentative" | "low";
  is_fallback: boolean;
  source_faq_id: string | null;
  alternatives: Array<{
    intent: string;
    topic: string;
    question_count: number;
    sample_question: string;
  }>;
  references: string[];
  // Server boleh belum mengirimnya (versi lama); dianggap kosong.
  sections?: Array<{ title: string; points: string[] }>;
  suggestions: string[];
  social: string | null;
  // Server boleh belum mengirimnya (versi lama); dianggap tidak ada arahan.
  arahan_kantor?: {
    alasan: string;
    pesan: string;
    kantor: {
      id: string;
      nama: string;
      jenis: string;
      alamat: string;
      alamat_singkat: string;
      kota: string;
      provinsi: string;
      koordinat: string;
      tautan_rute: string;
      tautan_peta: string;
      foto: string | null;
      foto_alt: string | null;
      kode_pos: string | null;
      jam_layanan: string | null;
      telepon: string | null;
      tautan_telepon: string | null;
      catatan_jam: string | null;
      catatan_kunjungan: string | null;
    };
  } | null;
}

interface TopicsPayload {
  total_topics: number;
  total_utterances: number;
  topics: Array<{
    intent: string;
    topic: string;
    question_count: number;
    sample_question: string;
  }>;
}

interface HealthPayload {
  status: "ok" | "degraded";
  model_ready: boolean;
  intents: number;
  model_accuracy: number | null;
  total_entries: number;
  version: string;
}

interface MetricsPayload {
  scenario: string;
  accuracy: number;
  macro_f1: number;
  cv_macro_f1_mean: number;
  cv_macro_f1_std: number;
  test_size: number;
  interval: { bawah: number; atas: number } | null;
  comparators: Record<string, number>;
  topic_count: number;
  curated_utterances: number;
  training_rows: number;
  source: string;
}

function toTopic(raw: TopicsPayload["topics"][number]): Topic {
  return {
    intent: raw.intent,
    topic: raw.topic,
    questionCount: raw.question_count,
    sampleQuestion: raw.sample_question,
  };
}

/**
 * Kirim pertanyaan ke server.
 *
 * `introduced` memberi tahu server bahwa Sofie sudah memperkenalkan diri di
 * percakapan ini, supaya sapaan berikutnya tidak mengulang perkenalan panjang.
 * Status ini dipegang klien karena endpoint-nya tanpa state — lihat catatan di
 * schemas.py.
 */
export async function askQuestion(
  question: string,
  limitAlternatives = 3,
  introduced = false,
): Promise<Answer> {
  const payload = await request<AnswerPayload>("/api/v1/ask", {
    method: "POST",
    body: JSON.stringify({
      question,
      limit_alternatives: limitAlternatives,
      introduced,
    }),
  });

  return {
    answer: payload.answer,
    intent: payload.intent,
    topic: payload.topic,
    confidence: payload.confidence,
    band: payload.band,
    isFallback: payload.is_fallback,
    sourceFaqId: payload.source_faq_id,
    alternatives: payload.alternatives.map(toTopic),
    references: payload.references,
    sections: (payload.sections ?? []).map((bagian) => ({
      title: bagian.title,
      points: bagian.points,
    })),
    suggestions: payload.suggestions,
    social: toSocialKind(payload.social),
    arahanKantor: toArahanKantor(payload.arahan_kantor),
  };
}

/**
 * Petakan arahan kantor dari server ke model domain.
 *
 * `alasan` dari server bertipe string bebas. Nilai yang tidak dikenal TIDAK
 * dibuang: kartu kantor tetap berguna meski sebabnya tidak dikenali, jadi
 * dipetakan ke "topik belum ada" — nada yang paling netral di antara empat
 * pilihan. Membuang seluruh kartu hanya karena satu kolom teks tidak dikenal
 * akan menghilangkan informasi alamat yang justru paling dibutuhkan warga.
 */
function toArahanKantor(
  payload: AnswerPayload["arahan_kantor"],
): ArahanKantor | null {
  if (!payload) return null;
  const alasan: AlasanArahan =
    payload.alasan === "lokasi" ||
    payload.alasan === "jam" ||
    payload.alasan === "di luar wilayah"
      ? payload.alasan
      : "topik belum ada";

  return {
    alasan,
    pesan: payload.pesan,
    kantor: {
      id: payload.kantor.id,
      nama: payload.kantor.nama,
      jenis: payload.kantor.jenis,
      alamat: payload.kantor.alamat,
      alamatSingkat: payload.kantor.alamat_singkat,
      kota: payload.kantor.kota,
      provinsi: payload.kantor.provinsi,
      koordinat: payload.kantor.koordinat,
      tautanRute: payload.kantor.tautan_rute,
      tautanPeta: payload.kantor.tautan_peta,
      foto: payload.kantor.foto,
      fotoAlt: payload.kantor.foto_alt,
      kodePos: payload.kantor.kode_pos,
      jamLayanan: payload.kantor.jam_layanan,
      telepon: payload.kantor.telepon,
      tautanTelepon: payload.kantor.tautan_telepon,
      catatanJam: payload.kantor.catatan_jam,
      catatanKunjungan: payload.kantor.catatan_kunjungan,
    },
  };
}

export async function fetchTopics(): Promise<TopicCatalog> {
  const payload = await request<TopicsPayload>("/api/v1/topics");
  return {
    totalTopics: payload.total_topics,
    totalUtterances: payload.total_utterances,
    topics: payload.topics.map(toTopic),
  };
}

export async function fetchHealth(): Promise<ServiceHealth> {
  const payload = await request<HealthPayload>("/health");
  return {
    status: payload.status,
    modelReady: payload.model_ready,
    intents: payload.intents,
    modelAccuracy: payload.model_accuracy,
    totalEntries: payload.total_entries,
    version: payload.version,
  };
}

/**
 * Ambil metrik model dari artefak hasil pelatihan.
 *
 * Mengembalikan null bila berkas metrik belum ada (404). Antarmuka lalu
 * menampilkan status "belum tersedia" — lebih jujur daripada mengarang angka.
 */
export async function fetchMetrics(): Promise<ModelMetrics | null> {
  try {
    const payload = await request<MetricsPayload>("/api/v1/metrics");
    return {
      scenario: payload.scenario,
      accuracy: payload.accuracy,
      macroF1: payload.macro_f1,
      cvMacroF1Mean: payload.cv_macro_f1_mean,
      cvMacroF1Std: payload.cv_macro_f1_std,
      testSize: payload.test_size,
      interval: payload.interval,
      comparators: payload.comparators,
      topicCount: payload.topic_count,
      curatedUtterances: payload.curated_utterances,
      trainingRows: payload.training_rows,
      source: payload.source,
    };
  } catch {
    return null;
  }
}

/**
 * Kirim penilaian pengguna atas satu jawaban.
 *
 * Endpoint tanpa sesi, jadi pertanyaan dikirim ulang bersama topik dan pita
 * keyakinan yang sedang tampil — itulah yang dibutuhkan panitia untuk menilai
 * apakah jawabannya salah topik atau hanya kurang jelas.
 *
 * Galat TIDAK dilempar: penilaian adalah efek samping, dan pengguna tidak boleh
 * melihat pesan kesalahan karena tombol "tidak membantu" gagal tersimpan.
 * Kegagalan cukup dilaporkan sebagai `false` agar antarmuka memilih diam.
 */
export async function kirimUmpanBalik(input: {
  readonly question: string;
  readonly helpful: boolean;
  readonly intent: string | null;
  readonly topic: string | null;
  readonly confidence: number;
  readonly band: string;
}): Promise<boolean> {
  try {
    const payload = await request<{ accepted: boolean }>("/api/v1/feedback", {
      method: "POST",
      body: JSON.stringify({
        question: input.question,
        helpful: input.helpful,
        intent: input.intent,
        topic: input.topic,
        confidence: input.confidence,
        band: input.band,
      }),
    });
    return payload.accepted;
  } catch {
    return false;
  }
}
