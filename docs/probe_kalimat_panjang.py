"""Bandingkan kandidat algoritme pada probe kalimat panjang.

MENGAPA SKRIP INI ADA
    Akurasi pada data uji resmi mengukur kalimat parafrase pendek, bukan kalimat
    panjang yang benar-benar diketik pengguna. Memilih algoritme hanya dari angka
    itu berisiko: bisa jadi kandidat yang menang pada kalimat pendek justru kalah
    pada kalimat panjang. Skrip ini mengukur keduanya berdampingan.

    Probe di bawah ditulis dengan pola orang bertanya (pembuka, keterangan
    keadaan, penutup permintaan), panjang 14-30 kata, dan SENGAJA tidak memakai
    kalimat yang ada di basis pengetahuan — kalau ada yang sama, hasilnya bocor.

Dijalankan:
    cd backend && ../.venv/bin/python -m docs.probe_kalimat_panjang
atau:
    cd backend && ../.venv/bin/python ../docs/probe_kalimat_panjang.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

from app.domain.services.text_normalizer import NormalizationConfig, TextNormalizer
from training.train_model import build_vocabulary, load_rows
from training.splits import holdout_paraphrase_split
from training.train_model_types import build_pipeline, candidate_estimators

DATA = BACKEND / "data" / "faq_entries.json"

# Satu kalimat panjang per intent, tidak diambil dari basis pengetahuan.
PROBE: tuple[tuple[str, str], ...] = (
    ("perceraian",
     "permisi pak, saya mau tanya kalau saya ingin mengajukan perceraian karena suami saya "
     "sudah lama tidak memberi nafkah, apa saja yang harus saya siapkan?"),
    ("talak_cerai",
     "apa bedanya kalau suami yang menjatuhkan talak dengan kalau istri yang mengajukan "
     "gugatan cerai ke pengadilan agama?"),
    ("syarat_gugatan",
     "selamat pagi, saya ingin bertanya berkas apa saja yang wajib saya bawa dan lampirkan "
     "saat menyerahkan surat gugatan di pengadilan"),
    ("biaya_perkara",
     "kira-kira berapa uang yang harus saya siapkan untuk membayar biaya perkara dari "
     "pendaftaran sampai saya menerima salinan putusan?"),
    ("prodeo",
     "saya hanya buruh harian dan tidak punya tabungan, apakah saya bisa mengajukan "
     "permohonan supaya tidak membayar biaya perkara sama sekali?"),
    ("alur_pendaftaran",
     "tolong jelaskan urutan langkah yang harus saya lalui mulai dari menyerahkan gugatan "
     "sampai saya dipanggil untuk sidang pertama"),
    ("mediasi",
     "apakah saya wajib datang ke mediasi sebelum hakim memeriksa perkara saya, dan apa "
     "yang terjadi kalau saya tidak datang?"),
    ("sidang_pertama",
     "pada persidangan yang pertama, apakah saya sudah harus membawa semua bukti dan "
     "saksi atau masih bisa saya lengkapi nanti?"),
    ("kuasa_hukum",
     "kalau saya sibuk bekerja dan tidak bisa datang sendiri, bisakah saya memberi kuasa "
     "kepada keluarga untuk mewakili saya di pengadilan?"),
    ("waris",
     "ayah saya baru meninggal dan tidak meninggalkan wasiat, bagaimana cara membagi "
     "rumah warisannya di antara kami empat bersaudara?"),
    ("hak_asuh",
     "setelah kami bercerai, anak saya yang masih balita ikut siapa, dan apa yang menjadi "
     "pertimbangan hakim dalam memutuskan hak asuh?"),
    ("nafkah",
     "mantan suami saya sudah dua tahun tidak membayar nafkah anak sesuai putusan, "
     "bagaimana cara saya menagihnya secara hukum?"),
    ("salinan_putusan",
     "salinan putusan saya hilang saat pindah rumah, apakah saya masih bisa meminta "
     "salinan yang baru di kepaniteraan pengadilan?"),
    ("banding",
     "saya merasa putusan hakim tidak adil dan ingin mengajukan banding, berapa hari "
     "batas waktunya dan apa saja yang harus saya siapkan?"),
    ("gugatan_sederhana",
     "utang tetangga saya hanya tiga juta rupiah, apakah perkara seperti itu bisa "
     "diselesaikan lewat gugatan sederhana?"),
    ("bantuan_hukum",
     "saya tidak mampu menyewa pengacara, apakah di pengadilan ada layanan bantuan hukum "
     "gratis dan bagaimana cara mendaftarnya?"),
    ("ecourt",
     "saya ingin mengajukan gugatan lewat internet tanpa datang ke pengadilan, dokumen apa "
     "saja yang harus saya unggah ke e-court?"),
    ("pidana_perdata",
     "tetangga saya memukul saya, apakah itu termasuk perkara pidana atau perdata, dan ke "
     "mana saya harus melapor?"),
)


def main() -> int:
    normalizer = TextNormalizer(
        NormalizationConfig(fuzzy_vocabulary=build_vocabulary(DATA))
    )
    rows = load_rows(normalizer, DATA)
    split = holdout_paraphrase_split(rows)

    # PROBE disusun (label, teks) — label lebih dulu supaya mudah dibaca.
    # Versi pertama membalik urutannya sehingga yang "diukur" adalah label satu
    # kata, bukan kalimatnya; akibatnya semua kandidat tercetak akurasi 0,0000.
    x_probe = [normalizer.normalize(teks) for _, teks in PROBE]
    y_probe = [label for label, _ in PROBE]

    # Penjaga: kalau probe tidak lagi berupa kalimat panjang, pengukuran ini
    # tidak mengukur apa pun. Lebih baik gagal keras daripada melaporkan 0,0000.
    panjang = [len(t.split()) for t in x_probe]
    if min(panjang) < 8:
        raise SystemExit(
            f"Probe tidak lagi berupa kalimat panjang (min {min(panjang)} kata). "
            f"Periksa urutan tuple PROBE: seharusnya (label, teks)."
        )

    print(f"Latih {len(split.x_train)} | uji resmi {len(split.x_test)} | probe panjang {len(x_probe)}")
    print(f"Panjang probe: {min(panjang)}-{max(panjang)} kata")
    print()
    print(f"{'Kandidat':<32}{'uji resmi':>11}{'probe panjang':>16}{'selisih':>10}")

    hasil: dict[str, dict[str, float]] = {}
    for nama, estimator in candidate_estimators().items():
        pipeline = build_pipeline(estimator)
        pipeline.fit(split.x_train, split.y_train)
        akurasi_uji = float((pipeline.predict(split.x_test) == list(split.y_test)).mean())
        pred_probe = pipeline.predict(x_probe)
        akurasi_probe = float((pred_probe == y_probe).mean())
        hasil[nama] = {"uji": akurasi_uji, "probe": akurasi_probe}
        print(f"{nama:<32}{akurasi_uji:>11.4f}{akurasi_probe:>16.4f}"
              f"{akurasi_probe - akurasi_uji:>+10.4f}")

    terbaik_probe = max(hasil, key=lambda k: hasil[k]["probe"])
    terbaik_uji = max(hasil, key=lambda k: hasil[k]["uji"])
    print()
    print(f"Terbaik pada uji resmi   : {terbaik_uji} ({hasil[terbaik_uji]['uji']:.4f})")
    print(f"Terbaik pada probe panjang: {terbaik_probe} ({hasil[terbaik_probe]['probe']:.4f})")

    # Kesalahan probe dicetak apa adanya: ini yang menentukan apakah selisih
    # antar kandidat berarti, atau hanya satu-dua kalimat yang kebetulan meleset.
    pipeline_rf = build_pipeline(candidate_estimators()["TF-IDF + Random Forest"])
    pipeline_rf.fit(split.x_train, split.y_train)
    # PERHATIAN: zip harus memakai y_probe (label saja), bukan PROBE (tuple
    # teks+label). Versi pertama memakai PROBE sehingga setiap pasangan
    # dibandingkan tuple dengan string dan SEMUA probe tercetak salah padahal
    # prediksinya benar — kegagalan yang menyesatkan ke arah "model rusak".
    prediksi_rf = pipeline_rf.predict(x_probe)
    salah = [
        (teks, benar, dapat)
        for (teks, _), benar, dapat in zip(PROBE, y_probe, prediksi_rf)
        if benar != dapat
    ]
    if salah:
        print(f"\nKesalahan Random Forest pada probe ({len(salah)}):")
        for teks, benar, dapat in salah:
            print(f"  benar={benar:<18} dapat={dapat:<18} {teks[:56]}")
    else:
        print("\nRandom Forest: tidak ada kesalahan pada probe panjang.")

    (Path(__file__).resolve().parent / "artifacts").mkdir(exist_ok=True)
    keluaran = Path(__file__).resolve().parent / "artifacts" / "probe_kalimat_panjang.json"
    keluaran.write_text(json.dumps(hasil, indent=2), encoding="utf-8")
    print(f"\nHasil disimpan: {keluaran}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
