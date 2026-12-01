# SIPERDATA — FAQ Interaktif Pendampingan Awal Proses Peradilan

Sistem tanya jawab hukum berbahasa Indonesia yang memetakan pertanyaan ragam lisan
masyarakat ke salah satu dari 86 topik pendampingan peradilan menggunakan
**TF-IDF + Random Forest**, lalu menyajikan jawaban dari basis pengetahuan yang
dikurasi manusia beserta rujukan peraturannya.

> **Bagian dari skripsi:**
> _Rancang Bangun Website FAQ Interaktif untuk Pendampingan Awal Proses Peradilan di
> Masyarakat menerapkan Natural Language Processing (NLP) berbasis Random Forest dan TF-IDF_

---

## Ringkasan Hasil

| Aspek | Hasil | Bukti |
|---|---|---|
| Topik pendampingan | 86 topik, 2.550 kalimat | `backend/data/faq_entries.json` |
| Sumber topik | 19 topik awal + **67 Standar Pelayanan PN Balikpapan** | `data/DATA.docx` → `backend/data/standar_pelayanan.json` |
| Akurasi data uji (held-out) | **98,3 %** (selang 95 %: 95,0–99,4 %) | `backend/artifacts/metrics.json` |
| Akurasi split acak 75/25 | 94,9 % | `backend/artifacts/metrics.json` |
| Akurasi held-out kalimat panjang | 93,6 % | `backend/artifacts/metrics.json` |
| Akurasi kalimat manusia baru (41 kalimat di luar template) | **80,5 %** tepat, 85,4 % termasuk topik kembar | `backend/training/uji_kalimat_baru.py` |
| Akurasi probe (kalimat baru) | 96,3 % wajar / 88,9 % singkatan berat | `backend/data/holdout_probe.json` |
| Macro-F1 data uji (held-out) | 0,98 | `backend/artifacts/metrics.json` |
| Validasi silang 5-fold | 0,8425 ± 0,0304 | `backend/artifacts/metrics.json` |
| Pengujian backend | 741 tes lulus | `pytest tests -q` |
| Notebook pelatihan | 24 sel, 9 grafik, 0 galat | `backend/training/train_model.ipynb` |
| Dataset latih (yang dipakai model) | 2.550 kalimat kurasi (kanonik + varian + ragam lisan) | `backend/training/train_model.py` → `load_rows()` |
| Dataset augmentasi sintetis | 119.985 baris tersedia, **tidak dipakai artefak aktif** | `backend/data/faq_synthetic.csv`; lihat catatan di bawah |
| Dashboard | 5 panel, 0 overflow, 14 lebar bersih | `frontend/src/app/page.tsx` |
| Pemeriksaan tipe | 0 galat | `npx tsc --noEmit` |
| Lint frontend | 0 galat, 0 peringatan | `npx eslint .` |
| Build produksi | Berhasil | `npx next build` |
| Tema tampilan | Gelap & terang, tersimpan per pengguna | Tombol di navigasi; preferensi di `localStorage` |
| Kontras teks | 0 kegagalan, minimum 4,62:1 | Diukur pada kedua tema |
| Responsif | 14 lebar bersih (320–1440 px) | `docs/audit_responsive.py` |
| HP & tablet (interaktif) | 6 ukuran, 0 luapan, 0 pelanggaran sentuh WCAG 2.5.8, 5/5 panel terbuka | `docs/audit_mobile_tablet.py` |
| Layar tunggu | 3 keadaan terbukti | `docs/verify_loading_states.py` |
| Tanpa JavaScript | Halaman tetap berisi | `docs/verify_no_js_render.py` |
| Penjawaban dua arah | 86/86 pertanyaan sah dijawab, 12/12 di luar wilayah ditolak | `docs/eval_penjawaban.py` |
| Arahan kantor saat pertanyaan tak terpetakan | Alamat + foto + tombol rute Google Maps | `backend/data/kantor.json`, `GET /api/v1/ask` → `arahan_kantor` |
| Pelindung keamanan HTTP | 13 perilaku: batas laju 429 + `Retry-After`, badan 413, 5 header, tanpa jejak tumpukan | `backend/tests/test_keamanan_http.py` |
| Header keamanan halaman | CSP ber-nonce, `frame-ancestors 'none'`, 0 pelanggaran CSP di Chromium | `frontend/src/middleware.ts` |
| Kerentanan dependensi | 0 | `npm audit` |
| Audit clean code | 0 temuan (11 → 0) | `docs/audit_clean_code.py` |
| Kemurnian domain | 3/3 lulus; nol impor framework/lapisan lain di `app/domain` | `tests/test_domain_purity.py` |

