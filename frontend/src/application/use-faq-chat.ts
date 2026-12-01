/**
 * Lapisan application (frontend) — hook percakapan.
 * Mengatur state & urutan pesan; tidak tahu cara HTTP bekerja.
 *
 * Hook ini juga memutuskan KAPAN layar tunggu pantas ditampilkan. Keputusan itu
 * urusan kebijakan tampilan, bukan urusan transportasi, sehingga tidak
 * ditempatkan di api-client.
 */

"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import type { Answer, ChatMessage } from "@/domain/models";
import { ApiError, askQuestion } from "@/infrastructure/api-client";
import { createId } from "@/lib/id";

const EMPTY_MESSAGE_COUNT = 0;

/**
 * Jeda sebelum layar tunggu muncul. Permintaan yang selesai di bawah ambang ini
 * tidak perlu ditutupi apa pun — menampilkan overlay untuk respons 200 ms
 * justru membuat aplikasi terasa lebih lambat daripada sebenarnya.
 */
const OVERLAY_DELAY_MS = 550;

/** Setelah ambang ini, layar tunggu berubah menjadi pesan "koneksi lambat". */
const SLOW_THRESHOLD_MS = 6000;

export type WaitPhase = "idle" | "connecting" | "slow" | "failed";

export interface ChatController {
  readonly messages: readonly ChatMessage[];
  readonly busy: boolean;
  readonly error: string | null;
  readonly waitPhase: WaitPhase;
  readonly ask: (question: string) => Promise<void>;
  readonly retry: () => Promise<void>;
  readonly reset: () => void;
  readonly dismissError: () => void;
}

export function useFaqChat(): ChatController {
  const [messages, setMessages] = useState<readonly ChatMessage[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [waitPhase, setWaitPhase] = useState<WaitPhase>("idle");
  const lastQuestion = useRef<string>("");
  // Apakah Sofie sudah memperkenalkan diri di percakapan ini. Disimpan di klien
  // karena server tidak menyimpan sesi; tanpa ini sapaan kedua akan mengulang
  // perkenalan panjang.
  const introducedRef = useRef(false);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);

  const clearTimers = useCallback(() => {
    timers.current.forEach(clearTimeout);
    timers.current = [];
  }, []);

  // Membersihkan timer bila komponen dilepas saat permintaan masih berjalan;
  // tanpa ini, state dapat diperbarui pada komponen yang sudah tiada.
  useEffect(() => clearTimers, [clearTimers]);

  const ask = useCallback(
    async (question: string) => {
      const trimmed = question.trim();
      if (!trimmed) return;

      lastQuestion.current = trimmed;
      setError(null);
      setBusy(true);
      setWaitPhase("idle");

      clearTimers();
      timers.current.push(
        setTimeout(() => setWaitPhase("connecting"), OVERLAY_DELAY_MS),
        setTimeout(() => setWaitPhase("slow"), SLOW_THRESHOLD_MS),
      );

      const userMessage: ChatMessage = { id: createId(), role: "user", text: trimmed };
      const placeholder: ChatMessage = {
        id: createId(),
        role: "assistant",
        text: "",
        pending: true,
      };
      setMessages((current) => [...current, userMessage, placeholder]);

      try {
        const answer: Answer = await askQuestion(trimmed, 3, introducedRef.current);

        // Server memperkenalkan diri pada balasan sosial pertama (perkenalan
        // disertakan saat `introduced` masih false). Setelah itu, sapaan
        // berikutnya memakai bentuk sambung.
        if (answer.social !== null) introducedRef.current = true;
        setMessages((current) =>
          current.map((message) =>
            message.id === placeholder.id
              ? { id: placeholder.id, role: "assistant", text: answer.answer, answer }
              : message,
          ),
        );
      } catch (caught) {
        const message =
          caught instanceof ApiError ? caught.message : "Terjadi kesalahan tak terduga.";
        setError(message);
        setMessages((current) => current.filter((item) => item.id !== placeholder.id));
        // Galat tetap ditampilkan lewat overlay agar pengguna melihat sebabnya
        // di layar yang sama dengan tombol coba lagi.
        setWaitPhase("failed");
      } finally {
        clearTimers();
        setBusy(false);
        setWaitPhase((phase) => (phase === "failed" ? "failed" : "idle"));
      }
    },
    [clearTimers],
  );

  const retry = useCallback(async () => {
    if (lastQuestion.current) await ask(lastQuestion.current);
  }, [ask]);

  const reset = useCallback(() => {
    clearTimers();
    setMessages([]);
    setError(null);
    setWaitPhase("idle");
    lastQuestion.current = "";
    // "Mulai ulang" berarti percakapan baru: Sofie boleh memperkenalkan diri lagi.
    introducedRef.current = false;
  }, [clearTimers]);

  const dismissError = useCallback(() => {
    setError(null);
    setWaitPhase((phase) => (phase === "failed" ? "idle" : phase));
  }, []);

  return { messages, busy, error, waitPhase, ask, retry, reset, dismissError };
}

export const EMPTY_STATE = EMPTY_MESSAGE_COUNT;
