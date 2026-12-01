"""Uji endpoint umpan balik & rekap antrean lewat HTTP sungguhan.

Yang dijaga:
  * tombol "tidak membantu" benar-benar sampai ke antrean, bukan hanya
    mengembalikan 200 dengan senyum;
  * endpoint rekap TIDAK terbuka secara bawaan — ia membuka informasi tentang
    pertanyaan warga;
  * rekap menyebut apakah teks disimpan, supaya panitia tidak salah mengira
    dirinya bisa membaca pertanyaan padahal yang ada hanya sidik.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.domain.review import AlasanTinjauan
from app.infrastructure.config.settings import get_settings
from app.interface.http.dependencies import get_container
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Klien dengan antrean diarahkan ke folder sementara.

    Tanpa ini, tes akan menulis ke artifacts/review_queue.jsonl milik proyek —
    mengotori data nyata dengan kejadian buatan.
    """
    get_container.cache_clear()
    settings = get_settings()
    monkeypatch.setattr(settings, "review_queue_path", tmp_path / "review.jsonl")

    if not settings.artifact_path.exists():
        pytest.skip("Artefak model belum ada — jalankan `python -m training.train_model`.")

    with TestClient(create_app()) as test_client:
        yield test_client
    get_container.cache_clear()


def _antrean(tmp_path: Path) -> list[dict]:
    jalur = tmp_path / "review.jsonl"
    if not jalur.exists():
        return []
    return [json.loads(baris) for baris in jalur.read_text().splitlines() if baris.strip()]


def test_umpan_balik_tidak_membantu_tersimpan(client: TestClient, tmp_path: Path) -> None:
    jawaban = client.post(
        "/api/v1/ask", json={"question": "berapakah biaya perkara di pengadilan negeri"}
    ).json()

    respons = client.post(
        "/api/v1/feedback",
        json={
            "question": "berapakah biaya perkara di pengadilan negeri",
            "helpful": False,
            "intent": jawaban["intent"],
            "topic": jawaban["topic"],
            "confidence": jawaban["confidence"],
            "band": jawaban["band"],
        },
    )
    assert respons.status_code == 200
    assert respons.json()["accepted"] is True

    baris = _antrean(tmp_path)
    assert baris, "Penilaian harus tercatat di antrean."
    assert baris[0]["alasan"] == AlasanTinjauan.DINILAI_TIDAK_MEMBANTU.value
    assert baris[0]["topik"] == jawaban["topic"]


def test_umpan_balik_membantu_tersimpan(client: TestClient, tmp_path: Path) -> None:
    client.post(
        "/api/v1/feedback",
        json={"question": "apa syarat gugatan", "helpful": True},
    )
    baris = _antrean(tmp_path)
    assert baris[0]["alasan"] == AlasanTinjauan.DINILAI_MEMBANTU.value


def test_pertanyaan_kosong_ditolak_422(client: TestClient) -> None:
    respons = client.post("/api/v1/feedback", json={"question": "", "helpful": True})
    assert respons.status_code == 422


def test_penolakan_pertanyaan_tercatat_otomatis(client: TestClient, tmp_path: Path) -> None:
    """Bukti ujung-ke-ujung: pertanyaan ngawur masuk antrean tanpa tombol apa pun."""
    client.post("/api/v1/ask", json={"question": "harga iphone terbaru"})
    baris = _antrean(tmp_path)
    assert any(b["alasan"] == AlasanTinjauan.DITOLAK_TANPA_BUKTI.value for b in baris)


def test_rekap_mati_secara_bawaan(client: TestClient) -> None:
    """Endpoint rekap tidak boleh terbuka tanpa diminta.

    404, bukan 403: endpoint yang tidak diaktifkan memang tidak ada bagi
    pemanggil luar; 403 justru membocorkan bahwa ia ada.
    """
    assert get_settings().review_endpoint_aktif is False
    assert client.get("/api/v1/review/summary").status_code == 404


def test_rekap_menyebut_status_penyimpanan_teks(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "review_endpoint_aktif", True)
    client.post("/api/v1/ask", json={"question": "harga iphone terbaru"})

    payload = client.get("/api/v1/review/summary").json()
    assert payload["total"] >= 1
    assert payload["teks_disimpan"] is False
    assert payload["per_alasan"]
    assert payload["pertanyaan_berulang"]


def test_e_court_dijawab_setelah_perbaikan_kata_kunci(client: TestClient) -> None:
    """Regresi bug nyata: \"e court ... daftar\" dulu ditolak meski topiknya ada.

    Dijalankan lewat HTTP dengan model sungguhan — bukan unit test penjaga —
    karena bug ini hanya tampak pada rangkaian penuh: normalisasi, penjaga bukti
    domain, dan pemilihan jawaban.
    """
    payload = client.post(
        "/api/v1/ask", json={"question": "e court itu apa dan bagaimana daftarnya"}
    ).json()
    assert payload["intent"] == "ecourt"
    assert payload["is_fallback"] is False
