"""Skema split data untuk evaluasi yang jujur.

Dua skenario penilaian, keduanya wajib dilaporkan:

1. Skenario A — held-out paraphrase (DIPAKAI SEBAGAI ANGKA UTAMA)
   Untuk setiap intent, 2 parafrase disisihkan sebagai data uji dan sisa
   kalimat menjadi data latih. Semua intent tetap hadir di kedua sisi,
   sehingga angka yang dilaporkan mengukur kemampuan mengenali
   KALIMAT BARU dari topik yang sudah dikenal — persis kondisi pemakaian.

2. Skenario B — split acak berstrata (pembanding)
   Split 75/25 per kalimat tanpa menjaga keutuhan intent. Angka pada
   skenario ini cenderung lebih tinggi karena banyak parafrase mirip
   tersebar di kedua sisi. Dilaporkan sebagai pembanding, bukan klaim utama.

Kebocoran yang sengaja dihindari: pada Skenario A tidak ada satu pun
parafrase milik satu intent yang muncul di data latih dan data uji sekaligus.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass

from training.train_model_types import RANDOM_STATE, TrainingRow

HOLDOUT_PER_INTENT = 2


@dataclass(frozen=True, slots=True)
class Split:
    x_train: list[str]
    y_train: list[str]
    x_test: list[str]
    y_test: list[str]
    name: str


def holdout_paraphrase_split(rows: list[TrainingRow]) -> Split:
    by_label: dict[str, list[TrainingRow]] = defaultdict(list)
    for row in rows:
        by_label[row.label].append(row)

    train_rows: list[TrainingRow] = []
    test_rows: list[TrainingRow] = []

    for label in sorted(by_label):
        items = by_label[label]
        if len(items) <= HOLDOUT_PER_INTENT:
            raise ValueError(
                f"Intent '{label}' hanya punya {len(items)} kalimat; "
                f"minimal {HOLDOUT_PER_INTENT + 1} agar bisa diuji."
            )
        # Kalimat pertama adalah pertanyaan kanonik dari basis pengetahuan;
        # yang disisihkan adalah parafrase, agar uji memakai ragam lisan.
        test_rows.extend(items[-HOLDOUT_PER_INTENT:])
        train_rows.extend(items[:-HOLDOUT_PER_INTENT])

    return Split(
        x_train=[row.text for row in train_rows],
        y_train=[row.label for row in train_rows],
        x_test=[row.text for row in test_rows],
        y_test=[row.label for row in test_rows],
        name="held-out paraphrase (2 kalimat per intent)",
    )


def stratified_random_split(rows: list[TrainingRow], test_size: float = 0.25) -> Split:
    from sklearn.model_selection import train_test_split

    texts = [row.text for row in rows]
    labels = [row.label for row in rows]
    x_train, x_test, y_train, y_test = train_test_split(
        texts,
        labels,
        test_size=test_size,
        random_state=RANDOM_STATE,
        stratify=labels,
    )
    return Split(
        x_train=list(x_train),
        y_train=list(y_train),
        x_test=list(x_test),
        y_test=list(y_test),
        name=f"split acak berstrata ({int((1 - test_size) * 100)}/{int(test_size * 100)})",
    )


HOLDOUT_PANJANG_PER_INTENT = 2
AMBANG_KATA_PANJANG = 10


def holdout_panjang_split(rows: list[TrainingRow]) -> Split:
    """Skenario C — held-out kalimat PANJANG (angka pendukung, bukan klaim utama).

    Mengapa skenario ini perlu ada terpisah
    ---------------------------------------
    Skenario A menyisihkan dua kalimat TERAKHIR per intent. Setelah data latih
    ditambah kalimat panjang di awal daftar, kalimat uji Skenario A tetap kalimat
    pendek — jadi Skenario A sama sekali tidak mengukur kemampuan menangani
    kalimat panjang, padahal itu justru keluhan pengguna.

    Skenario C menyisihkan dua kalimat panjang (>= AMBANG_KATA_PANJANG kata) per
    intent sebagai data uji. Kalimat pendek tetap seluruhnya masuk data latih.
    Dengan begitu yang diukur benar-benar generalisasi ke kalimat panjang baru,
    bukan hafalan: tidak ada satu pun kalimat panjang milik satu intent yang
    muncul di kedua sisi.
    """
    by_label: dict[str, list[TrainingRow]] = defaultdict(list)
    for row in rows:
        by_label[row.label].append(row)

    test_rows: list[TrainingRow] = []
    for label in sorted(by_label):
        panjang = [
            row for row in by_label[label]
            if len(row.text.split()) >= AMBANG_KATA_PANJANG
        ]
        if len(panjang) <= HOLDOUT_PANJANG_PER_INTENT:
            raise ValueError(
                f"Intent '{label}' hanya punya {len(panjang)} kalimat panjang; "
                f"minimal {HOLDOUT_PANJANG_PER_INTENT + 1} agar bisa diuji."
            )
        test_rows.extend(panjang[-HOLDOUT_PANJANG_PER_INTENT:])

    test_texts = {row.text for row in test_rows}
    train_rows = [row for row in rows if row.text not in test_texts]

    return Split(
        x_train=[row.text for row in train_rows],
        y_train=[row.label for row in train_rows],
        x_test=[row.text for row in test_rows],
        y_test=[row.label for row in test_rows],
        name="held-out kalimat panjang (2 kalimat >= 10 kata per intent)",
    )
