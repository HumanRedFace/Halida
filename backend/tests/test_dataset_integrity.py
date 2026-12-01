"""Tes integritas dataset sintetis dan aturan validasi pertanyaan.

Kenapa tes ini ada?
  Dataset 119.988 baris dibangkitkan oleh skrip, bukan ditulis tangan. Yang mudah
  rusak tanpa terlihat justru sifat-sifat yang menjamin labelnya sahih: tidak ada
  kebocoran antar split, kelas seimbang, dan tidak ada baris duplikat. Kalau salah
  satunya jebol, akurasi model naik palsu dan tidak ada yang menyadarinya.

  Berkas ini juga mengunci aturan validasi: penolakan pertanyaan harus berdasarkan
  ISI (huruf/angka), bukan panjang. Aturan berbasis panjang pernah menolak "Hi"
  sekaligus meloloskan "????????".
"""

from __future__ import annotations

import csv
import json
import random
from collections import Counter, defaultdict
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.application.use_cases.answer_faq import AnswerFaqUseCase, InvalidQuestionError
from app.domain.entities import IntentPrediction
from app.domain.services.confidence_policy import ConfidencePolicy
from app.domain.services.text_normalizer import NormalizationConfig, TextNormalizer
from training.augment import augment
from training.build_dataset import group_of

BACKEND = Path(__file__).resolve().parent.parent

# Batas panjang paragraf pengantar untuk entri yang punya rincian berbutir.
# Bila pengantar ikut memuat daftar, pengguna melihat isi yang sama dua kali:
# sekali sebagai paragraf bertitik-koma, sekali sebagai poin. Itu persis
# keluhan yang membuat `sections` dibuat.
MAKS_PENGANTAR = 260
DATASET = BACKEND / "data" / "faq_synthetic.csv"
FAQ = BACKEND / "data" / "faq_entries.json"
PROBE = BACKEND / "data" / "holdout_probe.json"

TARGET_ROWS = 100_000


def _dataset() -> Iterator[dict[str, str]]:
    """Alirkan baris dataset. Di-cache per modul agar CSV 14 MB dibaca sekali."""
    return csv.DictReader(DATASET.open(encoding="utf-8"))


