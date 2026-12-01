"""Infrastructure — penyedia kosakata untuk koreksi salah ketik.

Kenapa di infrastructure, bukan domain?
  Membaca berkas adalah urusan I/O. Lapisan `domain` hanya perlu menerima
  `frozenset[str]` yang sudah jadi, sehingga aturan koreksi teks tetap murni
  dan bisa diuji tanpa menyentuh disk.

Kosakata diambil dari basis pengetahuan itu sendiri (pertanyaan, kata kunci,
dan seluruh varian). Ini penting: koreksi hanya boleh mengarah ke kata yang
benar-benar dikenal model, bukan ke kamus umum yang tidak relevan.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path

LOGGER = logging.getLogger(__name__)

# Kata lebih pendek dari ini tidak dikoreksi: terlalu banyak kata pendek yang
# mirip satu sama lain ("apa"/"jadi"/"bisa"), sehingga koreksi justru berisiko.
MIN_CORRECTABLE_LENGTH = 5


def load_vocabulary(data_path: Path) -> frozenset[str]:
    """Kumpulkan kata dari basis pengetahuan JSON untuk kamus koreksi typo.

    Mengembalikan himpunan kosong bila berkas tidak terbaca. Pemanggil tetap
    bisa berjalan: normalisasi menjadi tanpa koreksi fuzzy, bukan gagal total.
    """
    try:
        raw = json.loads(Path(data_path).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        LOGGER.warning("Kosakata koreksi typo tidak dimuat (%s): %s", data_path, exc)
        return frozenset()

    words: set[str] = set()
    for entry in raw.get("entries", []):
        sources: list[str] = []

        question = entry.get("question")
        if isinstance(question, str):
            sources.append(question)

        keywords = entry.get("keywords", [])
        if isinstance(keywords, str):
            sources.append(keywords)
        elif isinstance(keywords, (list, tuple)):
            sources.extend(str(k) for k in keywords)

        for field in ("variants", "slang_variants"):
            values = entry.get(field, [])
            if isinstance(values, (list, tuple)):
                sources.extend(str(v) for v in values)

        for source in sources:
            words.update(word.lower() for word in source.split())

    return frozenset(word for word in words if len(word) >= MIN_CORRECTABLE_LENGTH)
