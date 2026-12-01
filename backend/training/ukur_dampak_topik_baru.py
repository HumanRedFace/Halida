"""Ukur dampak penambahan topik baru terhadap akurasi, tanpa menyentuh berkas data.

Kenapa berkas ini ada
---------------------
Sebelum menambah 67 topik dari `DATA.docx` ke basis pengetahuan, ada satu
pertanyaan yang harus dijawab dengan angka, bukan dugaan:

    Menambah kelas akan menurunkan akurasi, atau tidak?

Dugaan yang lazim ("kelas makin banyak, akurasi makin turun") tidak selalu
benar: yang menentukan bukan jumlah kelas, melainkan jumlah KALIMAT LATIH per
kelas. Dengan TF-IDF, menambah kelas yang kalimatnya sedikit bisa membuat
batas keputusan bergeser lebih banyak daripada informasi yang ditambahkannya.

Skrip ini membandingkan dua konfigurasi pada pembagian uji yang sama:

    A. 19 topik lama saja                        (keadaan sekarang)
    B. 19 topik lama + 67 topik dokumen          (usulan)

Yang dilaporkan bukan hanya akurasi gabungan, melainkan juga **akurasi pada 19
topik lama saja** — itu yang paling penting: pengguna lama tidak boleh dirugikan
oleh penambahan topik baru.

Berkas data tidak diubah. Semuanya di memori.

Cara pakai
----------
    cd backend
    ../.venv/bin/python -m training.ukur_dampak_topik_baru
"""

from __future__ import annotations

import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import accuracy_score, f1_score  # noqa: E402
from sklearn.model_selection import StratifiedKFold, cross_val_score  # noqa: E402
from sklearn.pipeline import Pipeline  # noqa: E402

from app.domain.services.text_normalizer import TextNormalizer  # noqa: E402
from training.sync_standar_ke_faq import bangun_entri_dari_dokumen  # noqa: E402

FAQ = BACKEND_ROOT / "data" / "faq_entries.json"
STANDAR = BACKEND_ROOT / "data" / "standar_pelayanan.json"

RANDOM_STATE = 42
CV_FOLDS = 5


def _pipeline() -> Pipeline:
    return Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)),
            ("clf", LogisticRegression(max_iter=2000, random_state=RANDOM_STATE)),
        ]
    )


def _kalimat(entri: dict) -> list[tuple[str, str]]:
    teks = [
        entri["question"],
        *entri.get("variants", []),
        *entri.get("slang_variants", []),
    ]
    return [(t, entri["intent"]) for t in teks if t.strip()]


def main() -> int:
    normalizer = TextNormalizer()
    lama = json.loads(FAQ.read_text(encoding="utf-8"))["entries"]
    baru = bangun_entri_dari_dokumen(json.loads(STANDAR.read_text(encoding="utf-8")))

    baris_lama = [(normalizer.normalize(t), y) for e in lama for t, y in _kalimat(e)]
    baris_baru = [(normalizer.normalize(t), y) for e in baru for t, y in _kalimat(e)]

    print(f"kalimat 19 topik lama      : {len(baris_lama)}")
    print(f"kalimat 67 topik dokumen   : {len(baris_baru)}")
    print(f"total kalimat (usulan)     : {len(baris_lama) + len(baris_baru)}")
    print()

    for nama, data in (
        ("A. 19 topik lama saja", baris_lama),
        ("B. 19 + 67 topik dokumen", baris_lama + baris_baru),
    ):
        x = [t for t, _ in data]
        y = [k for _, k in data]
        jumlah_kelas = len(set(y))
        per_kelas = Counter(y)
        sedikit = [k for k, n in per_kelas.items() if n < 8]

        cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
        # Kelas dengan anggota < 5 tidak bisa di-stratifikasi; dilaporkan, bukan disembunyikan.
        bisa = min(per_kelas.values()) >= CV_FOLDS
        if bisa:
            skor = cross_val_score(_pipeline(), x, y, cv=cv, scoring="accuracy", n_jobs=-1)
            rata, simp = float(skor.mean()), float(skor.std())
            teks_cv = f"{rata:.4f} ± {simp:.4f}"
        else:
            teks_cv = "tidak dihitung (ada kelas < 5 kalimat)"

        print(f"--- {nama} ---")
        print(f"  kelas            : {jumlah_kelas}")
        print(f"  kalimat          : {len(data)}")
        print(f"  CV accuracy      : {teks_cv}")
        print(f"  kelas < 8 kalimat: {len(sedikit)} {sedikit[:6]}")
        print()

    # Perbandingan yang paling menentukan: bagaimana 19 topik LAMA bertahan
    # ketika 67 topik baru masuk.
    x_all = [t for t, _ in baris_lama + baris_baru]
    y_all = [k for _, k in baris_lama + baris_baru]
    lama_label = {k for _, k in baris_lama}

    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    from sklearn.model_selection import cross_val_predict  # noqa: PLC0415

    pred = cross_val_predict(_pipeline(), x_all, y_all, cv=cv, n_jobs=-1)
    akurasi_semua = accuracy_score(y_all, pred)
    idx_lama = [i for i, k in enumerate(y_all) if k in lama_label]
    akurasi_lama = accuracy_score([y_all[i] for i in idx_lama], [pred[i] for i in idx_lama])
    f1_macro = f1_score(y_all, pred, average="macro", zero_division=0)

    print("--- konfigurasi usulan, diukur per kelompok ---")
    print(f"  akurasi seluruh kelas      : {akurasi_semua:.4f}")
    print(f"  akurasi pada 19 topik lama : {akurasi_lama:.4f}")
    print(f"  macro F1 (86 kelas)        : {f1_macro:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
