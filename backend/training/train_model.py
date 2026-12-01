"""Pelatihan & evaluasi model FAQ (TF-IDF + Random Forest).

Dijalankan SEKALI di luar runtime:
    python -m training.train_model            # latih + simpan artefak
    python -m training.train_model --no-save  # hanya cetak metrik

Keluaran:
    artifacts/faq_model.joblib   bundel vectorizer + model + metadata
    artifacts/metrics.json       hasil evaluasi untuk laporan skripsi

Skema evaluasi ada di training/splits.py — dibaca dulu sebelum mengutip angka.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.domain.services.text_normalizer import NormalizationConfig, TextNormalizer  # noqa: E402
from training.splits import (  # noqa: E402
    Split,
    holdout_panjang_split,
    holdout_paraphrase_split,
    stratified_random_split,
)
from training.train_model_types import (  # noqa: E402
    CHAR_TFIDF_PARAMS,
    WORD_TFIDF_PARAMS,
    TrainingRow,
    build_pipeline,
    candidate_estimators,
)

ARTIFACT_DIR = BACKEND_ROOT / "artifacts"
RANDOM_STATE = 42
CV_FOLDS = 5


def load_rows(normalizer: TextNormalizer, data_path: Path) -> list[TrainingRow]:
    """Baca seluruh kalimat latih dari basis pengetahuan.

    Tiga kelompok kalimat ikut dimuat: pertanyaan kanonik, varian terkurasi,
    dan varian ragam lisan ("slang_variants"). Yang terakhir ditambahkan agar
    model mengenali ejaan pendek, singkatan, dan salah ketik yang lazim dipakai
    masyarakat — bukan hanya kalimat rapi.
    """
    raw = json.loads(data_path.read_text(encoding="utf-8"))
    rows: list[TrainingRow] = []
    for entry in raw["entries"]:
        texts = [
            entry["question"],
            *entry.get("variants", []),
            *entry.get("slang_variants", []),
        ]
        for text in texts:
            normalized = normalizer.normalize(text)
            if normalized:
                rows.append(TrainingRow(text=normalized, label=entry["intent"], group=entry["id"]))
    return rows


def build_vocabulary(data_path: Path) -> frozenset[str]:
    """Kumpulkan kata baku dari basis pengetahuan, untuk koreksi typo fuzzy.

    Kosakata diambil dari teks yang SUDAH dinormalisasi dan dibatasi pada kata
    yang muncul di data. Dengan begitu koreksi hanya mengarah ke kata yang
    benar-benar dikenal model, bukan ke kamus umum yang tidak relevan.
    """
    raw = json.loads(data_path.read_text(encoding="utf-8"))
    words: set[str] = set()
    for entry in raw["entries"]:
        for field_name in ("question", "keywords"):
            value = entry.get(field_name, [])
            items = value if isinstance(value, list) else [value]
            for item in items:
                words.update(w.lower() for w in str(item).split())
        for field_name in ("variants", "slang_variants"):
            for item in entry.get(field_name, []):
                words.update(w.lower() for w in str(item).split())
    return frozenset(w for w in words if len(w) >= 5)


def score_split(split: Split, estimator_name: str, estimator) -> dict[str, float]:
    pipeline = build_pipeline(estimator)
    pipeline.fit(split.x_train, split.y_train)
    predictions = pipeline.predict(split.x_test)

    accuracy = float(accuracy_score(split.y_test, predictions))
    macro_f1 = float(f1_score(split.y_test, predictions, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(split.y_test, predictions, average="weighted", zero_division=0))

    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    cv_scores = cross_val_score(
        build_pipeline(candidate_estimators()[estimator_name]),
        split.x_train,
        split.y_train,
        cv=cv,
        scoring="f1_macro",
    )

    return {
        "accuracy": accuracy,
        "macro_f1": macro_f1,
        "weighted_f1": weighted_f1,
        "cv_macro_f1_mean": float(np.mean(cv_scores)),
        "cv_macro_f1_std": float(np.std(cv_scores)),
        "train_size": len(split.x_train),
        "test_size": len(split.x_test),
    }


def benchmark(split: Split) -> dict[str, dict[str, float]]:
    results: dict[str, dict[str, float]] = {}
    print(f"\n--- {split.name} | latih={len(split.x_train)} uji={len(split.x_test)} ---")
    print(f"{'Kandidat':<32}{'akurasi':>9}{'macroF1':>10}{'CV-F1':>9}{'±std':>8}")
    for name, estimator in candidate_estimators().items():
        metrics = score_split(split, name, estimator)
        results[name] = metrics
        print(
            f"{name:<32}{metrics['accuracy']:>9.4f}{metrics['macro_f1']:>10.4f}"
            f"{metrics['cv_macro_f1_mean']:>9.4f}{metrics['cv_macro_f1_std']:>8.4f}"
        )
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Latih model FAQ TF-IDF + Random Forest")
    parser.add_argument("--no-save", action="store_true", help="jangan timpa artefak model")
    args = parser.parse_args()

    data_path = BACKEND_ROOT / "data" / "faq_entries.json"

    # Normalizer pelatihan WAJIB memakai konfigurasi yang sama dengan runtime
    # (lihat Container di interface/http/dependencies.py). Tanpa kosakata yang
    # sama, teks saat pelatihan dan saat pengguna bertanya bisa dinormalisasi
    # berbeda — sumber bug yang sulit dilacak.
    normalizer = TextNormalizer(NormalizationConfig(fuzzy_vocabulary=build_vocabulary(data_path)))
    rows = load_rows(normalizer, data_path)
    intents = sorted({row.label for row in rows})
    print(f"Total kalimat: {len(rows)} | intent: {len(intents)} | "
          f"rata-rata {len(rows) / len(intents):.1f} kalimat/intent")

    holdout = holdout_paraphrase_split(rows)
    random_split = stratified_random_split(rows)
    # Skenario C: held-out kalimat PANJANG. Perlu terpisah karena Skenario A
    # menyisihkan kalimat terakhir per intent, yang tetap kalimat pendek —
    # jadi Skenario A tidak mengukur kemampuan menangani kalimat panjang.
    panjang_split = holdout_panjang_split(rows)

    benchmark_holdout = benchmark(holdout)
    benchmark_random = benchmark(random_split)
    benchmark_panjang = benchmark(panjang_split)

    # Model final dilatih pada SELURUH data (latih + uji tersisih) karena
    # setelah evaluasi selesai, menahan data berarti membuang informasi.
    print("\nMelatih model final pada seluruh dataset...")
    final_pipeline = build_pipeline(candidate_estimators()["TF-IDF + Random Forest"])
    final_pipeline.fit([row.text for row in rows], [row.label for row in rows])

    holdout_pipeline = build_pipeline(candidate_estimators()["TF-IDF + Random Forest"])
    holdout_pipeline.fit(holdout.x_train, holdout.y_train)
    holdout_predictions = holdout_pipeline.predict(holdout.x_test)
    report = classification_report(holdout.y_test, holdout_predictions, zero_division=0)

    print("\n=== Classification report — TF-IDF + Random Forest (held-out paraphrase) ===")
    print(report)

    metadata = {
        "version": "1.0.0",
        "selected_model": "TF-IDF + Random Forest",
        "trained_on_all_rows": True,
        "total_utterances": len(rows),
        "intent_count": len(intents),
        "intents": intents,
        "heldout_metrics": benchmark_holdout["TF-IDF + Random Forest"],
        "random_split_metrics": benchmark_random["TF-IDF + Random Forest"],
        "feature_config": {
            "word_ngram": str(WORD_TFIDF_PARAMS["ngram_range"]),
            "char_ngram": str(CHAR_TFIDF_PARAMS["ngram_range"]),
            "char_analyzer": CHAR_TFIDF_PARAMS["analyzer"],
        },
    }

    if args.no_save:
        print("\n--no-save: artefak tidak ditulis.")
        return 0

    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {
            # Seluruh pipeline disimpan utuh (FeatureUnion + classifier) agar
            # transformasi saat pelatihan dan saat inferensi dijamin identik.
            "pipeline": final_pipeline,
            "labels": intents,
            "metadata": metadata,
        },
        ARTIFACT_DIR / "faq_model.joblib",
        compress=3,
    )

    (ARTIFACT_DIR / "metrics.json").write_text(
        json.dumps(
            {
                "dataset": {
                    "total_utterances": len(rows),
                    "intent_count": len(intents),
                    "average_utterances_per_intent": round(len(rows) / len(intents), 2),
                },
                "scenario_primary": {
                    "name": holdout.name,
                    "benchmark": benchmark_holdout,
                },
                "scenario_secondary": {
                    "name": random_split.name,
                    "benchmark": benchmark_random,
                },
                "scenario_tertiary": {
                    "name": panjang_split.name,
                    "benchmark": benchmark_panjang,
                    "train_size": len(panjang_split.x_train),
                    "test_size": len(panjang_split.x_test),
                    "panjang_uji_min_kata": min(
                        len(t.split()) for t in panjang_split.x_test
                    ),
                    "panjang_uji_rata_kata": round(
                        sum(len(t.split()) for t in panjang_split.x_test)
                        / len(panjang_split.x_test),
                        1,
                    ),
                },
                "classification_report_primary": report,
                "vectorizer_params": final_pipeline.named_steps["tfidf"].get_params(),
                "classifier_params": {
                    key: value
                    for key, value in final_pipeline.named_steps["clf"].get_params().items()
                    if key != "n_jobs"
                },
            },
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )
    print(f"\nArtefak model  : {ARTIFACT_DIR / 'faq_model.joblib'}")
    print(f"Metrik evaluasi: {ARTIFACT_DIR / 'metrics.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