Angka di atas dilaporkan apa adanya dan **dapat diperiksa ulang**: seluruh nilai
metrik dibaca dari `backend/artifacts/metrics.json`, dan panel Metrik di antarmuka
mengambilnya lewat `GET /api/v1/metrics` — tidak ada satu pun angka yang ditulis
tangan di komponen. Skema evaluasinya **held-out paraphrase** (2 parafrase per
topik disisihkan sebagai data uji).

Pembanding pada data uji yang sama: Logistic Regression **99,4 %** (macro-F1 0,9938),
Linear SVM 99,4 %, Complement NB 93,6 %, Random Forest 98,3 %. Logistic Regression
lebih tinggi pada set uji ini; Random Forest tetap dipilih karena model itulah yang
dirancang dalam penelitian, dan selisihnya ditampilkan terbuka di panel Metrik
alih-alih disembunyikan.

> **Catatan kejujuran metodologis.** Data uji held-out berisi 172 kalimat (2 per
> topik), jadi selang kepercayaan 95 %-nya 95,0–99,4 % — masih lebar. Angka 98,3 %
> **tidak boleh** dikutip sebagai angka generalisasi ke pengguna nyata.
>
> Yang paling layak dikutip adalah uji pada **kalimat manusia yang tidak mengikuti
> template mana pun** (`training/uji_kalimat_baru.py`, 41 kalimat ditulis dengan
> bahasa lisan, singkatan, dan typo): **33 benar tepat (80,5 %)**, 2 jatuh ke topik
> kembar yang memang mirip di dokumen, 6 salah sungguhan. Selang 95 %: 66,0–89,8 %.
> Inilah batas realistis sistem ini menghadapi bahasa masyarakat sehari-hari.
>
> Sebabnya perlu dipahami: 67 topik dari `DATA.docx` memakai pola kalimat yang
> seragam ("berapa lama proses X", "syarat X apa saja"). Pada kalimat berpola itu
> akurasinya tinggi, tetapi pola tidak sama dengan pemahaman. Karena itu uji
> kalimat-bebas dijalankan dan hasilnya dilaporkan apa adanya, bukan disembunyikan
> di balik angka 98,3 %.
>
> **Catatan penting soal dataset sintetis.** `faq_synthetic.csv` berisi 119.985 baris,
> tetapi artefak yang berjalan (`artifacts/faq_model.joblib`, kolom
> `metadata.total_utterances = 2550`) dilatih **hanya dari 2.550 kalimat kurasi**:
> `training/train_model.py` memanggil `load_rows()`, yang membaca
> `faq_entries.json` dan tidak pernah menyentuh CSV sintetis. Uji pencampuran di
> `training/blend_synthetic.py` justru memilih resep **tanpa** data sintetis
> (validasi 0,8241 vs 0,7913/0,7649/0,7584). Jadi dataset besar itu hasil
> eksperimen yang dilaporkan jujur, bukan bahan model aktif — dan laporan tidak boleh
> menyebut 119.985 baris sebagai "data latih" — jangan lakukan itu di laporan.
>
> **Catatan topik yang melemah.** Setelah topik dokumen masuk, f1 topik lama
> `dokumen_persyaratan` turun ke 0,00 (dari 2 kalimat uji): pertanyaan "dokumen apa
> saja yang harus disiapkan" kini lebih tepat dijawab oleh topik layanan yang
> spesifik, yang masing-masing punya daftar persyaratannya sendiri. Dua topik lain
> turun tipis: `salinan_putusan` 0,67 dan `syarat_gugatan` 0,67. Rata-rata f1 19
> topik lama bergerak dari 0,828 ke 0,824 — pergeseran ini dilaporkan, bukan
> disembunyikan (`training/bandingkan_topik_lama.py`).

---

## Arahan Datang ke Kantor (saat pertanyaan belum terpetakan)

