"""Komponen bersama pipeline pelatihan (tanpa efek samping saat di-import)."""

from __future__ import annotations

from dataclasses import dataclass

from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.svm import LinearSVC

RANDOM_STATE = 42

# TF-IDF pada tingkat KATA: menangkap istilah hukum yang khas
# ("prodeo", "posita", "eksekusi") beserta rangkaiannya.
WORD_TFIDF_PARAMS: dict = {
    "analyzer": "word",
    "ngram_range": (1, 2),
    "min_df": 1,
    "max_df": 0.9,
    "sublinear_tf": True,
    "strip_accents": "unicode",
    "token_pattern": r"(?u)\b\w+\b",
}

# TF-IDF pada tingkat KARAKTER: inilah yang membuat sistem tahan typo dan
# singkatan. "sya" dan "saya" berbagi banyak 3-gram karakter ("sya", "aya"),
# sehingga tetap berdekatan di ruang vektor tanpa perlu kamus lengkap.
# Ukuran n-gram 2-5 dipilih dari percobaan: 3-5 saja sudah baik, 2-5 lebih baik
# karena menangkap awalan pendek seperti "pr" pada "prodeo".
CHAR_TFIDF_PARAMS: dict = {
    "analyzer": "char_wb",
    "ngram_range": (2, 5),
    "min_df": 1,
    "max_df": 0.95,
    "sublinear_tf": True,
}

# Tetap disediakan agar kode lama/eksperimen yang mengimpor TFIDF_PARAMS
# tidak rusak; nilainya sama dengan konfigurasi kata.
TFIDF_PARAMS: dict = WORD_TFIDF_PARAMS

# Hasil tuning Random Forest (dipilih lewat 5-fold CV pada data latih saja,
# lihat docs/_tune_rf.py):
#   max_features="sqrt" (nilai lama) : CV 0.8159 - terlalu sedikit fitur per
#                                      percabangan ketika fitur mencapai ribuan
#   max_features="log2"              : CV 0.8451 - terbaik
# class_weight="balanced" dipakai karena jumlah kalimat antar topik tidak sama.
RF_PARAMS: dict = {
    "n_estimators": 500,
    "max_depth": None,
    "min_samples_leaf": 1,
    "max_features": "log2",
    "class_weight": "balanced",
    "criterion": "gini",
    "random_state": RANDOM_STATE,
    "n_jobs": -1,
}


@dataclass(frozen=True, slots=True)
class TrainingRow:
    text: str
    label: str
    group: str


def build_features() -> FeatureUnion:
    """Gabungan fitur kata + karakter dalam satu blok TF-IDF."""
    return FeatureUnion(
        [
            ("kata", TfidfVectorizer(**WORD_TFIDF_PARAMS)),
            ("karakter", TfidfVectorizer(**CHAR_TFIDF_PARAMS)),
        ]
    )


def build_pipeline(estimator) -> Pipeline:
    return Pipeline(steps=[("tfidf", build_features()), ("clf", estimator)])


def candidate_estimators() -> dict:
    """Kandidat pembanding — dipakai untuk tabel benchmarking skripsi."""
    return {
        "TF-IDF + Random Forest": RandomForestClassifier(**RF_PARAMS),
        "TF-IDF + Logistic Regression": LogisticRegression(
            max_iter=3000, C=10, random_state=RANDOM_STATE, class_weight="balanced"
        ),
        "TF-IDF + Linear SVM": LinearSVC(random_state=RANDOM_STATE, class_weight="balanced"),
        "TF-IDF + Complement NB": ComplementNB(alpha=0.1),
    }
