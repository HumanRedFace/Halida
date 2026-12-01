"""Uji campuran: kalimat kurasi + sebagian dataset sintetis.

Kenapa perlu diuji, bukan diasumsikan?
  Model pada 119.988 baris sintetis ternyata LEBIH BAIK pada probe keras
  (0,87 -> 0,94) tetapi LEBIH BURUK pada validasi (0,97 -> 0,76). Artinya
  jumlah baris bukan segalanya: kebisingan berat menggeser batas keputusan.
  Skrip ini mencari komposisi yang menang pada KEDUA sisi, bukan memilih angka
  yang paling bagus untuk dilaporkan.

    cd backend && ../.venv/bin/python -m training.blend_synthetic
"""

from __future__ import annotations

import csv
import json
import random
from pathlib import Path

from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score

from app.domain.services.text_normalizer import NormalizationConfig, TextNormalizer
from app.infrastructure.config.vocabulary import load_vocabulary
from training.train_model import load_rows
from training.train_model_types import RF_PARAMS, build_pipeline

BACKEND = Path(__file__).resolve().parent.parent
DATA = BACKEND / "data" / "faq_entries.json"
SYNTHETIC = BACKEND / "data" / "faq_synthetic.csv"
PROBE = BACKEND / "data" / "holdout_probe.json"
REPORT = BACKEND / "artifacts" / "blend_report.json"

RANDOM_SEED = 42
# Komposisi yang diuji: jumlah baris sintetis yang DICAMPUR dengan 378 kalimat
# kurasi, dan tingkat augmentasi maksimum yang diizinkan ikut.
KOMPOSISI = ((0, 0), (10_000, 2), (30_000, 2), (60_000, 3))


def muat_sintetis(maks_level: int) -> tuple[list[str], list[str]]:
    xs: list[str] = []
    ys: list[str] = []
    with SYNTHETIC.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["split"] != "train":
                continue
            if int(row["augment_level"]) > maks_level:
                continue
            xs.append(row["text"])
            ys.append(row["intent"])
    return xs, ys


def muat_validasi() -> tuple[list[str], list[str]]:
    xs: list[str] = []
    ys: list[str] = []
    with SYNTHETIC.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["split"] != "val":
                continue
            xs.append(row["text"])
            ys.append(row["intent"])
    return xs, ys


def muat_probe(normalizer: TextNormalizer) -> dict[str, tuple[list[str], list[str]]]:
    raw = json.loads(PROBE.read_text(encoding="utf-8"))
    hasil: dict[str, tuple[list[str], list[str]]] = {}
    for tingkat in ("probes", "hard"):
        xs = [normalizer.normalize(t) for item in raw.get(tingkat, []) for t in item["texts"]]
        ys = [item["intent"] for item in raw.get(tingkat, []) for _ in item["texts"]]
        hasil[tingkat] = (xs, ys)
    return hasil


def muat_kurasi_split(
    seed_grup_di_latih: set[str], normalizer: TextNormalizer
) -> tuple[list[str], list[str]]:
    """Kalimat kurasi HANYA dari grup yang masuk split latih.

    Dua hal yang mudah salah di sini:

    1. `group_id` di CSV adalah hash dari (intent, teks seed MENTAH), sedangkan
       `load_rows` memakai id entri (`faq-001`). Keduanya tidak akan pernah
       cocok, jadi grup harus dihitung ulang dengan fungsi yang sama persis
       seperti di `build_dataset.group_of`.
    2. Hash dihitung dari teks SEBELUM normalisasi. Menghitungnya dari teks yang
       sudah dinormalisasi menghasilkan hash berbeda, sehingga filter tidak
       menemukan apa pun dan data latih menjadi kosong.

    Tanpa penyaringan ini, model "kurasi saja" ikut belajar dari kalimat seed
    yang menjadi asal baris validasi — akurasinya menggelembung dan perbandingan
    antar-baris di tabel menjadi tidak adil.
    """
    from training.build_dataset import group_of

    raw = json.loads(DATA.read_text(encoding="utf-8"))
    xs: list[str] = []
    ys: list[str] = []

    for entry in raw["entries"]:
        teks = [
            entry["question"],
            *entry.get("variants", []),
            *entry.get("slang_variants", []),
        ]
        for mentah in teks:
            if group_of(entry["intent"], mentah) not in seed_grup_di_latih:
                continue
            bersih = normalizer.normalize(mentah)
            if bersih:
                xs.append(bersih)
                ys.append(entry["intent"])

    return xs, ys