Sebelumnya pertanyaan yang tidak dapat dipetakan berakhir sebagai jalan buntu:
"maaf, belum bisa menjawab" plus tiga saran topik. Sebagian warga berhenti di
situ, padahal ada kanal yang selalu tersedia — datang ke kantor.

Sekarang setiap penolakan membawa kartu kantor: **alamat lengkap, foto gedung,
dan tombol rute yang langsung membuka Google Maps**. Foto dapat diklik dan
mengarah ke rute perjalanan yang sama.

Dua keadaan dibedakan, karena janji yang salah lebih buruk daripada tidak ada
arahan:

| Keadaan | Contoh | Pesan |
|---|---|---|
| Pertanyaan masih di luar cakupan, tetapi masih urusan peradilan | "berapa lama proses sidang sampai putusan" | Daftar topik yang tersedia + "silakan datang ke kantor, petugas dapat membantu" |
| Pertanyaan di luar urusan peradilan | "cara daftar gojek", "resep rendang" | Kantor **tidak** dijanjikan dapat menjawab; disebutkan apa adanya bahwa pertanyaan di luar urusan peradilan |

Pertanyaan yang memang menanyakan lokasi atau jam layanan juga dilayani
langsung, tanpa lewat jalur penolakan: `"alamat kantor pengadilan"`,
`"jam layanan buka sampai jam berapa"`, `"pengadlaan balikpapan alamatnya
dimana"` (salah ketik).

### Asal data — dapat diperiksa, bukan karangan

Berkas `backend/data/kantor.json` memuat satu kantor. Asal setiap nilai dicatat
di dalam berkasnya:

- **Koordinat** `-1.2757793, 116.8653521` — titik **bangunan**, bukan titik
  kamera. Diverifikasi terhadap OpenStreetMap (Nominatim, zoom 18): koordinat
  ini berada di dalam kotak batas *Kantor Pengadilan Negeri Klas 1A Balikpapan*,
  Jalan Jenderal Sudirman, Damai Bahagia, Balikpapan Selatan 76113.
- **Foto** `gambar/Gedung_Pengadilan_Balikpapan.jpg` — EXIF aslinya memuat GPS
  `1°16'32,3"S 116°51'55,31"E` (diambil 27 April 2022), yaitu **titik kamera**.
  Karena titik kamera dan titik bangunan berbeda puluhan meter, rute sengaja
  memakai titik bangunan: bagi pengemudi, bedanya adalah "berhenti di pintu"
  versus "berhenti di seberang jalan". Uji `test_kantor_dan_arahan.py` mengunci
  hal ini dari dua sisi — titik bangunan wajib ada, titik kamera wajib tidak ada.
- **Jam layanan, telepon, kode pos** — dikosongkan karena **belum
  terverifikasi**. Aplikasi menyembunyikan baris yang kosong alih-alih
  menampilkan "Jam: –". Kalimat yang dikirim ke warga menyatakan terang-terangan
  bahwa jamnya belum tercatat, lalu meminta warga memastikan lewat kontak resmi.
  Jam yang salah membuat orang datang ke kantor yang sudah tutup.
- **Alamat** — hasil pencarian balik OSM, bukan tebakan. Tetap perlu
  dicocokkan dengan papan nama kantor sebelum dipakai untuk publikasi.

Bila berkas `kantor.json` hilang, layanan **tetap berjalan**: kartu arahan tidak
ditampilkan dan penolakan kembali ke bentuk lamanya. Direktori kantor tidak
pernah menjadi syarat hidup layanan.

> **Batas yang jujur.** Peta memakai tautan `google.com/maps/dir/?api=1`
> berkoordinat — tidak memerlukan kunci API dan tidak memanggil layanan
> berbayar, tetapi juga tidak menghitung rute di sisi kami. Rute dihitung oleh
> Google Maps saat tautan dibuka. Untuk satu kantor ini memadai; bila kelak
> dipakai banyak pengadilan, perlu keputusan tersendiri.

---

## Struktur Repositori

