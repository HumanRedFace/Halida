"""Reproduksi jalur evaluasi JUJUR: latih pada x_train, uji pada x_test.

Kebingungan sebelumnya: model tersimpan memprediksi "dokumen_persyaratan"
dengan benar, padahal report mencatat F1 0,00. Sebabnya model tersimpan
dilatih pada SELURUH baris (`trained_on_all_rows: true`), termasuk dua kalimat
yang seharusnya menjadi ujian — jadi ia hanya menghafal, bukan mengenali.

Di sini pipeline dilatih ulang HANYA pada x_train, persis seperti `main()`
melakukannya, lalu diuji pada x_test.
"""

import sys
from pathlib import Path

BACKEND = Path("/Users/mvmho11/Documents/Halida/backend")
sys.path.insert(0, str(BACKEND))

import numpy as np  # noqa: E402

from app.domain.services.text_normalizer import (  # noqa: E402
    NormalizationConfig,
    TextNormalizer,
)
from training.splits import holdout_paraphrase_split  # noqa: E402
from training.train_model import (  # noqa: E402
    build_pipeline,
    build_vocabulary,
    candidate_estimators,
    load_rows,
)

DATA = BACKEND / "data" / "faq_entries.json"
normalizer = TextNormalizer(NormalizationConfig(fuzzy_vocabulary=build_vocabulary(DATA)))
rows = load_rows(normalizer, DATA)
split = holdout_paraphrase_split(rows)

pipa = build_pipeline(candidate_estimators()["TF-IDF + Random Forest"])
pipa.fit(split.x_train, split.y_train)
pred = pipa.predict(split.x_test)

akurasi = (np.array(pred) == np.array(split.y_test)).mean()
print(f"akurasi held-out jujur: {akurasi:.4f}  ({int(akurasi * len(pred))}/{len(pred)})")

pasangan = list(zip(split.x_test, split.y_test, pred))
dok = [p for p in pasangan if p[1] == "dokumen_persyaratan"]
print(f"\ndokumen_persyaratan ({len(dok)} kalimat uji):")
for teks, label, hasil in dok:
    tanda = "BENAR" if hasil == label else f"SALAH -> {hasil}"
    print(f"   {teks!r}\n      {tanda}")

salah = [p for p in pasangan if p[1] != p[2]]
print(f"\ntotal salah: {len(salah)} dari {len(pasangan)}")
for teks, label, hasil in salah:
    print(f"   {teks!r}\n      seharusnya {label} -> dapat {hasil}")
