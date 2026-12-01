"""Uji kesesuaian dokumen dengan artefak — penjaga "laporan tidak boleh bohong".

Kenapa berkas ini ada
---------------------
Sebelum berkas ini, `README.md` menyebut akurasi 97,2 %, 18 topik, 378 kalimat,
dan 161 tes. Artefaknya menyebut 92,1 %, 19 topik, 495 kalimat, dan 388 tes.
Tidak ada yang menyadarinya sampai kedua berkas dibuka berdampingan — dan pada
sidang skripsi, satu ketidakcocokan seperti itu cukup untuk mempertanyakan
seluruh laporan.

Dokumen yang diuji di sini HANYA yang mengklaim angka pasti dan dapat diperiksa:
README.md (halaman depan proyek) dan RUNNING.md (panduan operasional). Dokumen
naratif bebas tidak diuji, karena di sana angka memang boleh dikutip dalam
konteks yang lebih longgar.

Batas yang disadari
-------------------
Tes ini memeriksa KEBERADAAN angka yang benar, bukan ketiadaan angka yang salah.
Angka lama seperti "97,2" bisa saja masih tersisa di suatu kalimat dan tidak
tertangkap. Yang dijaga adalah hal yang paling merusak: dokumen yang sama sekali
tidak menyebut angka sebenarnya, sehingga pembaca menyimpulkan model lebih baik
daripada kenyataannya.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
ROOT = BACKEND.parent
METRICS = BACKEND / "artifacts" / "metrics.json"
ENTRIES = BACKEND / "data" / "faq_entries.json"

DOKUMEN = [ROOT / "README.md", ROOT / "RUNNING.md"]

BENCHMARK_UTAMA = "TF-IDF + Random Forest"


def _metrik() -> dict:
    if not METRICS.exists():
        pytest.skip("artefak metrik belum ada")
    return json.loads(METRICS.read_text(encoding="utf-8"))


def _angka_dokumen(nama: Path) -> tuple[str, ...]:
    if not nama.exists():
        pytest.skip(f"{nama.name} tidak ada")
    return tuple(nama.read_text(encoding="utf-8").splitlines())


def _persen_id(nilai: float) -> str:
    """Format persen gaya dokumen: satu desimal, koma sebagai pemisah."""
    return f"{nilai * 100:.1f}".replace(".", ",")


@pytest.mark.parametrize("dokumen", DOKUMEN, ids=lambda p: p.name)
def test_akurasi_utama_sesuai_artefak(dokumen: Path) -> None:
    """Akurasi held-out yang ditulis harus sama dengan artefak."""
    isi = "\n".join(_angka_dokumen(dokumen))
    akurasi = _metrik()["scenario_primary"]["benchmark"][BENCHMARK_UTAMA]["accuracy"]
    diharapkan = _persen_id(akurasi)
    assert diharapkan in isi, (
        f"{dokumen.name} tidak menyebut akurasi artefak ({diharapkan} %). "
        "Perbarui dokumen setelah melatih ulang model."
    )


@pytest.mark.parametrize("dokumen", DOKUMEN, ids=lambda p: p.name)
def test_jumlah_topik_sesuai_basis_pengetahuan(dokumen: Path) -> None:
    isi = "\n".join(_angka_dokumen(dokumen))
    entri = json.loads(ENTRIES.read_text(encoding="utf-8"))["entries"]
    jumlah = len(entri)
    assert f"{jumlah} topik" in isi, (
        f"{dokumen.name} tidak menyebut jumlah topik yang benar ({jumlah})."
    )


def _variasi_angka(n: int) -> tuple[str, ...]:
    """Bentuk penulisan angka yang lazim dipakai dokumen Indonesia.

    Dokumen menulis "2.518 kalimat" (titik sebagai pemisah ribuan, aturan
    Indonesia), sedangkan angka mentah dari JSON adalah "2518". Versi pertama tes
    ini hanya mencari "2518 kalimat" sehingga memvonis dokumen yang sebenarnya
    sudah benar. Kedua bentuk diterima.
    """
    return (str(n), f"{n:,}".replace(",", "."))


@pytest.mark.parametrize("dokumen", DOKUMEN, ids=lambda p: p.name)
def test_jumlah_kalimat_sesuai_artefak(dokumen: Path) -> None:
    isi = "\n".join(_angka_dokumen(dokumen))
    total = _metrik()["dataset"]["total_utterances"]
    assert any(f"{bentuk} kalimat" in isi for bentuk in _variasi_angka(total)), (
        f"{dokumen.name} tidak menyebut jumlah kalimat yang benar ({total})."
    )


@pytest.mark.parametrize("dokumen", DOKUMEN, ids=lambda p: p.name)
def test_jumlah_topik_sesuai_basis_pengetahuan_format_indonesia(dokumen: Path) -> None:
    """Jumlah topik juga boleh ditulis dengan pemisah ribuan bila ≥ 1.000."""
    isi = "\n".join(_angka_dokumen(dokumen))
    jumlah = len(json.loads(ENTRIES.read_text(encoding="utf-8"))["entries"])
    assert any(f"{bentuk} topik" in isi for bentuk in _variasi_angka(jumlah)), (
        f"{dokumen.name} tidak menyebut jumlah topik yang benar ({jumlah})."
    )


def test_readme_tidak_mengeklaim_dataset_sintetis_sebagai_data_latih() -> None:
    """Model aktif dilatih dari 495 kalimat kurasi, bukan 119.985 baris CSV.

    Ini bukan detail sepele: menyebut 119.985 baris sebagai "data latih" di
    laporan membuat klaim metodologi tidak dapat dipertanggungjawabkan, karena
    `train_model.py` tidak membuka CSV tersebut sama sekali.

    Kalimat yang memuat penyangkalan ("tidak dipakai", "bukan bahan") dikecualikan
    — justru kalimat peringatan itulah yang ingin dipertahankan dokumen.
    """
    penyangkalan = ("tidak", "bukan", "jangan")
    pelanggaran = []
    for i, teks in enumerate(_angka_dokumen(ROOT / "README.md")):
        rendah = teks.lower()
        if "data latih" not in rendah or "119" not in rendah:
            continue
        if any(kata in rendah for kata in penyangkalan):
            continue
        pelanggaran.append(f"baris {i + 1}: {teks.strip()[:90]}")

    assert not pelanggaran, (
        "README.md menyebut dataset sintetis sebagai data latih: " + "; ".join(pelanggaran)
    )


def test_running_md_memperingatkan_dataset_sintetis_tidak_aktif() -> None:
    isi = "\n".join(_angka_dokumen(ROOT / "RUNNING.md"))
    assert "tidak" in isi.lower() and "data sintetis" in isi.lower(), (
        "RUNNING.md harus menyatakan bahwa dataset sintetis bukan bahan model aktif."
    )


def test_jumlah_tes_yang_diklaim_sesuai_kenyataan() -> None:
    """Jumlah tes di README harus sama dengan jumlah tes yang benar-benar terkumpul.

    Kenapa dijalankan lewat pytest, bukan dengan menghitung `def test_`?
        Versi pertama tes ini menghitung baris `def test_` dan menyimpulkan ada
        142 fungsi — lalu menuduh README berbohong saat menyebut 388. Padahal
        keduanya benar: 142 adalah jumlah FUNGSI, sedangkan satu fungsi
        ber-`parametrize` menghasilkan banyak TES. Membandingkan dua besaran
        berbeda membuat tes memvonis dokumen yang sebenarnya akurat.

        Yang benar: kumpulkan tes lewat pytest itu sendiri, lalu bandingkan
        dengan angka yang diklaim. Batas atas saja yang diuji (klaim ≤ nyata),
        karena menambah tes tanpa memperbarui README adalah keadaan yang wajar
        dan tidak merugikan pembaca.
    """
    import re
    import subprocess
    import sys

    isi = "\n".join(_angka_dokumen(ROOT / "README.md"))
    cocok = re.search(r"(\d+)\s+tes", isi)
    if cocok is None:
        pytest.skip("README tidak menyebut jumlah tes")
    diklaim = int(cocok.group(1))

    hasil = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "tests"],
        cwd=BACKEND,
        capture_output=True,
        text=True,
        timeout=300,
    )
    if hasil.returncode not in (0, 5):
        pytest.skip(f"pytest --collect-only gagal: {hasil.returncode}")

    # Baris ringkasan berbentuk "388 tests collected in 1.23s".
    ringkasan = re.search(r"(\d+)\s+tests?\s+collected", hasil.stdout)
    if ringkasan is None:
        pytest.skip("tidak menemukan baris ringkasan collect-only")
    nyata = int(ringkasan.group(1))

    assert diklaim <= nyata, (
        f"README mengklaim {diklaim} tes, nyatanya hanya {nyata} tes terkumpul. "
        "Klaim berlebih harus diturunkan."
    )
