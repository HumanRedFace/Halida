"""Bandingkan f1 per topik lama: sebelum vs sesudah 67 topik dokumen masuk.

Kenapa berkas ini ada
---------------------
Akurasi gabungan naik (0,82 -> 0,94) tetapi akurasi pada 19 topik lama turun
(0,82 -> 0,80). Angka agregat tidak menunjukkan topik mana yang menanggungnya,
dan menuduh "topik baru merusak" tanpa bukti bisa berujung menghapus topik yang
sebenarnya tidak bersalah.

Skrip ini mencetak f1 tiap topik lama pada DUA konfigurasi dengan pembagian uji
yang sama, lalu selisihnya. Hanya topik yang benar-benar turun yang ditandai.

    cd backend
    ../.venv/bin/python -m training.bandingkan_topik_lama
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import classification_report  # noqa: E402
from sklearn.model_selection import StratifiedKFold, cross_val_predict  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402

from app.domain.services.text_normalizer import TextNormalizer  # noqa: E402
from training.sync_standar_ke_faq import bangun_entri_dari_dokumen  # noqa: E402

DATA = BACKEND_ROOT / "data"
RANDOM_STATE = 42
CV_FOLDS = 5
AMBANG_TURUN = 0.05


def _baris(entri: list[dict], normalizer: TextNormalizer) -> list[tuple[str, str]]:
    hasil = []
    for e in entri:
        for t in [e["question"], *e.get("variants", []), *e.get("slang_variants", [])]:
            n = normalizer.normalize(t)
            if n:
                hasil.append((n, e["intent"]))
    return hasil


def _f1_per_kelas(data: list[tuple[str, str]]) -> dict[str, float]:
    x = [t for t, _ in data]
    y = [k for _, k in data]
    pipeline = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)),
            ("clf", LogisticRegression(max_iter=2000, random_state=RANDOM_STATE)),
        ]
    )
    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    pred = cross_val_predict(pipeline, x, y, cv=cv, n_jobs=-1)
    laporan = classification_report(y, pred, output_dict=True, zero_division=0)
    return {k: v["f1-score"] for k, v in laporan.items() if isinstance(v, dict)}


def main() -> int:
    normalizer = TextNormalizer()
    lama = json.loads((DATA / "faq_entries.json").read_text(encoding="utf-8"))["entries"]
    standar = json.loads((DATA / "standar_pelayanan.json").read_text(encoding="utf-8"))

    baris_lama = _baris(lama, normalizer)
    baris_baru = _baris(bangun_entri_dari_dokumen(standar), normalizer)

    sebelum = _f1_per_kelas(baris_lama)
    sesudah = _f1_per_kelas(baris_lama + baris_baru)

    print(f"{'topik lama':<22}{'f1 sebelum':>11}{'f1 sesudah':>12}{'selisih':>9}")
    print("-" * 56)
    turun = []
    for k in sorted(sebelum):
        a, b = sebelum[k], sesudah.get(k, 0.0)
        selisih = b - a
        tanda = ""
        if selisih < -AMBANG_TURUN:
            tanda = "  TURUN"
            turun.append((k, selisih))
        elif selisih > AMBANG_TURUN:
            tanda = "  naik"
        print(f"{k:<22}{a:>11.3f}{b:>12.3f}{selisih:>+9.3f}{tanda}")

    rata_sebelum = sum(sebelum.values()) / len(sebelum)
    rata_sesudah = sum(sesudah.get(k, 0) for k in sebelum) / len(sebelum)
    print("-" * 56)
    print(f"{'rata-rata 19 topik':<22}{rata_sebelum:>11.3f}{rata_sesudah:>12.3f}{rata_sesudah - rata_sebelum:>+9.3f}")

    if turun:
        print(f"\n{len(turun)} topik turun > {AMBANG_TURUN:.2f}: {[k for k, _ in turun]}")
    else:
        print(f"\nTidak ada topik lama yang turun lebih dari {AMBANG_TURUN:.2f}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