def grup_latih() -> set[str]:
    """Kumpulkan grup apa pun yang punya baris di split latih."""
    grup: set[str] = set()
    with SYNTHETIC.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["split"] == "train":
                grup.add(row["group_id"])
    return grup


def main() -> int:
    rng = random.Random(RANDOM_SEED)
    kosakata = load_vocabulary(DATA)
    normalizer = TextNormalizer(NormalizationConfig(fuzzy_vocabulary=kosakata))

    grup_di_latih = grup_latih()
    base_x, base_y = muat_kurasi_split(grup_di_latih, normalizer)

    val_x, val_y = muat_validasi()
    probe = muat_probe(normalizer)
    print(f"kurasi {len(base_x)} | validasi {len(val_x):,} | probe " +
          " ".join(f"{k}={len(v[0])}" for k, v in probe.items()))
    print(f"\n{'sintetis':>9} {'level':>5} {'validasi':>9} {'macroF1':>8} "
          f"{'probe':>7} {'keras':>7}")
    print("-" * 52)

    baris_keputusan = []
    for jumlah, maks_level in KOMPOSISI:
        if jumlah == 0:
            latih_x, latih_y = list(base_x), list(base_y)
        else:
            sin_x, sin_y = muat_sintetis(maks_level)
            dipilih = rng.sample(range(len(sin_x)), min(jumlah, len(sin_x)))
            latih_x = base_x + [sin_x[i] for i in dipilih]
            latih_y = base_y + [sin_y[i] for i in dipilih]

        model = build_pipeline(RandomForestClassifier(**RF_PARAMS))
        model.fit(latih_x, latih_y)

        pred_val = model.predict(val_x)
        val_acc = float(accuracy_score(val_y, pred_val))
        val_f1 = float(f1_score(val_y, pred_val, average="macro"))

        probe_acc = {}
        for tingkat, (xs, ys) in probe.items():
            probe_acc[tingkat] = float(accuracy_score(ys, model.predict(xs)))

        gabungan = (probe_acc["probes"] + probe_acc["hard"]) / 2
        baris_keputusan.append(
            {
                "baris_sintetis": jumlah,
                "maks_level": maks_level,
                "total_latih": len(latih_x),
                "validasi_akurasi": round(val_acc, 4),
                "validasi_macro_f1": round(val_f1, 4),
                "probe_wajar": round(probe_acc["probes"], 4),
                "probe_keras": round(probe_acc["hard"], 4),
                "rata_probe": round(gabungan, 4),
            }
        )
        label = "kurasi saja" if jumlah == 0 else f"{jumlah:,}"
        print(f"{label:>9} {maks_level:>5} {val_acc:>9.4f} {val_f1:>8.4f} "
              f"{probe_acc['probes']:>7.4f} {probe_acc['hard']:>7.4f}")

    # Kriteria keputusan ditulis di muka: rata-rata kedua tingkat probe, dengan
    # validasi tidak boleh turun lebih dari 2 poin dari model kurasi saja.
    acuan = baris_keputusan[0]
    layak = [
        b for b in baris_keputusan
        if b["validasi_akurasi"] >= acuan["validasi_akurasi"] - 0.02
    ]
    terbaik = max(layak or baris_keputusan, key=lambda b: b["rata_probe"])

    print(f"\nkriteria: rata-rata probe tertinggi, validasi >= {acuan['validasi_akurasi'] - 0.02:.4f}")
    print(f"terpilih: {terbaik['baris_sintetis']:,} baris sintetis "
          f"(level <= {terbaik['maks_level']}), rata probe {terbaik['rata_probe']:.4f}")

    REPORT.write_text(
        json.dumps({"acuan": acuan, "semua": baris_keputusan, "terpilih": terbaik}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"laporan: {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
