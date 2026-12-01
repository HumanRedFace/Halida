"""Ukur perilaku katup bukti domain pada pertanyaan nyata. Alat diagnosa."""

from __future__ import annotations

import json
from pathlib import Path

from app.domain.services.confidence_policy import ConfidencePolicy
from app.domain.services.domain_evidence import periksa_dengan_koreksi
from app.domain.services.text_normalizer import TextNormalizer
from app.infrastructure.ml.random_forest_classifier import RandomForestIntentClassifier

B = Path(__file__).resolve().parents[1]
clf = RandomForestIntentClassifier(B / "artifacts" / "faq_model.joblib", TextNormalizer())
entri = json.loads((B / "data" / "faq_entries.json").read_text(encoding="utf-8"))["entries"]
kk = frozenset({k.lower() for e in entri for k in e["keywords"]})
pol = ConfidencePolicy()

TANYA = [
    "berkas apa aja yg hrs disiapin",
    "biaya masuk kolam renang",
    "cara arsip dokumen di google drive",
    "berapa biaya sidang",
    "dokumen apa saja yang diperlukan untuk pendaftaran perkara perdata permohonan",
    "biaya cerai",
    "syarat cerai",
    "sisa panjar saya kapan dikembalikan",
]

for q in TANYA:
    p = clf.classify(q)
    b = periksa_dengan_koreksi(q, q, kk)
    band = pol.band(p).name
    print(f"{q[:56]:<58} conf={p.confidence:.3f} band={band}")
    print(f"    umum={b.hanya_kata_umum} cocok={b.kata_cocok[:4]} -> {p.intent}")
