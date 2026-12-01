"""Uji model 86 topik dengan kalimat yang TIDAK ada di data latih mana pun.

Kenapa berkas ini ada
---------------------
Setelah 67 topik dokumen masuk, akurasi held-out paraphrase naik ke 0,9884.
Angka setinggi itu wajib dicurigai: 67 entri baru memakai pola kalimat yang sama
("berapa lama proses X", "syarat X apa saja"), sehingga model bisa menghafal
POLA, bukan memahami maksud.

Uji ini memakai kalimat yang benar-benar baru, ditulis dengan bentuk yang tidak
ada di template mana pun — termasuk singkatan, typo, dan bahasa lisan.

Catatan penting tentang cara membaca hasilnya
---------------------------------------------
Sebagian "salah" di sini BUKAN kesalahan model, melainkan label uji yang keliru:
dokumen memang memuat beberapa standar yang mirip (mis. "Panggilan Sidang pada
E-Court" dan permohonan e-Court; "Permohonan Banding" perdata dan pidana). Kalau
model memilih salah satu dari pasangan yang mirip itu, kalimat ujinya yang
ambigu — bukan modelnya yang rusak. Karena itu kolom `kembar` di bawah menandai
pasangan yang memang mirip di dokumen.

    cd backend
    ../.venv/bin/python -m training.uji_kalimat_baru
"""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.domain.services.text_normalizer import TextNormalizer  # noqa: E402
from app.infrastructure.ml.random_forest_classifier import (  # noqa: E402
    RandomForestIntentClassifier,
)

ARTIFACT = BACKEND_ROOT / "artifacts" / "faq_model.joblib"

# (kalimat uji, intent yang benar menurut dokumen)
UJI: list[tuple[str, str]] = [
    # --- 19 topik lama ---
    ("mau cerai, syaratnya apa aja", "talak_cerai"),
    ("biaya sidang berapa ya", "biaya_perkara"),
    ("gak punya duit buat berperkara gimana", "prodeo"),
    ("alur daftar perkara gimana sih", "alur_pendaftaran"),
    ("mediasi itu wajib gak", "mediasi"),
    ("warisan dibagi gimana kalau bapak meninggal", "waris"),
    ("hak asuh anak jatuh ke siapa", "hak_asuh"),
    ("berapa nafkah setelah cerai", "nafkah"),
    # --- topik dokumen ---
    ("sisa panjar saya kapan dikembalikan", "pengembalian_sisa_panjar_perkara_17"),
    ("uang lebih bayar perkara minta balik caranya", "pengembalian_sisa_panjar_perkara_17"),
    ("grasi itu apa dan siapa yang bisa minta", "upaya_hukum_grasi_36"),
    ("terpidana mau minta grasi presiden", "upaya_hukum_grasi_36"),
    ("eksekusi putusan pembayaran utang", "perkara_perdata_permohonan_eksekusi_6"),
    ("lawan tidak mau bayar padahal sudah putusan", "perkara_perdata_permohonan_eksekusi_6"),
    ("tanah saya mau di konsignasi", "perkara_perdata_permohonan_konsignasi_5"),
    ("legalisasi surat di bawah tangan", "legalisasi_surat_akta_di_61"),
    ("waarmerking surat perjanjian", "legalisasi_surat_akta_di_61"),
    ("minta surat keterangan elektronik eraterang", "surat_keterangan_elektronik_melalui_59"),
    ("perpanjangan penahanan oleh penyidik", "perpanjangan_penahanan_oleh_penyidik_39"),
    ("izin penyitaan barang bukti", "permohonan_izin_persetujuan_penyitaan_41"),
    ("penggeledahan rumah tersangka izin pengadilan", "permohonan_izin_persetujuan_penggeledahan_43"),
    ("kasasi ke mahkamah agung", "permohonan_upaya_hukum_kasasi_33"),
    ("peninjauan kembali karena ada bukti baru", "permohonan_peninjauan_kembali_mahkamah_20"),
    ("surat kuasa insidentil", "pendaftaran_surat_izin_kuasa_54"),
    ("delegasi dari pengadilan lain", "surat_delegasi_masuk_26"),
    ("adopsi anak di pengadilan", "perkara_perdata_gugatan_bantahan_15"),
    ("laporan perkara bulanan", "pembuatan_laporan_perkara_65"),
    ("pinjam pakai barang bukti", "izin_pinjam_pakai_barang_52"),
    ("surat keterangan tidak tersangkut perkara", "surat_keterangan_tidak_tersangkut_56"),
    ("kearsipan berkas perkara", "kearsipan_berkas_perkara_64"),
    ("survei kepuasan masyarakat pengadilan", "survey_kepuasan_masyarakat_dan_58"),
    ("pengaduan lewat meja pengaduan", "penanganan_pengaduan_melalui_meja_55"),
    ("pembatalan putusan arbitrase", "permohonan_pembatalan_putusan_badan_22"),
    ("keberatan putusan bpsk konsumen", "upaya_hukum_keberatan_terhadap_23"),
    ("sengketa partai politik di pengadilan", "penyelesaian_perkara_sengketa_partai_10"),
    ("keberatan putusan komisi informasi publik", "perkara_perdata_keberatan_terhadap_11"),
    ("izin besuk tahanan", "izin_besuk_perkara_melalui_44"),
    ("pembantaran penahanan", "pembantaran_penahanan_perkara_pidana_48"),
    ("penangguhan penahanan tersangka", "penangguhan_penahanan_perkara_pidana_49"),
    ("peminjaman arsip berkas perkara", "peminjamam_dan_pengembalian_arsip_66"),
    ("surat keterangan tidak tersangkut perkara perusahaan", "surat_keterangan_tidak_tersangkut_56"),
]