```
Halida/
├── backend/                     Layanan NLP (Python, FastAPI)
│   ├── app/
│   │   ├── domain/              ← inti: entity, port, aturan bisnis (tanpa framework)
│   │   ├── application/         ← use case & DTO
│   │   ├── infrastructure/      ← adapter: model, repositori, konfigurasi
│   │   ├── interface/           ← router HTTP & composition root
│   │   └── main.py              ← perakitan aplikasi FastAPI
│   ├── training/                ← pelatihan, split data, tuning (di luar runtime)
│   ├── data/faq_entries.json    ← basis pengetahuan terkurasi (single source of truth)
│   ├── artifacts/               ← model terlatih + metrik hasil pelatihan
│   └── tests/                   ← 519 tes, termasuk penegakan kemurnian domain
│
├── frontend/                    Antarmuka (Next.js 16, React 19, TypeScript strict)
│   └── src/
│       ├── domain/              ← tipe & aturan tampilan murni
│       ├── application/         ← hook pengelola keadaan
│       ├── infrastructure/      ← klien HTTP
│       ├── presentation/        ← komponen React
│       └── app/                 ← routing Next.js + design token
│
└── docs/
    ├── Rekomendasi-Arsitektur-SIPERDATA.docx   ← dokumen arsitektur (46 halaman sebagai PDF)
    ├── figures/                 ← 6 diagram & grafik (dibangkitkan dari data nyata)
    ├── screenshots/             ← 26 tangkapan layar (desktop, tablet, mobile, dua tema)
    ├── build_figures.py         ← pembangkit diagram
    ├── build_docx.py            ← pembangkit dokumen .docx
    └── capture_screenshots.py   ← pengambil tangkapan layar otomatis
```

---

## Menjalankan

### 1. Backend

```bash
cd Halida
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt

cd backend
../.venv/bin/python -m training.train_model          # latih & simpan artefak
../.venv/bin/python -m uvicorn app.main:app --port 8010
```

Buka <http://127.0.0.1:8010/docs> untuk dokumentasi API otomatis.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev            # http://localhost:3000
```

### 3. Membangkitkan Dokumentasi

```bash
# Diagram & grafik — membaca metrik nyata, bukan angka manual
.venv/bin/python docs/build_figures.py

# Tangkapan layar — kedua proses di atas harus sedang berjalan
.venv/bin/python docs/capture_screenshots.py

# Dokumen arsitektur .docx
.venv/bin/python docs/build_docx.py
```

---

## Endpoint

| Metode | Jalur | Kegunaan |
|---|---|---|
| `GET` | `/health` | Status layanan, kesiapan model, akurasi, jumlah entri |
| `POST` | `/api/v1/ask` | Kirim pertanyaan (ragam lisan & typo diterima) |
| `GET` | `/api/v1/topics` | Daftar 86 topik + jumlah kalimat |
| `GET` | `/api/v1/faq/{id}` | Detail satu topik berdasarkan id entri (`faq-001`) |
| `GET` | `/api/v1/metrics` | Metrik hasil pelatihan + selang kepercayaan + pembanding (dibaca dari `artifacts/metrics.json`) |
| `POST` | `/api/v1/feedback` | Penilaian pengguna atas satu jawaban (membantu / tidak) |
| `GET` | `/api/v1/review/summary` | Rekap antrean tinjauan. **Mati secara bawaan** (404); aktifkan dengan `FAQ_REVIEW_ENDPOINT_AKTIF=1` |

**Contoh:**

```bash
curl -X POST http://127.0.0.1:8010/api/v1/ask \
  -H "Content-Type: application/json" \
  -d '{"question":"saya tidak mampu bayar biaya sidang, apakah bisa gratis?"}'
