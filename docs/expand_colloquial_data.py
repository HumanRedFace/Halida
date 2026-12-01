"""Perluas basis pengetahuan dengan ragam bahasa sehari-hari, singkatan, dan typo.

Kenapa berkas terpisah, bukan ditulis langsung ke faq_entries.json?
  * Data tambahan ini punya asal-usul yang berbeda (ragam lisan & salah ketik),
    sehingga harus dapat ditinjau dan dipisahkan dari kurasi awal.
  * Skrip ini idempoten: menjalankan ulang menimpa bagian "slang" saja,
    tidak pernah menduplikasi.

Yang dihasilkan: menambah kunci "slang_variants" pada setiap entri
faq_entries.json. Varian biasa ("variants") tidak diubah.

    .venv/bin/python docs/expand_colloquial_data.py
"""

from __future__ import annotations

import json
from pathlib import Path

DATA = Path("/Users/mvmho11/Documents/Halida/backend/data/faq_entries.json")

# Ragam yang ditambahkan per intent. Disusun bertingkat:
#   1. singkatan & ejaan pendek  (sya, kmu, gmn, syarat'y)
#   2. typo huruf berlebih/hilang (aap, syrat, pengadilan -> pengadila)
#   3. bahasa santai & partikel   (nih, tuh, dong, sih, mah)
#   4. kalimat campur tanpa spasi/bertele-tele
COLLOQUIAL: dict[str, list[str]] = {
    "syarat_gugatan": [
        "syarat ngajuin gugatan apa aja",
        "syrat gugatn apa aj",
        "cara daftar gugatan gmn sih",
        "mau gugat orang prosedurnya gimana",
        "bikin surat gugatan harus ada apa aja ya",
        "isi gugatan tuh apa aja",
        "syarat2 buat gugat apa aja",
        "gugatan perdata syaratnya apa",
        "kalo mau nuntut orang harus siapin apa",
        "aku mau gugat tetangga caranya gmn",
        "surat gugatn isinya apa aj",
        "prosedur ngajuin gugatan ke pengadilan gimana",
        "apa aja berkas buat gugat",
        "gugatan harus ditulis sendiri kah",
        "syarat formil materiil gugatan apa",
        "langkah awal mau gugat orang apa",
        "gmana cara bikin surat gugatan",
        "syarat gugatan diterima pengadilan apa aja",
    ],
    "biaya_perkara": [
        "biaya sidang berapa",
        "brp biaya perkara di pengadilan",
        "panjar perkara brp ya",
        "biaya cerai brp",
        "mahal ga biaya pengadilan",
        "uang perkara buat apa aja",
        "sisa panjar balik ga",
        "biaya panggilan siapa yg tanggung",
        "bisa nyicil ga biaya perkara",
        "biaya perkara dihitung dari apa",
        "brp duit yang harus disiapin buat sidang",
        "biayanya mahal ga sih",
        "bayar pengadilan brp",
        "total biaya perkara brp",
    ],
    "prodeo": [
        "gimana caranya biar gratis di pengadilan",
        "prodeo tuh apa",
        "saya orang ga mampu bisa gratis ga",
        "syarat bebas biaya perkara apa aja",
        "surat keterangan ga mampu gmn",
        "ada bantuan hukum gratis ga buat orang miskin",
        "prodeo ngajuinnya kemana",
        "ekonomi susah bisa dibebasin biaya ga",
        "prodeo bebas semua biaya kah",
        "ga punya duit sama sekali masih bisa sidang ga",
        "minta keringanan biaya gimana",
        "saya buruh harian bisa prodeo ga",
        "prodeo harus pake advokat kah",
        "biaya kegedean bisa minta keringanan ga",
        "cara ngajuin pembebasan biaya gmn",
        "org ga mampu bisa berperkara gratis ga",
    ],
    "alur_pendaftaran": [
        "alur daftar perkara gmn",
        "cara ngajuin perkara ke pengadilan",
        "prosedur pendaftaran perkara apa aja",
        "langkah daftar sidang gimana",
        "abis daftar terus ngapain",
        "mau daftar perkara caranya gmn sih",
        "alur dari daftar sampe sidang",
        "daftar perkara di pengadilan prosedurnya gmn",
        "gimana cara masukin perkara ke pengadilan",
        "setelah gugatan didaftarkan apa langkahnya",
    ],
    "mediasi": [
        "mediasi tuh wajib ga",
        "harus mediasi dulu sebelum sidang kah",
        "mediasi itu apa sih",
        "bisa ga lewatin mediasi",
        "mediasi dilakuin kapan",
        "apa itu mediasi di pengadilan",
        "mediasi wajib apa ga sih",
        "kalau ga mau mediasi bisa ga",
        "mediasi berapa lama",
        "mediasi harus hadir sendiri kah",
    ],
    "sidang_pertama": [
        "sidang pertama ngapain aja",
        "sidang awal harus dateng sendiri kah",
        "pas sidang pertama apa yg terjadi",
        "sidang perdana gmn",
        "harus bawa apa pas sidang pertama",
        "sidang pertama wajib hadir ga",
        "apa yg dilakuin di sidang pertama",
        "sidang pertama bisa diwakilin ga",
    ],
    "kuasa_hukum": [
        "bisa diwakilin orang ga",
        "harus pake pengacara kah",
        "boleh wakilin ke advokat ga",
        "surat kuasa buat sidang gmn",
        "kalau ga bisa dateng bisa wakilin ga",
        "pake lawyer wajib ga",
        "orang lain bisa wakilin perkara saya ga",
        "kuasa hukum itu apa",
    ],
    "perceraian": [
        "mau cerai caranya gimana",
        "proses cerai gmn",
        "cerai diajuin ke pengadilan mana",
        "gimana cara ngajuin cerai",
        "mau pisah gimana prosesnya",
        "cerai harus ke pengadilan mana",
        "saya mau cerai langkahnya apa",
        "prosedur perceraian gmn sih",
        "istri mau cerai caranya gmn",
        "suami mau cerai prosesnya apa",
    ],
    "talak_cerai": [
        "beda cerai talak sama cerai gugat apa",
        "talak sama gugat bedanya apa",
        "cerai talak tuh apa",
        "cerai gugat apa beda nya",
        "talak sama cerai gugat beda ga",
        "apa itu cerai talak",
        "bedanya talak dan gugat apa ya",
    ],
    "waris": [
        "warisan dibagi gimana",
        "cara bagi waris gmn",
        "sengketa warisan gimana selesainya",
        "harta warisan dibagi gimana caranya",
        "bagi waris harus ke pengadilan kah",
        "warisan ribut caranya gmn",
        "pembagian harta waris gimana",
        "ahli waris pembagiannya gimana",
    ],
    "hak_asuh": [
        "hak asuh anak gimana aturannya",
        "anak ikut siapa kalau cerai",
        "rebutan anak setelah cerai gmn",
        "siapa yang dapet hak asuh anak",
        "hak asuh anak di pengadilan gmn",
        "anak diasuh siapa kalau bapak ibunya cerai",
        "gimana dapetin hak asuh anak",
        "hak asuh biasanya ke siapa",
    ],
    "nafkah": [
        "nafkah anak setelah cerai masih wajib ga",
        "mantan suami masih wajib nafkahin ga",
        "nafkah iddah itu apa",
        "biaya anak siapa yang nanggung setelah cerai",
        "nafkah anak gimana kalau udah cerai",
        "harus tetap kasih nafkah ga setelah cerai",
        "nafkah mantan istri wajib ga",
    ],
    "salinan_putusan": [
        "gimana dapetin salinan putusan",
        "minta salinan putusan caranya gmn",
        "salinan akta cerai dapetnya dimana",
        "cara ngambil salinan putusan pengadilan",
        "putusan udah keluar minta salinannya gmn",
        "salinan putusan minta kemana",
        "gimana dapetin akta cerai",
    ],
    "banding": [
        "banding itu apa",
        "cara ngajuin banding gmn",
        "batas waktu banding brp lama",
        "berpape hari tenggat banding",
        "mau banding caranya gimana",
        "upaya hukum banding apa aja",
        "banding diajuin kemana",
        "tenggat ngajuin banding brp hari",
    ],
    "gugatan_sederhana": [
        "gugatan sederhana itu apa",
        "perkara saya bisa lewat gugatan sederhana ga",
        "ciri gugatan sederhana apa",
        "bisa ga pake jalur gugatan sederhana",
        "gugatan sederhana batas nilainya brp",
        "apa itu gugatan sederhana",
    ],
    "bantuan_hukum": [
        "ada bantuan hukum gratis ga",
        "posbakum itu apa",
        "bantuan hukum buat orang ga mampu gmn",
        "pengadilan ada bantuan hukum ga",
        "gimana dapet bantuan hukum gratis",
        "bantuan hukum di pengadilan caranya gmn",
        "orang ga mampu bisa minta bantuan hukum ga",
    ],
    "ecourt": [
        "bisa daftar perkara online ga",
        "ecourt itu apa",
        "daftar perkara lewat internet bisa ga",
        "pendaftaran perkara online caranya gmn",
        "bisa ga daftar sidang online",
        "ecourt caranya gimana",
        "daftar perkara pake hp bisa ga",
    ],
    "pidana_perdata": [
        "beda pidana sama perdata apa",
        "pidana dan perdata bedanya apa sih",
        "perkara pidana apa beda sama perdata",
        "apa beda perkara pidana dan perdata",
        "pidana itu apa perdata itu apa",
        "bedanya pidana perdata gimana",
    ],
}


def main() -> None:
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    before = 0
    after = 0

    for entry in raw["entries"]:
        intent = entry["intent"]
        before += len(entry["question"] and [entry["question"]]) + len(entry.get("variants", []))
        new_items = COLLOQUIAL.get(intent, [])
        if not new_items:
            print(f"  peringatan: tidak ada data slang untuk {intent}")
        entry["slang_variants"] = new_items
        after += len(new_items)

    DATA.write_text(json.dumps(raw, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    total = sum(
        len([e["question"]]) + len(e.get("variants", [])) + len(e.get("slang_variants", []))
        for e in raw["entries"]
    )
    print(f"kalimat sebelum : {before}")
    print(f"slang ditambahkan: {after}")
    print(f"kalimat sesudah : {total}")
    print(f"rata-rata/intent : {total / len(raw['entries']):.1f}")


if __name__ == "__main__":
    main()