@pytest.fixture(scope="module")
def rows() -> list[dict[str, str]]:
    with DATASET.open(encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


# --- Dataset ---------------------------------------------------------------


def test_dataset_meets_target_rows(rows: list[dict[str, str]]) -> None:
    assert len(rows) >= TARGET_ROWS, f"hanya {len(rows):,} baris"


def test_every_intent_has_equal_rows(rows: list[dict[str, str]]) -> None:
    """Kelas tidak seimbang membuat model condong ke kelas terbanyak.

    Jumlahnya TIDAK dibandingkan dengan `faq_entries.json`, karena keduanya
    memang berbeda dan perbedaan itu disengaja: `faq_synthetic.csv` dibangkitkan
    saat basis pengetahuan masih 19 topik dan tidak dibangkitkan ulang setelah 67
    standar pelayanan masuk. CSV ini juga bukan bahan model aktif (lihat
    `test_readme_tidak_mengeklaim_dataset_sintetis_sebagai_data_latih`).

    Yang tetap wajib dijaga:
      * setiap intent di CSV punya jumlah baris yang sama;
      * setiap intent di CSV benar-benar ada di basis pengetahuan — label asing
        berarti CSV memuat kelas yang tidak bisa dijawab sistem.
    """
    intent_basis = {
        e["intent"] for e in json.loads(FAQ.read_text(encoding="utf-8"))["entries"]
    }
    per_intent = Counter(row["intent"] for row in rows)
    assert set(per_intent) <= intent_basis, (
        f"CSV memuat intent yang tidak ada di basis pengetahuan: "
        f"{sorted(set(per_intent) - intent_basis)[:5]}"
    )
    assert len(set(per_intent.values())) == 1, dict(per_intent)


def test_no_group_leaks_across_splits(rows: list[dict[str, str]]) -> None:
    """Inti kejujuran evaluasi: satu kalimat seed tidak boleh ada di dua split."""
    splits: dict[str, set[str]] = defaultdict(set)
    for row in rows:
        splits[row["group_id"]].add(row["split"])
    bocor = {grup: nilai for grup, nilai in splits.items() if len(nilai) > 1}
    assert not bocor, f"{len(bocor)} grup bocor, contoh: {list(bocor)[:3]}"


def test_entri_berpoin_punya_pengantar_pendek() -> None:
    """Entri dengan `sections` tidak boleh mengulang daftar di `answer`."""
    data = json.loads(FAQ.read_text(encoding="utf-8"))
    berpoin = [e for e in data["entries"] if e.get("sections")]
    assert berpoin, "harus ada minimal satu entri berpoin"

    for entri in berpoin:
        assert len(entri["answer"]) <= MAKS_PENGANTAR, (
            f"{entri['intent']}: pengantar {len(entri['answer'])} karakter, "
            f"melebihi {MAKS_PENGANTAR} — akan menduplikasi daftar"
        )


def test_setiap_bagian_punya_judul_dan_butir() -> None:
    """Struktur poin harus utuh; bagian tanpa butir akan tampil sebagai judul kosong."""
    data = json.loads(FAQ.read_text(encoding="utf-8"))
    for entri in data["entries"]:
        for bagian in entri.get("sections", []):
            assert bagian["title"].strip(), f"{entri['intent']}: judul bagian kosong"
            assert len(bagian["points"]) >= 2, (
                f"{entri['intent']}/{bagian['title']}: butir < 2, "
                "tidak layak jadi daftar"
            )
            assert all(b.strip() for b in bagian["points"])


def test_splits_are_only_the_known_three(rows: list[dict[str, str]]) -> None:
    assert {row["split"] for row in rows} == {"train", "val", "test"}


def test_no_duplicate_texts(rows: list[dict[str, str]]) -> None:
    """Baris identik tidak menambah informasi, hanya menggandakan bobot kelas."""
    teks = [row["text"].lower().strip() for row in rows]
    assert len(teks) == len(set(teks))


def test_rows_are_populated(rows: list[dict[str, str]]) -> None:
    assert all(row["text"].strip() for row in rows)
    assert all(row["intent"].strip() for row in rows)


def test_group_hash_matches_builder(rows: list[dict[str, str]]) -> None:
    """Hash di CSV harus dapat dihitung ulang dari kalimat seed mentah.

    Pernah salah: hash dihitung dari teks yang sudah dinormalisasi, sehingga
    filter data latih tidak menemukan apa pun dan latih menjadi kosong.
    """
    grup_csv = {row["group_id"] for row in rows}
    raw = json.loads(FAQ.read_text(encoding="utf-8"))
    cocok = sum(
        1
        for entry in raw["entries"]
        for teks in [entry["question"], *entry.get("variants", []), *entry.get("slang_variants", [])]
        if group_of(entry["intent"], teks) in grup_csv
    )
    assert cocok >= 370, f"hanya {cocok} kalimat seed terpetakan"


def test_probe_disjoint_from_dataset(rows: list[dict[str, str]]) -> None:
    """Set probe harus benar-benar asing; kalau tidak, angkanya tidak bermakna."""
    probe = json.loads(PROBE.read_text(encoding="utf-8"))
    teks_probe = {
        teks.lower()
        for bagian in ("probes", "hard")
        for item in probe.get(bagian, [])
        for teks in item["texts"]
    }
    assert teks_probe, "set probe kosong"
    assert not (teks_probe & {row["text"].lower() for row in rows})


# --- Augmentasi ------------------------------------------------------------


@pytest.mark.parametrize("level", [1, 2, 3])
def test_augmentation_is_deterministic(level: int) -> None:
    """Seed sama harus menghasilkan teks sama, agar dataset dapat dibangun ulang."""
    dasar = "berapa biaya perkara di pengadilan"
    assert augment(dasar, random.Random(11), level) == augment(dasar, random.Random(11), level)


def test_augmentation_never_returns_empty() -> None:
    assert all(
        augment("apa syarat gugatan perdata", random.Random(seed), 3)[0].strip()
        for seed in range(40)
    )


def test_augmentation_rejects_unknown_level() -> None:
    with pytest.raises(ValueError):
        augment("uji", random.Random(1), 9)


# --- Validasi pertanyaan ---------------------------------------------------


class _Repo:
    """Stub sesuai FaqRepositoryPort — bukan tiruan sebagian."""

    def get(self, faq_id: str) -> None:
        return None

    def get_by_intent(self, intent: str) -> None:
        return None

    def list_all(self) -> list:
        return []

    def list_topics(self, limit: int | None = None) -> list:
        return []


class _Classifier:
    def classify(self, text: str) -> IntentPrediction:
        return IntentPrediction(
            intent="mediasi", confidence=0.9, scores={"mediasi": 0.9, "biaya_perkara": 0.05}
        )


@pytest.fixture()
def use_case() -> AnswerFaqUseCase:
    return AnswerFaqUseCase(
        _Classifier(), _Repo(), TextNormalizer(NormalizationConfig()), ConfidencePolicy()
    )


@pytest.mark.parametrize("pertanyaan", ["??", "...", "   ", "!!!", "?!?!", "-"])
def test_question_without_letters_is_rejected(
    use_case: AnswerFaqUseCase, pertanyaan: str
) -> None:
    """Tanda baca saja bukan pertanyaan; jangan dilayani seolah-olah valid."""
    with pytest.raises(InvalidQuestionError):
        use_case.execute(pertanyaan)


@pytest.mark.parametrize("pertanyaan", ["Hi", "p", "ok"])
def test_short_greeting_is_served(use_case: AnswerFaqUseCase, pertanyaan: str) -> None:
    """Sapaan pendek harus diarahkan ke topik, bukan ditolak sebagai galat."""
    hasil = use_case.execute(pertanyaan)
    assert hasil.answer
