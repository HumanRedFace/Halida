"""Latih model pada dataset besar dan bandingkan dengan baseline 378 kalimat.

Pertanyaan yang dijawab skrip ini:
  Apakah 119.988 baris augmentasi benar-benar menaikkan akurasi pada kalimat
  yang TIDAK pernah dilihat model — atau hanya menambah angka di atas kertas?

Evaluasi memakai set probe yang ditulis terpisah dari dataset, sehingga tidak
mungkin bocor lewat proses augmentasi.

    cd backend && ../.venv/bin/python -m training.evaluate_synthetic
"""

from __future__ import annotations

import csv
import json
import time
from collections import Counter
from pathlib import Path

from sklearn.metrics import accuracy_score, f1_score

from app.domain.services.text_normalizer import NormalizationConfig, TextNormalizer
from app.infrastructure.config.vocabulary import load_vocabulary
from training.train_model import load_rows
from training.train_model_types import RF_PARAMS, build_pipeline

from sklearn.ensemble import RandomForestClassifier

BACKEND = Path(__file__).resolve().parent.parent
DATA = BACKEND / "data" / "faq_entries.json"
SYNTHETIC = BACKEND / "data" / "faq_synthetic.csv"
PROBE = BACKEND / "data" / "holdout_probe.json"
REPORT = BACKEND / "artifacts" / "synthetic_training_report.json"


def load_synthetic(split: str) -> tuple[list[str], list[str]]:
    """Ambil teks + label dari satu split, tanpa pernah menyentuh split lain."""
    texts: list[str] = []
    labels: list[str] = []
    with SYNTHETIC.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["split"] != split:
                continue
            texts.append(row["text"])
            labels.append(row["intent"])
    return texts, labels


def load_probe(normalizer: TextNormalizer) -> tuple[list[str], list[str], dict[str, tuple[list[str], list[str]]]]:
    """Muat set probe eksternal, dikembalikan juga per tingkat kesulitan."""
    raw = json.loads(PROBE.read_text(encoding="utf-8"))
    sections: dict[str, tuple[list[str], list[str]]] = {}

    for name in ("probes", "hard"):
        xs: list[str] = []
        ys: list[str] = []
        for item in raw.get(name, []):
            for text in item["texts"]:
                xs.append(normalizer.normalize(text))
                ys.append(item["intent"])
        sections[name] = (xs, ys)

    all_x: list[str] = []
    all_y: list[str] = []
    for xs, ys in sections.values():
        all_x.extend(xs)
        all_y.extend(ys)
    return all_x, all_y, sections


def main() -> int:
    kosakata = load_vocabulary(DATA)
    normalizer = TextNormalizer(NormalizationConfig(fuzzy_vocabulary=kosakata))

    print("memuat data ...")
    train_x, train_y = load_synthetic("train")
    val_x, val_y = load_synthetic("val")
    probe_x, probe_y, per_tingkat = load_probe(normalizer)

    print(f"  latih sintetis : {len(train_x):,}")
    print(f"  validasi       : {len(val_x):,}")
    print(f"  probe (baru)   : {len(probe_x)}")

    # Baseline: model pada 378 kalimat kurasi saja, dievaluasi pada probe sama.
    print("\n[1/2] baseline 378 kalimat kurasi ...")
    mulai = time.perf_counter()
    base_rows = load_rows(normalizer, DATA)
    base_x = [row.text for row in base_rows]
    base_y = [row.label for row in base_rows]
    base_model = build_pipeline(RandomForestClassifier(**RF_PARAMS))
    base_model.fit(base_x, base_y)
    base_waktu = time.perf_counter() - mulai
    base_val = float(base_model.score(val_x, val_y))
    base_probe = float(accuracy_score(probe_y, base_model.predict(probe_x)))

    print(f"  validasi {base_val:.4f} | probe {base_probe:.4f} | {base_waktu:.1f} s")

    # Model penuh: 119.988 baris sintetis.
    print("\n[2/2] model pada dataset sintetis ...")
    mulai = time.perf_counter()
    penuh_model = build_pipeline(RandomForestClassifier(**RF_PARAMS))
    penuh_model.fit(train_x, train_y)
    penuh_waktu = time.perf_counter() - mulai
    val_pred = penuh_model.predict(val_x)
    penuh_val = float(accuracy_score(val_y, val_pred))
    penuh_val_f1 = float(f1_score(val_y, val_pred, average="macro"))
    penuh_pred = penuh_model.predict(probe_x)
    penuh_probe = float(accuracy_score(probe_y, penuh_pred))
    penuh_probe_f1 = float(f1_score(probe_y, penuh_pred, average="macro"))

    print(f"  validasi {penuh_val:.4f} (macro-F1 {penuh_val_f1:.4f}) | "
          f"probe {penuh_probe:.4f} (macro-F1 {penuh_probe_f1:.4f}) | {penuh_waktu:.1f} s")

    print("\n  per tingkat kesulitan probe:")
    per_tingkat_hasil = {}
    for name, (xs, ys) in per_tingkat.items():
        akurasi_base = float(accuracy_score(ys, base_model.predict(xs)))
        akurasi_penuh = float(accuracy_score(ys, penuh_model.predict(xs)))
        per_tingkat_hasil[name] = {"baseline": akurasi_base, "sintetis": akurasi_penuh}
        print(f"    {name:8s} baseline {akurasi_base:.4f} -> sintetis {akurasi_penuh:.4f}")

    kelas = Counter(train_y)
    laporan = {
        "dataset_baris": len(train_x),
        "validasi_baris": len(val_x),
        "probe_baris": len(probe_x),
        "kelas": len(kelas),
        "kelas_terkecil": min(kelas.values()),
        "kelas_terbesar": max(kelas.values()),
        "baseline": {
            "latih_baris": len(base_x),
            "validasi_akurasi": base_val,
            "probe_akurasi": base_probe,
            "waktu_latih_detik": round(base_waktu, 1),
        },
        "sintetis": {
            "latih_baris": len(train_x),
            "validasi_akurasi": penuh_val,
            "validasi_macro_f1": penuh_val_f1,
            "probe_akurasi": penuh_probe,
            "probe_macro_f1": penuh_probe_f1,
            "waktu_latih_detik": round(penuh_waktu, 1),
        },
        "per_tingkat_kesulitan": per_tingkat_hasil,
        "selisih_probe": penuh_probe - base_probe,
    }
    REPORT.write_text(json.dumps(laporan, indent=2) + "\n", encoding="utf-8")
    print(f"\nlaporan: {REPORT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
