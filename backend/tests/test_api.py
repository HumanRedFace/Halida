"""Uji endpoint HTTP dengan TestClient (memakai artefak model sungguhan)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.config.settings import get_settings
from app.main import create_app


@pytest.fixture(scope="module")
def client() -> TestClient:
    settings = get_settings()
    if not settings.artifact_path.exists():
        pytest.skip("Artefak model belum ada — jalankan `python -m training.train_model`.")
    with TestClient(create_app()) as test_client:
        yield test_client


def _jumlah_intent_basis_pengetahuan() -> int:
    """Jumlah entri di `faq_entries.json` — sumber kebenaran, bukan konstanta.

    Fungsi ini sengaja membaca berkas datanya langsung, bukan `metrics.json`.
    Bila keduanya berbeda, `test_health_accuracy_matches_artifact_metrics` yang
    akan menangkapnya; di sini yang diuji cuma "apakah API melaporkan isi basis
    pengetahuannya sendiri".
    """
    import json

    settings = get_settings()
    return len(json.loads(settings.data_path.read_text(encoding="utf-8"))["entries"])


def test_health_reports_ready_model(client: TestClient) -> None:
    """Angka intent di /health harus sama dengan jumlah intent di basis pengetahuan.

    Dulu angka 19 ditulis mati di sini. Setelah 67 standar pelayanan dari
    DATA.docx masuk, konstanta itu gagal padahal sistemnya benar. Sekarang yang
    diuji adalah KONSISTENSI terhadap `faq_entries.json`, bukan sebuah angka yang
    kebetulan berlaku satu kali.
    """
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["model_ready"] is True
    assert payload["intents"] == _jumlah_intent_basis_pengetahuan()
    assert payload["model_accuracy"] is not None and payload["model_accuracy"] > 0.5


def test_health_accuracy_matches_artifact_metrics(client: TestClient) -> None:
    """Angka di /health harus sama dengan yang tercatat di metrics.json.

    Pernah terjadi: log startup mencetak akurasi 0.000 sementara /health
    menampilkan 0,722, karena keduanya membaca kunci metadata yang berbeda.
    Uji ini membandingkan langsung dengan berkas metrik hasil pelatihan.
    """
    import json

    settings = get_settings()
    metrics_path = settings.artifact_path.parent / "metrics.json"
    if not metrics_path.exists():
        pytest.skip("metrics.json belum ada.")

    expected = json.loads(metrics_path.read_text())["scenario_primary"]["benchmark"][
        "TF-IDF + Random Forest"
    ]["accuracy"]
    reported = client.get("/health").json()["model_accuracy"]
    assert reported == pytest.approx(expected, abs=1e-9)


def test_topics_endpoint_lists_all_topics(client: TestClient) -> None:
    response = client.get("/api/v1/topics")
    assert response.status_code == 200
    payload = response.json()

    assert payload["total_topics"] == _jumlah_intent_basis_pengetahuan()
    assert len(payload["topics"]) == payload["total_topics"]

    # total_utterances adalah jumlah SELURUH kalimat (pertanyaan kanonik +
    # parafrase), bukan jumlah topik. Kedua angka ini pernah tertukar dan
    # lolos tanpa terdeteksi karena tesnya ikut mengunci angka yang salah.
    # Diperiksa sebagai invarian terhadap isi katalog, bukan angka mati.
    expected = sum(topic["question_count"] for topic in payload["topics"])
    assert payload["total_utterances"] == expected
    assert payload["total_utterances"] > payload["total_topics"]


def test_ask_returns_relevant_topic(client: TestClient) -> None:
    response = client.post(
        "/api/v1/ask",
        json={"question": "Saya mau mengajukan gugatan cerai, ke pengadilan mana?"},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["intent"] in {"perceraian", "talak_cerai"}
    assert payload["confidence"] > 0.3
    assert payload["answer"]


def test_ask_rejects_too_short_question(client: TestClient) -> None:
    response = client.post("/api/v1/ask", json={"question": "??"})
    assert response.status_code == 422


def test_ask_gibberish_falls_back(client: TestClient) -> None:
    response = client.post("/api/v1/ask", json={"question": "zzz qqq xxx yyy"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["is_fallback"] is True
    assert payload["alternatives"]
