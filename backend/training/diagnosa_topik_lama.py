"""Lihat topik lama mana yang turun saat 67 topik dokumen masuk.

Dipakai saat menyelidiki hasil `ukur_dampak_topik_baru`: akurasi gabungan naik
tetapi akurasi pada 19 topik lama turun. Skrip ini menunjukkan topik mana yang
menanggung penurunan itu, beserta contoh kalimat yang salah klasifikasi —
supaya perbaikannya berdasarkan bukti, bukan tebakan.

    cd backend
    ../.venv/bin/python -m training.diagnosa_topik_lama
"""

from __future__ import annotations

import json
import sys
from collections import Counter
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


def _baris(entri: list[dict], normalizer: TextNormalizer) -> list[tuple[str, str]]:
    hasil = []
    for e in entri:
        for t in [e["question"], *e.get("variants", []), *e.get("slang_variants", [])]:
            n = normalizer.normalize(t)
            if n:
                hasil.append((n, e["intent"]))
    return hasil


def main() -> int:
    normalizer = TextNormalizer()
    lama = json.loads((DATA / "faq_entries.json").read_text(encoding="utf-8"))["entries"]
    standar = json.loads((DATA / "standar_pelayanan.json").read_text(encoding="utf-8"))
    baru = bangun_entri_dari_dokumen(standar)

    baris_lama = _baris(lama, normalizer)
    baris_baru = _baris(baru, normalizer)
    data = baris_lama + baris_baru
    x = [t for t, _ in data]
    y = [k for _, k in data]
    label_lama = {k for _, k in baris_lama}

    pipeline = Pipeline(
        [
            ("tfidf", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)),
            ("clf", LogisticRegression(max_iter=2000, random_state=RANDOM_STATE)),
        ]
    )
    cv = StratifiedKFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_STATE)
    pred = cross_val_predict(pipeline, x, y, cv=cv, n_jobs=-1)

    laporan = classification_report(y, pred, output_dict=True, zero_division=0)
    print("=== 19 topik LAMA, diukur saat 86 kelas aktif ===")
    turun = []
    for k in sorted(label_lama):
        r = laporan[k]
        tanda = "   <== perlu perhatian" if r["f1-score"] < 0.80 else ""
        print(f"  {k:<22} presisi {r['precision']:.2f}  recall {r['recall']:.2f}  f1 {r['f1-score']:.2f}{tanda}")
        if r["f1-score"] < 0.80:
            turun.append(k)

    print("\n=== kalimat lama yang salah klasifikasi ===")
    for k in turun:
        salah = [(x[i], pred[i]) for i in range(len(y)) if y[i] == k and pred[i] != k]
        if not salah:
            continue
        print(f"\n  {k}  ({len(salah)} salah)")
        for teks, tebak in salah[:3]:
            print(f"    '{teks[:78]}'")
            print(f"      -> ditebak {tebak}")
        sebaran = Counter(t for _, t in salah)
        print(f"    paling sering ditebak sebagai: {sebaran.most_common(3)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
