"""Bandingkan report tersimpan dengan prediksi model tersimpan, per classifier."""

import json
import sys
from pathlib import Path

BACKEND = Path("/Users/mvmho11/Documents/Halida/backend")
sys.path.insert(0, str(BACKEND))

import joblib  # noqa: E402
import numpy as np  # noqa: E402
from sklearn.metrics import classification_report  # noqa: E402

from app.domain.services.text_normalizer import (  # noqa: E402
    NormalizationConfig,
    TextNormalizer,
)
from training.splits import holdout_paraphrase_split  # noqa: E402
from training.train_model import build_vocabulary, load_rows  # noqa: E402

DATA = BACKEND / "data" / "faq_entries.json"
normalizer = TextNormalizer(NormalizationConfig(fuzzy_vocabulary=build_vocabulary(DATA)))
rows = load_rows(normalizer, DATA)
split = holdout_paraphrase_split(rows)

bundel = joblib.load(BACKEND / "artifacts" / "faq_model.joblib")
print("metadata:", json.dumps(bundel.get("metadata", {}), ensure_ascii=False)[:300])
print("classifier di pipeline:", type(bundel["pipeline"]).__name__)
if hasattr(bundel["pipeline"], "named_steps"):
    print("steps:", list(bundel["pipeline"].named_steps))

model = bundel["pipeline"]
pred = model.predict(split.x_test)
rep = classification_report(split.y_test, pred, output_dict=True, zero_division=0)
print("\ndokumen_persyaratan (model tersimpan):", rep.get("dokumen_persyaratan"))
print("akurasi model tersimpan:", (np.array(pred) == np.array(split.y_test)).mean())

m = json.loads((BACKEND / "artifacts" / "metrics.json").read_text(encoding="utf-8"))
tersimpan = m["classification_report_primary"]
if isinstance(tersimpan, str):
    for baris in tersimpan.splitlines():
        if "dokumen_persyaratan" in baris:
            print("di metrics.json      :", baris.strip())
