"""Tambah varian kalimat panjang alami ke basis pengetahuan FAQ.

MENGAPA SKRIP INI ADA
    Data latih rata-rata hanya 6,0 kata (maksimum 12; hanya 1,3 % yang lebih
    dari 10 kata). Akibatnya kalimat panjang seperti yang benar-benar diketik
    pengguna jatuh ke pita keyakinan rendah, padahal topiknya tersedia. Skrip ini
    menambahkan kalimat panjang yang ditulis dengan pola orang bertanya, bukan
    pola penulisan dokumen.

    Celah kedua yang ditutup: kata dokumen/berkas/disiapkan hanya muncul di
    sekitar 5 dari 378 kalimat. Topik "apa saja syarat dan berkas" karena itu
    praktis tidak pernah diajarkan, sehingga "dokumen apa yang perlu saya
    sediakan?" selalu ditolak.

ATURAN YANG DIPATUHI
    1. Kalimat panjang disisipkan di AWAL daftar `variants`. Skema
       held-out paraphrase menyisihkan 2 kalimat TERAKHIR per intent sebagai data
       uji, jadi menaruh kalimat baru di awal membuat data uji tetap identik dan
       perbandingan sebelum/sesudah tetap adil (apple to apple).
    2. Setiap kalimat panjang menyebut setidaknya satu kata kunci topiknya
       sendiri, agar penjaga bukti domain dan model tidak saling bertentangan.
    3. Kalimat panjang TIDAK dimasukkan ke `keywords` sebagai kata kunci baru,
       karena kata kunci dipakai penjaga dan harus tetap sempit.
    4. Tidak ada kalimat yang mengklaim aturan baru. Semua isinya turunan dari
       jawaban yang sudah ada di basis pengetahuan.

Dijalankan sekali:  python docs/tambah_varian_panjang.py
Idempoten: kalimat yang sudah ada tidak ditambahkan lagi.
"""

from __future__ import annotations

import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "backend" / "data" / "faq_entries.json"