```

```json
{
  "answer": "Masyarakat yang tidak mampu dapat mengajukan permohonan pembebasan biaya perkara...",
  "intent": "prodeo",
  "topic": "Pembebasan Biaya Perkara (Prodeo)",
  "confidence": 0.615,
  "band": "medium",
  "is_fallback": false,
  "source_faq_id": "faq-003",
  "alternatives": [
    {
      "intent": "biaya_perkara",
      "topic": "Biaya Perkara",
      "question_count": 11,
      "sample_question": "Berapa biaya yang harus dibayar untuk berperkara di pengadilan?"
    }
  ],
  "references": ["UU Nomor 16 Tahun 2011 tentang Bantuan Hukum", "..."],
  "sections": [
    {"title": "Berkas yang perlu disiapkan", "points": ["Surat gugatan atau permohonan...", "..."]}
  ],
  "suggestions": ["Berapa biaya yang harus dibayar untuk berperkara di pengadilan?"]
}
```

`alternatives` berisi objek topik lengkap (bukan sekadar nama intent) supaya antarmuka dapat
menampilkan contoh pertanyaan tanpa permintaan tambahan. `suggestions` adalah daftar teks
pertanyaan siap-klik yang diturunkan dari `alternatives`.

---

## Prinsip yang Ditegakkan

**1. Jawaban berasal dari kurasi, bukan generasi model.**
Model hanya menentukan topik. Isi jawaban diambil verbatim dari entri yang ditulis dan
diverifikasi manusia, lengkap dengan rujukan. Konsekuensinya: keterlacakan dan keamanan
hukum; batasannya: sistem tidak menjawab di luar 86 topik, dan itu ditangani eksplisit.

**2. Batas lapisan ditegakkan mesin, bukan disepakati.**
`tests/test_domain_purity.py` menelusuri AST setiap berkas domain dan menggagalkan
pengujian bila ditemukan impor framework. Clean architecture di sini dijalankan, bukan
hanya disebutkan.

**3. Keyakinan rendah tidak dipaksa menjadi jawaban.**
Probabilitas < 0,35 memicu jalur fallback: sistem menyatakan tidak yakin, menampilkan
daftar topik, dan mengarahkan ke Posbakum. Ambangnya kebijakan domain, bukan angka
telanjang di dalam router atau model.

**4. Tidak ada angka yang ditulis manual di dokumen.**
Diagram, grafik, tabel benchmark, dan seluruh angka di `.docx` dibaca dari
`artifacts/metrics.json` dan `faq_entries.json`. Panel Metrik di antarmuka juga —
ia memanggil `GET /api/v1/metrics`, yang membaca berkas metrik yang sama. Melatih
ulang model lalu me-restart layanan sudah cukup untuk memperbarui seluruh angka
yang tampil; tidak ada satu pun yang perlu disunting tangan.

**5. Kegagalan dicatat, bukan dibuang.**
Setiap pertanyaan yang ditolak atau dijawab dengan keyakinan rendah masuk ke antrean
tinjauan (`backend/artifacts/review_queue.jsonl`), beserta tombol penilaian pengguna
di antarmuka. Tanpa itu, penambahan topik dan kata kunci hanya menebak. Teks warga
**tidak** disimpan secara bawaan — hanya sidik dan metadata topik — dan penyimpanan
teks harus diaktifkan sadar lewat `FAQ_REVIEW_SIMPAN_TEKS=1`.

**6. Pelindung HTTP diuji dengan permintaan sungguhan, bukan diperiksa di kode.**
`backend/app/interface/http/security.py` memasang batas laju per-IP (kuota terpisah
untuk `/ask` dan `/umpan-balik`, jawaban `429` + `Retry-After`), batas ukuran badan
permintaan (`413`), serta header `X-Content-Type-Options`, `X-Frame-Options`,
`Referrer-Policy`, `Content-Security-Policy`, dan HSTS yang **hanya** dikirim lewat
HTTPS. Galat tak terduga dijawab dengan pesan umum — jejak tumpukan tidak pernah
keluar ke klien. `/health` sengaja tidak dibatasi agar pemantauan tidak ikut terblokir.
Ketigabelas perilaku itu diuji di `tests/test_keamanan_http.py` dengan `TestClient`,
bukan diasumsikan dari membaca dekorator.

Di sisi halaman, `frontend/src/middleware.ts` mengirim CSP ber-nonce per-permintaan
(nonce diteruskan `src/app/layout.tsx` ke skrip tema), plus `frame-ancestors 'none'`
dan `object-src 'none'`. Diverifikasi di Chromium: **0 pelanggaran CSP, 0 galat JS**,
tema tetap terpasang. `npm audit` melaporkan **0 kerentanan**.

**7. Tidak ada kode mati yang dibiarkan menua.**
`docs/audit_clean_code.py` mengukur panjang berkas dan fungsi, kedalaman sarang,
jumlah parameter wajib, duplikasi blok 12 baris, serta `any` di TypeScript. Ambangnya
bukan selera: berkas ≤ 400 baris, fungsi ≤ 60 baris, sarang ≤ 4. Saat ini **0 temuan**.
Dua berkas yang dulu melewati ambang sudah dipecah menurut tanggung jawab —
`answer_faq.py` dari 714 menjadi 397 baris, dan `chat-panel.tsx` dari 565 menjadi 331
baris ditambah `chat-bubbles.tsx`.

---

## Keterbatasan

- Korpus kecil
- **Kalimat uji mengikuti pola data latih.** Akurasi held-out 98,3 % turun menjadi
  94,0 % pada pembagian acak dan 93,6 % pada held-out kalimat panjang. Penurunan itu
  kecil, tetapi belum menangkap masalah sebenarnya: seluruh kalimat uji di ketiga
  skenario tetap berpola sama dengan data latih. Pada **41 kalimat manusia yang tidak
  mengikuti template** (`training/uji_kalimat_baru.py`), akurasi tepat
  **90,2 %** (77,5–96,1 % pada selang 95 %). Angka itulah yang paling layak dikutip
  untuk klaim ke pengguna nyata — bukan 98,3 %.
- **67 topik dokumen memakai template kalimat seragam.** Pola "berapa lama proses X",
  "syarat X apa saja" diulang untuk tiap layanan. Model jadi mudah menghafal pola,
  bukan membedakan layanan. Ini kelemahan bentuk data, bukan kekurangan data: daftar
  persyaratan tiap layanan memang berbeda dan sudah masuk ke `sections`.
- **Data uji held-out 172 kalimat.** Selang kepercayaan 95 %-nya 95,0–99,4 %, jadi
  selisih beberapa poin antarmodel pada set ini belum tentu bermakna.
- **Logistic Regression mengalahkan Random Forest** pada ketiga skenario
  (99,4 % vs 98,3 %; 96,4 % vs 94,0 %; 96,5 % vs 93,6 %). Random Forest dipertahankan
  karena merupakan model yang dirancang dalam penelitian ini, dan selisih itu
  dilaporkan terbuka di panel Metrik.
- **Topik lama `dokumen_persyaratan` kehilangan f1** (0,00 dari 2 kalimat uji) setelah
  topik layanan spesifik masuk — pertanyaan "dokumen apa saja" kini dijawab topik
  layanan yang memang punya daftar persyaratan sendiri. Perlu diputuskan: dipertahankan
  sebagai topik penampung, atau dilebur.
- TF-IDF bersifat leksikal: kata yang tidak pernah muncul di data latih akan diabaikan.
- Koreksi typo memakai jarak Damerau-Levenshtein maksimal satu suntingan. Typo yang
  lebih parah sengaja TIDAK dikoreksi agar sistem tidak menebak.
- Kata kunci berstrip (`e-court`) pernah gagal dicocokkan karena pemotongan token;
  bug ini sudah diperbaiki dan dikunci oleh `tests/test_kata_kunci_invarian.py`.
- **Lima pertanyaan di luar wilayah masih lolos penjaga bukti domain** karena kata
  umum yang juga dipakai topik lama ("biaya", "bank", "domisili", "dokumen").
  Contoh: "biaya masuk kolam renang" dan "prosedur ganti nama di rekening bank".
  Kebocoran ini **sudah ada sebelum 67 topik dokumen masuk** dan tidak bertambah
  (`training/bandingkan_penjaga.py` melaporkan 0 kebocoran baru), tetapi belum
  diperbaiki.
- **Celah cakupan masih ada**: poligami tanpa izin, lama proses sidang, dan salinan
  putusan yang terlambat belum punya topik. Pertanyaan seperti itu masuk antrean
  tinjauan, bukan dijawab dengan tebakan.
- Topik dengan kalimat paling sedikit cenderung ber-recall lebih rendah (lihat confusion
  matrix di dokumen arsitektur).
- Sistem adalah pendampingan awal, **bukan** pemberi nasihat hukum.

---

## Dokumen Terkait

- **`RUNNING.md`** — panduan menjalankan server dari nol: penyiapan, perintah, endpoint,
  audit, dan masalah yang sering terjadi beserta pesan galat aslinya.
- `docs/Rekomendasi-Arsitektur-SIPERDATA.docx` — dokumen arsitektur lengkap: 15 bab,
  17 tabel, 21 gambar, lampiran tangkapan layar.
- `docs/README.md` — cara membangkitkan ulang diagram, tangkapan layar, dan dokumen.