# Pasangan intent yang memang mirip di dokumen. Bila model memilih salah satu
# dari pasangan ini, kalimat ujinya yang ambigu — bukan modelnya yang salah.
KEMBAR: dict[str, set[str]] = {
    "panggilan_sidang_pada_e_28": {"ecourt", "perkara_perdata_permohonan_secara_13"},
    "perkara_perdata_permohonan_secara_13": {"ecourt", "panggilan_sidang_pada_e_28"},
    "permohonan_upaya_hukum_banding_3": {"banding", "permohonan_upaya_hukum_banding_31"},
    "permohonan_upaya_hukum_banding_31": {"banding", "permohonan_upaya_hukum_banding_3"},
    "upaya_hukum_banding_perkara_18": {"banding", "permohonan_upaya_hukum_banding_31"},
    "pendaftaran_perkara_gugatan_sederhana_16": {"gugatan_sederhana", "keberatan_perkara_gugatan_sederhana_12"},
    "perkara_perdata_gugatan_bantahan_15": {"hak_asuh", "perkara_perdata_gugatan_bantahan_14"},
    "perkara_perdata_gugatan_bantahan_14": {"perkara_perdata_gugatan_bantahan_15"},
    "upaya_hukum_peninjauan_kembali_35": {"peninjauan_kembali_dengan_alasan_19", "permohonan_peninjauan_kembali_mahkamah_20"},
    "permohonan_peninjauan_kembali_mahkamah_20": {"upaya_hukum_peninjauan_kembali_35", "peninjauan_kembali_dengan_alasan_19"},
    "peninjauan_kembali_dengan_alasan_19": {"upaya_hukum_peninjauan_kembali_35", "permohonan_peninjauan_kembali_mahkamah_20"},
}


def main() -> int:
    if not ARTIFACT.exists():
        print(f"Artefak model tidak ada: {ARTIFACT}")
        return 1
    classifier = RandomForestIntentClassifier(ARTIFACT, TextNormalizer())

    benar = 0
    ambigu = 0
    salah = []
    for teks, diharapkan in UJI:
        prediksi = classifier.classify(teks)
        if prediksi.intent == diharapkan:
            benar += 1
        elif prediksi.intent in KEMBAR.get(diharapkan, set()):
            ambigu += 1
        else:
            salah.append((teks, diharapkan, prediksi.intent, prediksi.confidence))

    total = len(UJI)
    print(f"kalimat uji baru (tidak ada di data latih): {total}")
    print(f"benar tepat        : {benar}  ({benar / total:.1%})")
    print(f"ambigu (topik mirip): {ambigu}  ({ambigu / total:.1%})")
    print(f"salah sungguhan    : {len(salah)}  ({len(salah) / total:.1%})")
    print()
    print(f"akurasi ketat (benar tepat)              : {benar / total:.4f}")
    print(f"akurasi longgar (benar + topik mirip)    : {(benar + ambigu) / total:.4f}")

    if salah:
        print("\n=== salah sungguhan (perlu diperbaiki) ===")
        for teks, harap, dapat, conf in salah:
            print(f"  '{teks[:62]}'")
            print(f"     harusnya {harap}")
            print(f"     ditebak  {dapat} ({conf:.3f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
