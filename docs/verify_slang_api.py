"""Uji API hidup dengan kalimat ragam masyarakat — bukti, bukan klaim.

Mengirim pertanyaan ke backend yang benar-benar berjalan (:8010) dan mencetak
intent, keyakinan, dan potongan jawaban. Dipakai untuk memverifikasi bahwa
kemampuan slang/typo sampai ke pengguna, bukan hanya ada di dalam tes unit.

    .venv/bin/python docs/verify_slang_api.py
"""

from __future__ import annotations

import json
import sys
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8010/api/v1/ask"

# (kalimat, intent yang diharapkan)  — diambil dari permintaan pengguna langsung
KASUS = [
    ("Hi", None),
    ("Hi, saya mau cerai bagaimana prosesnya", "perceraian"),
    ("sya mau cerai, prosedurnya gmn?", "perceraian"),
    ("aaya mau cerai, prosedurnya bgmn", "perceraian"),
    ("kmu tau biaya sidang brp ga", "biaya_perkara"),
    ("pengadlian mana yg berwenang", None),
    ("aku mau gugat tp ga punya duit", None),
    ("saya org ga mampu bisa gratis ga", "prodeo"),
    ("gimana cara ngajuin prodeo sih", "prodeo"),
    ("brapa lama proses cerai", None),
    ("warisan ribut caranya gmn", "waris"),
    ("anak ikut siapa klo cerai", "hak_asuh"),
    ("daftar perkara pake hp bisa ga", "ecourt"),
    ("posbakum tuh apa ya", "bantuan_hukum"),
    ("zzz qqq xxx yyy", None),
]


def tanya(pertanyaan: str) -> dict:
    body = json.dumps({"question": pertanyaan}).encode()
    request = urllib.request.Request(
        BASE, data=body, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        return json.loads(response.read())


def main() -> int:
    benar = 0
    diuji = 0

    for pertanyaan, diharapkan in KASUS:
        try:
            payload = tanya(pertanyaan)
        except (urllib.error.URLError, TimeoutError) as exc:
            print(f"GAGAL menghubungi {BASE}: {exc}")
            return 1

        intent = payload.get("intent")
        confidence = payload.get("confidence", 0.0)
        fallback = payload.get("is_fallback", False)

        tanda = "  "
        if diharapkan is not None:
            diuji += 1
            cocok = intent == diharapkan
            benar += int(cocok)
            tanda = "OK" if cocok else "!!"

        label = intent or "(saran topik)"
        print(f"{tanda} {pertanyaan!r}")
        print(f"     -> {label}  keyakinan={confidence:.3f}  fallback={fallback}")

        if fallback:
            saran = [alt["topic"] for alt in payload.get("alternatives", [])][:3]
            print(f"     saran: {', '.join(saran)}")

    print()
    if diuji:
        print(f"{benar}/{diuji} sesuai harapan ({benar / diuji:.1%})")
    return 0 if benar == diuji else 2


if __name__ == "__main__":
    sys.exit(main())
