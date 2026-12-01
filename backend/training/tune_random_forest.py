"""Pencarian hyperparameter Random Forest (hanya pada data latih).

Dijalankan terpisah agar hasil tuning dapat dilaporkan apa adanya:
    python -m training.tune_random_forest

Grid sengaja kecil karena dataset kecil — grid besar pada 177 kalimat
hanya akan menghasilkan overfitting pada skor validasi silang.
"""

from __future__ import annotations

import json
from pathlib import Path

from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.model_selection import GridSearchCV, StratifiedKFold
from sklearn.pipeline import Pipeline

from training.splits import holdout_paraphrase_split
from training.train_model_types import RANDOM_STATE, TFIDF_PARAMS, TrainingRow

BACKEND_ROOT = Path(__file__).resolve().parents[1]

PARAM_GRID: dict = {
    "tfidf__ngram_range": [(1, 1), (1, 2), (1, 3)],
    "tfidf__min_df": [1, 2],
    "tfidf__sublinear_tf": [True, False],
    "clf__n_estimators": [200, 400, 800],
    "clf__max_features": ["sqrt", "log2", None],
    "clf__class_weight": ["balanced_subsample", None],
}


def run(rows: list[TrainingRow]) -> dict:
    split = holdout_paraphrase_split(rows)
    pipeline = Pipeline(
        steps=[
            ("tfidf", TfidfVectorizer(**TFIDF_PARAMS)),
            (
                "clf",
                RandomForestClassifier(random_state=RANDOM_STATE, n_jobs=-1),
            ),
        ]
    )
    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)
    search = GridSearchCV(
        pipeline,
        param_grid=PARAM_GRID,
        scoring="f1_macro",
        cv=cv,
        n_jobs=-1,
        verbose=1,
        refit=True,
    )
    search.fit(split.x_train, split.y_train)

    best = search.best_estimator_
    predictions = best.predict(split.x_test)
    from sklearn.metrics import accuracy_score, f1_score

    result = {
        "best_cv_macro_f1": float(search.best_score_),
        "heldout_accuracy": float(accuracy_score(split.y_test, predictions)),
        "heldout_macro_f1": float(f1_score(split.y_test, predictions, average="macro", zero_division=0)),
        "best_params": {key: str(value) for key, value in search.best_params_.items()},
        "grid_size": int(len(search.cv_results_["params"])),
        "candidates_evaluated": len(search.cv_results_["params"]),
    }
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    from app.domain.services.text_normalizer import TextNormalizer
    from training.train_model import load_rows

    rows = load_rows(TextNormalizer(), BACKEND_ROOT / "data" / "faq_entries.json")
    out = run(rows)
    (BACKEND_ROOT / "artifacts" / "tuning_rf.json").parent.mkdir(parents=True, exist_ok=True)
    (BACKEND_ROOT / "artifacts" / "tuning_rf.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