# Kalimat panjang per intent. Ditulis dengan pembuka wajar ("selamat siang",
# "saya mau tanya"), keterangan keadaan ("karena sudah tidak ada kecocokan"),
# dan penutup permintaan ("tolong dijelaskan"), karena itulah yang membuat
# kalimat menjadi panjang di dunia nyata.
PANJANG: dict[str, tuple[str, ...]] = {
    "syarat_gugatan": (
        "selamat siang, saya mau tanya apa saja syarat dan berkas yang harus saya siapkan "
        "kalau saya ingin mengajukan gugatan ke pengadilan?",
        "saya sudah memutuskan untuk menggugat, tapi saya bingung dokumen apa saja yang "
        "perlu saya bawa dan dilampirkan pada surat gugatan",
        "tolong dijelaskan secara lengkap persyaratan yang harus dipenuhi sebelum mengajukan "
        "gugatan, termasuk berkas yang harus difotokopi",
        "apakah surat gugatan harus ditandatangani sendiri, dan dokumen pendukung apa saja "
        "yang wajib dilampirkan bersamanya?",
        "saya ingin mendaftar gugatan minggu depan, berkas apa saja yang perlu saya "
        "sediakan supaya tidak bolak-balik ke pengadilan",
    ),
    "biaya_perkara": (
        "berapa total biaya yang harus saya keluarkan kalau saya mengajukan gugatan cerai "
        "ke pengadilan agama, dan apakah biaya itu bisa dicicil?",
        "saya mau tanya perkiraan biaya perkara dari awal pendaftaran sampai putusan, "
        "supaya saya bisa menyiapkan dananya dari sekarang",
        "apakah panjar biaya perkara yang saya bayar di awal akan dihitung sebagai biaya "
        "akhir, atau masih ada tambahan biaya lain di kemudian hari?",
        "kalau saya mengajukan gugatan, berapa panjar biaya yang harus saya setorkan ke "
        "kas pengadilan dan apa saja yang sudah termasuk di dalamnya",
        "saya ingin tahu rincian biaya yang harus saya bayar untuk berperkara di pengadilan, "
        "mulai dari pendaftaran sampai salinan putusan",
    ),
    "prodeo": (
        "kalau saya tidak punya uang sama sekali untuk berperkara, apakah ada bantuan dari "
        "pengadilan supaya saya tetap bisa mengajukan gugatan?",
        "saya seorang buruh harian dan tidak mampu membayar biaya perkara, bagaimana cara "
        "mengajukan permohonan pembebasan biaya?",
        "apa syarat yang harus saya penuhi agar bisa berperkara tanpa membayar biaya, dan "
        "dokumen apa saja yang harus saya lampirkan sebagai bukti tidak mampu?",
        "apakah pengadilan bisa membebaskan saya dari biaya perkara kalau saya hanya punya "
        "surat keterangan tidak mampu dari kelurahan?",
        "tolong jelaskan prosedur mengajukan permohonan berperkara secara prodeo, mulai dari "
        "surat permohonan sampai keputusan hakim",
    ),
    "alur_pendaftaran": (
        "selamat pagi, saya ingin mendaftarkan gugatan ke pengadilan tapi belum pernah "
        "berurusan dengan pengadilan, tolong dijelaskan alurnya dari awal sampai jadwal sidang",
        "apa saja tahapan yang harus saya lalui setelah surat gugatan saya diterima di "
        "loket pendaftaran pengadilan?",
        "saya ingin tahu urutan proses pendaftaran perkara, mulai dari datang ke pengadilan "
        "sampai saya menerima surat panggilan sidang",
        "bagaimana alur pendaftaran perkara kalau saya datang langsung ke pengadilan, dan "
        "berapa lama sampai perkara saya dijadwalkan sidang?",
        "tolong jelaskan langkah demi langkah cara mendaftarkan perkara perdata di "
        "pengadilan negeri bagi orang yang baru pertama kali berperkara",
    ),
    "mediasi": (
        "apakah mediasi itu wajib dijalani sebelum perkara diperiksa hakim, dan berapa kali "
        "saya harus menghadiri mediasi?",
        "saya ingin tahu apa yang terjadi pada proses mediasi, siapa yang memimpin, dan apa "
        "saja yang harus saya siapkan sebelum menghadiri mediasi",
        "kalau mediasi tidak berhasil mencapai kesepakatan, apakah perkara saya tetap "
        "dilanjutkan ke pemeriksaan sidang?",
        "tolong jelaskan kewajiban mengikuti mediasi bagi kedua pihak, termasuk akibatnya "
        "kalau salah satu pihak tidak pernah hadir",
        "apakah kesepakatan yang dicapai dalam mediasi bisa dijadikan dasar putusan "
        "pengadilan kalau salah satu pihak kemudian ingkar?",
    ),
    "sidang_pertama": (
        "apa yang harus saya siapkan dan lakukan pada sidang pertama, karena saya belum "
        "pernah mengikuti persidangan sama sekali?",
        "saya ingin tahu apa saja yang terjadi pada sidang pertama, apakah saya harus "
        "membawa bukti dan saksi sejak sidang pertama?",
        "tolong dijelaskan urutan acara persidangan pertama supaya saya tidak bingung saat "
        "dipanggil ke ruang sidang",
        "kalau tergugat tidak hadir pada sidang pertama, apa yang akan dilakukan hakim "
        "terhadap perkara saya?",
        "apakah pada sidang pertama saya sudah harus menyampaikan seluruh bukti, atau masih "
        "bisa dilengkapi pada sidang berikutnya?",
    ),
    "kuasa_hukum": (
        "apakah saya harus memakai jasa advokat kalau saya mengajukan gugatan sendiri, atau "
        "boleh berperkara tanpa pengacara?",
        "saya ingin diwakilkan oleh saudara saya yang bukan sarjana hukum, apakah itu "
        "diperbolehkan dan dokumen apa yang harus dibuat?",
        "kalau saya memakai kuasa hukum, surat kuasa seperti apa yang sah dan apakah harus "
        "dilegalisasi?",
        "apa bedanya berperkara sendiri dengan memakai advokat, dan apakah pengadilan "
        "menyediakan pendampingan bagi orang yang tidak mampu?",
        "tolong jelaskan syarat dan cara membuat surat kuasa untuk mewakilkan perkara saya "
        "kepada orang lain",
    ),
    "perceraian": (
        "saya ingin cerai, proses apa yang perlu saya lakukan?",
        "selamat siang, saya sudah tidak ada kecocokan lagi dengan suami saya dan ingin "
        "mengajukan perceraian, langkah pertama apa yang harus saya lakukan?",
        "saya seorang ibu rumah tangga dan ingin bercerai dari suami saya, bagaimana "
        "prosedur mengajukan gugatan cerai ke pengadilan?",
        "pak, saya mau cerai tapi bingung harus mulai dari mana, tolong dijelaskan "
        "prosedurnya secara lengkap",
        "apa yang harus saya lakukan kalau suami saya sudah pergi meninggalkan rumah "
        "berbulan-bulan dan saya ingin mengajukan perceraian?",
        "berapa lama proses perceraian sampai putusan keluar biasanya, dan apa saja yang "
        "membuat prosesnya menjadi lebih lama?",
        "apa yang terjadi kalau mantan suami saya tidak mau menandatangani surat cerai, "
        "apakah saya tetap bisa mengajukan perceraian?",
    ),
    "talak_cerai": (
        "apa bedanya cerai talak yang diajukan suami dengan cerai gugat yang diajukan istri "
        "di pengadilan agama?",
        "suami saya ingin menjatuhkan talak, apakah itu harus dilakukan di depan pengadilan "
        "dan apa akibat hukumnya bagi hak asuh anak?",
        "saya ingin tahu perbedaan cara mengajukan cerai talak dan cerai gugat, termasuk "
        "siapa yang berhak mengajukan masing-masing",
        "kalau suami mengucapkan talak di luar pengadilan, apakah perceraian kami sudah sah "
        "menurut hukum dan apa yang harus saya lakukan?",
        "tolong jelaskan pihak mana yang mengajukan permohonan pada cerai talak dan pihak "
        "mana yang mengajukan gugatan pada cerai gugat",
    ),
    "waris": (
        "bagaimana cara membagi harta warisan kalau ayah saya meninggal tanpa meninggalkan "
        "wasiat dan ada anak laki-laki serta anak perempuan?",
        "saya ingin tahu siapa saja yang berhak menjadi ahli waris dan berapa bagian "
        "masing-masing menurut hukum yang berlaku",
        "apakah harta bersama antara suami istri ikut dibagi sebagai warisan kalau salah "
        "satunya meninggal?",
        "kalau ada sengketa pembagian warisan di antara saudara, apakah bisa diselesaikan "
        "di pengadilan dan bagaimana caranya?",
        "tolong dijelaskan urutan prioritas ahli waris dan cara menghitung bagian warisan "
        "menurut hukum Islam",
    ),
    "hak_asuh": (
        "bagaimana cara mengurus hak asuh anak setelah perceraian, apakah otomatis jatuh "
        "kepada ibu?",
        "saya ingin memperjuangkan hak asuh anak saya yang masih balita, apa saja yang "
        "menjadi pertimbangan hakim?",
        "apakah ayah tetap berkewajiban memberi nafkah anak setelah bercerai meskipun anak "
        "tinggal bersama ibu?",
        "kalau mantan suami saya tidak mengizinkan saya bertemu anak, apa yang bisa saya "
        "lakukan secara hukum?",
        "tolong jelaskan cara mengajukan permohonan hak asuh anak dan bukti apa saja yang "
        "perlu saya siapkan untuk meyakinkan hakim",
    ),
    "nafkah": (
        "bagaimana cara menuntut nafkah anak yang tidak dibayar setelah putusan perceraian, "
        "apakah bisa dieksekusi?",
        "saya ingin tahu berapa lama kewajiban nafkah iddah berlaku dan apakah nafkah anak "
        "berhenti saat anak dewasa?",
        "apakah mantan istri masih berhak menerima nafkah setelah bercerai, dan bagaimana "
        "cara menuntutnya kalau tidak dibayar?",
        "tolong jelaskan cara mengajukan permohonan eksekusi nafkah anak yang sudah "
        "diputuskan pengadilan tetapi tidak pernah dibayar",
        "berapa besar nafkah yang wajar diberikan kepada anak, dan apakah hakim menentukan "
        "jumlahnya berdasarkan penghasilan ayah?",
    ),
    "salinan_putusan": (
        "bagaimana cara mengambil salinan putusan di pengadilan, dan apakah saya harus "
        "membayar biaya untuk mendapatkannya?",
        "berkas putusan saya hilang, apakah saya bisa meminta salinan lagi di kepaniteraan "
        "dan apa syaratnya?",
        "saya ingin tahu cara meminta salinan putusan yang sudah berkekuatan hukum tetap "
        "beserta akta cerai",
        "apakah salinan putusan harus dilegalisasi agar bisa dipakai untuk mengurus akta "
        "cerai di catatan sipil?",
        "tolong dijelaskan prosedur permohonan salinan putusan di kepaniteraan pengadilan, "
        "termasuk dokumen yang harus saya bawa",
    ),
    "banding": (
        "kalau saya tidak puas dengan putusan pengadilan, apa yang bisa saya lakukan dan "
        "berapa lama tenggatnya?",
        "saya ingin mengajukan banding atas putusan yang menurut saya tidak adil, bagaimana "
        "caranya dan dokumen apa yang harus disiapkan?",
        "berapa hari batas waktu mengajukan banding setelah putusan dibacakan, dan apa "
        "akibatnya kalau saya terlambat?",
        "tolong jelaskan apa itu memori banding dan apa saja yang harus saya tulis di "
        "dalamnya",
        "apakah mengajukan banding harus memakai advokat, dan apakah saya harus membayar "
        "biaya perkara lagi di pengadilan tinggi?",
    ),
    "gugatan_sederhana": (
        "apakah perkara saya bisa diselesaikan lewat gugatan sederhana, dan berapa batas "
        "nilai gugatan yang diperbolehkan?",
        "saya ingin tahu apa itu gugatan sederhana dan apa bedanya dengan gugatan biasa di "
        "pengadilan",
        "kalau saya mengajukan gugatan sederhana, berapa lama prosesnya sampai putusan dan "
        "apakah bisa diajukan banding?",
        "tolong jelaskan syarat mengajukan gugatan sederhana, termasuk jenis perkara apa "
        "saja yang boleh diselesaikan dengan cara itu",
        "apakah saya harus memakai pengacara untuk mengajukan gugatan sederhana, atau bisa "
        "mengajukannya sendiri?",
    ),
    "bantuan_hukum": (
        "kalau saya tidak mampu menyewa advokat, apakah ada bantuan hukum gratis di "
        "pengadilan dan bagaimana cara mengaksesnya?",
        "saya ingin tahu layanan pos bantuan hukum di pengadilan, apakah benar gratis dan "
        "apa saja yang bisa dibantu?",
        "apa syarat yang harus saya penuhi untuk mendapatkan pendampingan hukum gratis dari "
        "pos bantuan hukum?",
        "tolong jelaskan cara mengajukan permohonan bantuan hukum di pengadilan bagi orang "
        "yang tidak mampu membayar advokat",
        "apakah pos bantuan hukum bisa membantu saya membuat surat gugatan, atau hanya "
        "memberikan nasihat saja?",
    ),
    "ecourt": (
        "saya ingin mendaftar gugatan secara online, apa saja yang harus saya siapkan dan "
        "bagaimana langkahnya?",
        "tolong jelaskan cara mendaftar perkara secara elektronik melalui e-court, mulai "
        "dari membuat akun sampai mengunggah dokumen",
        "dokumen apa saja yang harus saya unggah saat mendaftar perkara lewat e-court, dan "
        "apakah harus dalam bentuk pdf?",
        "apakah saya harus mendaftar sebagai pengguna terdaftar dulu sebelum bisa mengajukan "
        "perkara secara online?",
        "kalau saya mendaftar lewat e-court, apakah sidangnya juga dilakukan secara online "
        "atau tetap harus datang ke pengadilan?",
    ),
    "pidana_perdata": (
        "apa perbedaan perkara pidana dan perkara perdata, dan bagaimana saya tahu perkara "
        "saya termasuk yang mana?",
        "saya ingin tahu apakah sengketa utang piutang termasuk perkara perdata atau pidana, "
        "dan ke mana saya harus mengadu?",
        "tolong jelaskan perbedaan cara penyelesaian perkara pidana dan perdata, termasuk "
        "siapa yang mengajukan dan siapa yang memutus",
        "kalau tetangga saya melakukan penipuan, apakah itu bisa diselesaikan lewat gugatan "
        "perdata atau harus dilaporkan sebagai pidana?",
        "apa akibatnya kalau perkara perdata saya ternyata mengandung unsur pidana, apakah "
        "tetap bisa dilanjutkan?",
    ),
}


def main() -> int:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    ditambah = 0
    tidak_ketemu = set(PANJANG) - {e["intent"] for e in data["entries"]}
    if tidak_ketemu:
        print(f"GAGAL: intent tidak ada di data: {sorted(tidak_ketemu)}")
        return 1

    for entry in data["entries"]:
        baru = PANJANG.get(entry["intent"], ())
        if not baru:
            continue
        lama = entry.get("variants", [])
        # Buang kalimat yang sudah ada agar skrip aman dijalankan berulang.
        tambahan = [t for t in baru if t not in lama]
        if not tambahan:
            continue
        # DISISIPKAN DI AWAL: dua kalimat terakhir per intent dipakai sebagai data
        # uji oleh held-out paraphrase split, jadi menambah di akhir akan menggeser
        # data uji dan membuat angka sebelum/sesudah tidak sebanding.
        entry["variants"] = tambahan + lama
        ditambah += len(tambahan)
        print(f"{entry['intent']:<18} +{len(tambahan)} kalimat panjang "
              f"(variants {len(lama)} -> {len(entry['variants'])})")

    DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\nTotal kalimat panjang ditambahkan: {ditambah}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
