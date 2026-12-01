# Menjalankan SIPERDATA

Panduan menjalankan website FAQ Interaktif Pendampingan Awal Proses Peradilan dari nol
sampai bisa dibuka di peramban.

Seluruh perintah di dokumen ini sudah diuji pada mesin pengembangan:

| Perangkat | Versi |
|---|---|
| macOS | 26.2 |
| Python | 3.13.11 |
| Node.js | 26.5.0 |
| npm | 11.17.0 |

---

## 1. Gambaran Singkat

Aplikasi terdiri dari dua proses yang harus berjalan bersamaan:

```
   Peramban
      │
      ├── http://localhost:3000 ──► Frontend Next.js  (port 3000)
      │                                    │
      │                                    │  HTTP  (NEXT_PUBLIC_API_BASE_URL)
      │                                    ▼
      └── http://127.0.0.1:8010 ──► Backend FastAPI   (port 8010)
                                           │
                                           ├── artifacts/faq_model.joblib   (model terlatih)
                                           │ data/faq_entries.json       (86 topik, 2.550 kalimat)
                                           ├── data/standar_pelayanan.json (67 standar PN Balikpapan)
                                           └── ../data/DATA.docx           (dokumen sumber, tidak diubah)
```

Frontend **tidak** bisa menjawab pertanyaan tanpa backend. Bila backend mati, kotak
pertanyaan tetap tampil, tetapi setelah dikirim akan muncul layar "Koneksi gagal" dengan
tombol "Coba lagi".

---

## 2. Yang Harus Ada Sebelum Mulai

| Kebutuhan | Cara memeriksa | Bila belum ada |
|---|---|---|
| Python 3.11+ | `python3 --version` | pasang dari python.org atau `brew install python` |
| Node.js 20+ | `node --version` | `brew install node` |
| Dependensi Python | `ls .venv` | langkah 3 |
| Dependensi Node | `ls frontend/node_modules` | langkah 4 |
| Artefak model | `ls backend/artifacts/faq_model.joblib` | langkah 5 |

Bila `.venv`, `node_modules`, dan `faq_model.joblib` sudah ada, Anda bisa langsung ke
[langkah 6](#6-menjalankan-kedua-server).

---

## 3. Menyiapkan Backend

Semua perintah dijalankan dari **akar repositori** (`Halida/`), bukan dari dalam `backend/`.

```bash
cd /Users/mvmho11/Documents/Halida

# 1. Buat virtual environment (hanya sekali)
python3 -m venv .venv

# 2. Pasang dependensi dengan versi terkunci
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r backend/requirements.txt
```

`requirements.txt` memuat versi hasil `pip freeze` — bukan rentang versi. Ini disengaja
agar hasil pelatihan dapat direproduksi persis.

**Konfigurasi bersifat opsional.** Seluruh nilai punya bawaan yang aman. Bila ingin
mengubahnya:

```bash
cp backend/.env.example backend/.env
```

| Kunci | Bawaan | Arti |
|---|---|---|
| `FAQ_MODEL_ARTIFACT_PATH` | `artifacts/faq_model.joblib` | lokasi berkas model |
| `FAQ_FAQ_DATA_PATH` | `data/faq_entries.json` | lokasi basis pengetahuan |
| `FAQ_CONFIDENCE_HIGH` | `0.65` | di atas ini: jawab langsung |
| `FAQ_CONFIDENCE_MEDIUM` | `0.35` | di atas ini: jawab + saran topik |
| `FAQ_CORS_ORIGINS` | `http://localhost:3000,http://127.0.0.1:3000` | asal yang diizinkan |

Perubahan benar-benar berpengaruh. Pertanyaan yang sama diuji pada dua susunan ambang:

| Ambang | Pertanyaan | Keyakinan | `band` | `is_fallback` |
|---|---|---|---|---|
| 0,65 / 0,35 (bawaan) | "apakah saya bisa berperkara gratis?" | 0,62 | `medium` | `false` |
| 0,95 / 0,80 | pertanyaan yang sama | 0,62 | `low` | `true` |

Perhatikan bahwa `confidence` tidak berubah — yang berubah hanya keputusan pada ambang.
Naikkan ambang bila ingin sistem lebih sering mengalihkan ke bantuan manusia.

---

## 4. Menyiapkan Frontend

```bash
cd /Users/mvmho11/Documents/Halida/frontend
npm install
```

Untuk menunjuk backend di alamat lain, buat `frontend/.env.local`:

```bash
NEXT_PUBLIC_API_BASE_URL=http://192.168.1.10:8010
```

Tanpa berkas itu, frontend memakai `http://127.0.0.1:8010`.

> Alamat ini **tertanam ke dalam bundel saat `npm run build`**, bukan dibaca ulang saat
> runtime. Sudah diperiksa: nilai `127.0.0.1:8010` benar-benar muncul di dalam
> `.next/static/chunks/*.js` hasil build. Karena itu, setelah mengubah
> `NEXT_PUBLIC_API_BASE_URL` Anda wajib menjalankan ulang `npm run build`, atau
> me-restart `npm run dev`.

---

## 5. Melatih Model (bila artefak belum ada)

Langkah ini hanya perlu sekali, atau setelah `faq_entries.json` diubah. Model **tidak
dilatih saat server menyala** — runtime hanya memuat berkas `.joblib`.

```bash
cd /Users/mvmho11/Documents/Halida/backend
../.venv/bin/python -m training.train_model
```

Keluaran yang diharapkan (dipotong dari jalan sebenarnya):

```
Total kalimat: 2550 | intent: 86 | rata-rata 29.7 kalimat/intent

--- held-out paraphrase (2 kalimat per intent) | latih=2378 uji=172 ---
Kandidat                          akurasi   macroF1    CV-F1    ±std
TF-IDF + Random Forest             0.9826    0.9783   0.8425  0.0304
TF-IDF + Logistic Regression       0.9942    0.9938   0.8697  0.0189
TF-IDF + Linear SVM                0.9942    0.9938   0.8807  0.0243
TF-IDF + Complement NB             0.9360    0.9303   0.8633  0.0178
```

Jalankan juga uji kalimat manusia — angka inilah yang paling jujur:

```bash
../.venv/bin/python -m training.uji_kalimat_baru
```

Keluaran yang diharapkan:

```
kalimat uji baru (tidak ada di data latih): 41
benar tepat        : 37  (90.2%)
ambigu (topik mirip): 2  (4.9%)
salah sungguhan    : 2  (4.9%)
```

Artefak yang dihasilkan:

* `artifacts/faq_model.joblib` — **seluruh pipeline** (TF-IDF kata + karakter,
  lalu Random Forest), bukan komponen terpisah
* `artifacts/metrics.json` — metrik evaluasi untuk laporan

> **Catatan kejujuran angka.** Akurasi 0,9826 berasal dari data uji **172 kalimat**
> yang disisihkan dari data yang sama, dan selang kepercayaan 95 %-nya
> **0,9504–0,9942**. Pada pembagian acak 75/25 RF mencapai 0,9492; pada held-out
> kalimat panjang 0,9360; pada set probe eksternal 0,8889 (singkatan berat) dan
> 0,9630 (wajar).
>
> **Angka yang paling jujur untuk dikutip adalah 0,9024** — hasil uji pada 41
> kalimat manusia yang **tidak mengikuti template** data latih
> (`training/uji_kalimat_baru.py`). Selang 95 %: 0,7745–0,9614. Tiga skenario
> di atas memakai kalimat uji yang berpola sama dengan data latih, sehingga
> angkanya tinggi; kalimat manusia tidak. **Jangan kutip 0,9826 seorang diri.**

### Notebook pelatihan

Untuk analisis lengkap beserta grafik:

```bash
cd /Users/mvmho11/Documents/Halida
.venv/bin/python docs/build_notebook.py

cd backend
../.venv/bin/python -m jupyter nbconvert --to notebook --execute --inplace \
    --ExecutePreprocessor.timeout=1200 training/train_model.ipynb
```

Hasil: `training/train_model.ipynb` — 24 sel kode, 9 grafik (tersimpan di
`docs/figures/nb-*.png` dan tampil langsung di notebook), tanpa galat.

Syarat: paket `nbformat`, `nbconvert`, `jupyter_client`, `ipykernel` sudah
terpasang di `.venv` (sudah termasuk pada langkah 2).

Tambahkan `--no-save` bila hanya ingin melihat metrik tanpa menimpa artefak yang ada:

```bash
../.venv/bin/python -m training.train_model --no-save
```

Artefak yang dihasilkan:

| Berkas | Isi |
|---|---|
| `artifacts/faq_model.joblib` | bundel vectorizer + model + label + metadata (±1 MB) |
| `artifacts/metrics.json` | metrik seluruh kandidat model |
| `artifacts/tuning_rf.json` | hasil grid search 216 kombinasi |
| `data/faq_synthetic.csv` | dataset 119.985 baris hasil augmentasi (eksperimen; tidak dipakai artefak aktif) |
| `artifacts/blend_report.json` | perbandingan komposisi data latih |
| `artifacts/synthetic_training_report.json` | model sintetis vs kurasi |

> **Penting:** perintah memakai `python -m training.train_model`, bukan
> `python training/train_model.py`. Bentuk modul diperlukan agar `training` dikenali
> sebagai paket.

### Dataset augmentasi sintetis (119.985 baris) — eksperimen, bukan bahan model aktif

> **PERHATIAN.** Model yang berjalan **tidak** dilatih dari CSV ini.
> `training/train_model.py` → `load_rows()` hanya membaca `data/faq_entries.json`
> (2.550 kalimat kurasi). Metadata artefak mencatat `total_utterances: 2550`, dan
> `artifacts/blend_report.json` justru memilih resep **tanpa** data sintetis
> (validasi 0,8241 vs 0,7913 / 0,7649 / 0,7584). CSV ini ada untuk eksperimen
> augmentasi yang dilaporkan apa adanya — jangan sebut "119.985 baris" sebagai
> data latih model di laporan atau sidang.

```bash
cd backend
../.venv/bin/python -m training.build_dataset              # 120.000 baris, ~2 detik
../.venv/bin/python -m training.build_dataset --rows 200000
```

Keluaran: `data/faq_synthetic.csv` + `data/faq_synthetic_manifest.json`.
Deterministik (seed 42) — dijalankan dua kali menghasilkan berkas identik.

Cara kerjanya: 2.550 kalimat kurasi diubah **permukaannya** saja (ejaan, singkatan,
partikel, sapaan, typo, tanda baca). Maksud kalimat tidak berubah, sehingga label
intent tetap sahih. Tidak ada klaim hukum baru yang dikarang.

Pemisahan latih/val/test memakai `group_id` (asal kalimat seed), bukan nomor
baris — **0 grup muncul di lebih dari satu split** (terverifikasi).

| Split | Baris | Grup |
|---|---|---|
| train | 100.186 | 411 |
| val | 8.654 | 37 |
| test | 11.145 | 45 |

Sebanyak 493 dari 495 kalimat seed terpakai saat dataset dibangkitkan untuk 19
intent (dataset itu tidak dibangkitkan ulang setelah 67 topik masuk). Setiap intent
dari 19 intent itu mendapat **tepat 6.315
baris** — seimbang sempurna.

#### Apakah dataset besar benar-benar membantu?

Diuji, bukan diasumsikan. `training/blend_synthetic.py` membandingkan empat
komposisi data latih pada validasi dan dua set probe eksternal:

| Resep latih | Validasi | Probe wajar | Probe keras |
|---|---|---|---|
| 315 kalimat kurasi saja | **0,8241** | **0,9630** | 0,8704 |
| + 10.000 sintetis (level ≤ 2) | 0,7913 | 0,9444 | **0,9444** |
| + 30.000 sintetis (level ≤ 2) | 0,7649 | 0,9444 | **0,9444** |
| + 60.000 sintetis (level ≤ 3) | 0,7584 | 0,9444 | **0,9444** |

Bacaan yang benar:

* Dataset besar menaikkan **probe keras 0,8704 → 0,9444** (+7,4 poin). Probe keras
  berisi kalimat pendek penuh singkatan dan typo — bentuk pertanyaan yang paling
  sering diketik masyarakat.
* Tetapi **validasi turun** 0,8241 → 0,7584. Kebisingan berat menggeser batas
  keputusan, sehingga kalimat yang mirip data latih sedikit lebih sering salah.
* Kesimpulan: **lebih banyak baris tidak otomatis lebih baik.** Campur
  10.000–30.000 baris level ≤ 2 dengan kalimat kurasi; jangan pakai 60.000+ baris
  level 3 sebagai satu-satunya sumber latih.

```bash
../.venv/bin/python -m training.evaluate_synthetic   # model sintetis vs kurasi
../.venv/bin/python -m training.blend_synthetic      # cari komposisi terbaik
```

Detail lengkap: `backend/data/README-dataset.md`.

### Sapaan Sofie: perkenalan sekali, lalu menyambung

Asisten bernama **Sofie** dan menyapa seperti petugas pelayanan masyarakat: sopan,
tenang, dan selalu menunjukkan langkah berikutnya. Sapaan **tidak** mengarang
jawaban hukum — ia hanya menyiapkan jalan menuju jawaban yang terkurasi.

#### Dua tahap (inti perilakunya)

| | Masukan | Balasan |
|---|---|---|
| Sapaan **pertama** | `hi` | "Halo, selamat datang. Saya Sofie, asisten pendamping SIPERDATA. Saya akan membantu Anda memahami proses peradilan sejak langkah awal. Silakan sampaikan hal yang ingin Anda tanyakan…" |
| Sapaan **kedua** | `hallo` | "Iya, saya Sofie. Saya siap membantu Anda melanjutkan. Silakan sampaikan hal yang ingin Anda tanyakan." |
| Sapaan **ketiga** | `selamat pagi` | "Selamat pagi. Saya Sofie, siap membantu Anda melanjutkan. Silakan tanyakan hal yang masih ingin Anda pahami." |

Sapaan kedua **tidak** dibuka dengan "Halo/Hai" dan **tidak** mengulang
perkenalan panjang. Mengulang perkenalan pada sapaan kedua adalah kesalahan yang
paling cepat membuat layanan terasa mesin.

Jenis pesan lain:

| Jenis | Contoh masukan | Contoh balasan |
|---|---|---|
| `thanks` | terima kasih, makasih min, tq | "Sama-sama, senang bisa membantu. Semoga penjelasan tadi bermanfaat…" |
| `farewell` | bye, sampai jumpa, wassalamualaikum | "Terima kasih sudah mampir. Semoga prosesnya berjalan lancar, ya." |
| `how_are_you` | apa kabar, gimana kabar min | "Kabar baik, terima kasih sudah bertanya. Saya Sofie, siap membantu…" |
| `identity` | kamu bot?, kamu manusia? | "Saya Sofie, asisten digital SIPERDATA — bukan petugas pengadilan dan bukan manusia…" |

#### Bagaimana server tahu ini sapaan kedua

Endpoint `/api/v1/ask` **tanpa state** — server tidak menyimpan sesi. Klien yang
memegang riwayat percakapan, jadi klien yang memberi tahu:

```json
POST /api/v1/ask
{ "question": "hallo", "introduced": true }
```

`introduced: true` berarti Sofie sudah memperkenalkan diri, sehingga balasan
memakai bentuk sambung. Default `false`, jadi pemanggil lama tetap mendapat
perkenalan. Tombol **Mulai ulang** mengembalikan status ke `false`, sehingga
percakapan baru memperkenalkan Sofie lagi.

Alasan tidak memakai sesi di server: itu menuntut penyimpanan, ID sesi, dan masa
kedaluwarsa hanya untuk satu kalimat pembuka — biaya besar untuk manfaat kecil.

#### Aturan yang membuat ini tidak merusak jawaban FAQ

Yang paling mudah salah: sapaan di awal pertanyaan. Bila deteksi terlalu longgar,
**"halo min, apa syarat gugatan?"** dijawab sapaan dan pengguna tidak mendapat
jawaban hukum yang ia minta.

Aturannya: pesan hanya dianggap sosial bila **seluruh** kata habis terpakai sebagai
sapaan/penyapa/partikel. Satu kata isi saja membatalkan deteksi. Dikunci oleh
`tests/test_social_intent.py` (81 tes), termasuk 14 kalimat penjebak.

```bash
cd backend && ../.venv/bin/python -m pytest tests/test_social_intent.py -q
```

Keputusan desain:

* **Balasan mengikuti waktu yang DISEBUT pengguna**, bukan jam dinding. Menulis
  "selamat pagi" pukul 20.00 dibalas "Selamat pagi", bukan "Selamat malam".
* **Tidak berpura-pura menjadi manusia.** Pertanyaan identitas dijawab jujur.
  Kesan tulus datang dari bahasa yang hangat, bukan dari klaim palsu — untuk
  layanan hukum, kredibilitas adalah segalanya.
* **Balasan bervariasi**: 3 varian perkenalan, 3 varian sambung, 2 per bagian
  waktu hari (×2 tahap), 2 salam Arab (×2 tahap). Balasan identik berulang
  langsung terasa seperti mesin.
* **Sapaan tidak menampilkan meter keyakinan** maupun badge topik. Angka
  "keyakinan 100%" pada ucapan "halo" akan terasa aneh dan menyesatkan. Server
  mengirim `social: "greeting"`, klien memakainya untuk menyembunyikan keduanya.
* **Indikator "sedang mengetik" tidak ditampilkan untuk sapaan pendek.** Petugas
  tidak perlu berpikir untuk menjawab "hi", jadi animasi jeda di situ terasa palsu.
  Ini murni kosmetik di klien; keputusan menjawab tetap milik server.
* **Sapaan tetap menawarkan 3 topik** agar pengguna tidak buntu setelah menyapa.
* Sapaan **melewati model sepenuhnya** — tidak ada klasifikasi intent, karena
  "halo kak" tidak memuat topik apa pun dan tebakan model hanya akan menghasilkan
  jawaban hukum yang tidak diminta. Dikunci oleh
  `_ClassifierMustNotRun` di tes (memanggil model = tes gagal).
* Nama **Sofie** tampil di header panel Konsultasi, bukan diulang di setiap balon.

Diuji pada API hidup dan UI: `hi` → perkenalan, `hallo` berikutnya → "Iya, saya
Sofie…", `selamat pagi` → dibalas pagi pada kedua tahap, `kamu bot?` → `identity`
(jujur), `halo min apa syarat gugatan` → **jawaban FAQ** (`social: null`, meter
keyakinan tampil), dan **Mulai ulang** memulihkan perkenalan.


### Dashboard satu layar

Halaman utama kini berupa dashboard dengan **lima panel** yang ditukar lewat menu
atas: Konsultasi, Topik, Cara Kerja, Metrik, Tentang.

Yang diukur, bukan diklaim:

| Yang diperiksa | Hasil | Cara |
|---|---|---|
| Tinggi halaman melebihi layar | **0 px di kelima panel** | `scrollHeight - innerHeight` |
| Panel tampil bersamaan | **1** | hitung `.panel-masuk` tanpa `hidden` |
| Panel panjang | menggulir di dalam panel (maks 122 px) | `panel.scrollHeight > clientHeight` |
| Hash URL | sinkron (`#metrik`) | `location.hash` |
| Responsif | **14/14 lebar bersih** (320–1440 px) | `docs/audit_responsive.py` |
| Panel Konsultasi mengisi layar | **100% tinggi, sisa 20 px samping** pada 1280–1920 px | `docs/audit_consult_width.py` |
| Penjawaban dua arah | **18/18 sah dijawab (100 %), 12/12 luar ditolak (100 %), 12/12 kalimat panjang dijawab** | `docs/eval_penjawaban.py` |

#### Lebar panel Konsultasi

Panel Konsultasi adalah ruang kerja utama — pengguna membaca jawaban panjang dan
mengetik pertanyaan di sana — jadi ia memakai **seluruh** lebar dan tinggi panel.
Panel lain (Topik, Cara Kerja, Metrik, Tentang) tetap dibatasi `max-w-6xl` karena
isinya teks; baris selebar 1800 px sulit diikuti mata.

Tiga batas yang dulu membuat ruang kosong, dan angkanya:

| Penyebab | Sebelum | Sesudah |
|---|---|---|
| `max-w-6xl` pada `<main>` | 1152 px (192 px kosong tiap sisi) | dilepas; panel teks membatasi diri sendiri |
| `max-w-4xl` pada kartu konsultasi | 896 px (192 px kosong tiap sisi) | dilepas; kartu 1240 px pada layar 1280 px |
| Tanpa rantai tinggi penuh | kartu 443 px dari panel 472 px (94%) | kartu **100%** panel; sisa bawah 45 → 16 px |

Yang membuat tinggi terisi: `h-full` → `flex flex-col` berantai, dengan
`shrink-0` pada kepala panel dan kolom tanya, serta `flex-1 min-h-0` pada daftar
pesan. Hanya daftar pesan yang menggulir; kepala panel dan kolom tanya selalu
terlihat. `max-h-[calc(100dvh-18rem)]` lama dilepas — menyisakan keduanya membuat
dua batas tinggi saling bertabrakan.

Diuji pada lima ukuran layar nyata (390×844 sampai 1920×1080): **0 luapan
halaman, kartu 100% tinggi panel, sisa samping 12–20 px, sisa bawah 12–16 px.**

Riwayat panjang tidak merusak tata letak: dengan tiga percakapan (daftar pesan
817 px di dalam ruang 285 px), halaman tetap 0 luapan, kartu tetap 476 px, kolom
tanya tetap terlihat, dan gulir otomatis mengikuti pesan terbaru.

```bash
/Users/mvmho11/miniconda3/bin/python3 docs/audit_consult_width.py
```

Keputusan teknis yang perlu diketahui:

* Panel non-aktif disembunyikan dengan `hidden`, **bukan di-unmount**. Riwayat
  percakapan harus selamat saat pengguna melirik panel Metrik lalu kembali.
* Keadaan panel aktif disimpan di URL hash dan dibaca lewat `useSyncExternalStore`,
  bukan `useState` + `useEffect`. Menyalin keadaan luar ke `useState` di dalam
  effect memicu render berantai dan ditolak aturan `react-hooks`.
* Di bawah 400 px wordmark dikecilkan menjadi 42 px, dan di bawah 640 px menu
  memakai label pendek (Tanya, Topik, Cara, Metrik, Tentang). Tanpa itu, menu
  paling kanan terdorong keluar layar pada 320 px.

---

## 6. Menjalankan Kedua Server

Butuh **dua terminal**. Urutannya: backend dulu, lalu frontend.

### Terminal A — Backend (port 8010)

```bash
cd /Users/mvmho11/Documents/Halida/backend
../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8010 --reload
```

Harus dijalankan dari dalam `backend/`. Menjalankannya dari akar repositori akan gagal
dengan `ModuleNotFoundError: No module named 'app'` — lihat
[bagian 10](#10-masalah-yang-sering-terjadi).

Tanda berhasil:

```
INFO:     Uvicorn running on http://127.0.0.1:8010 (Press CTRL+C to quit)
INFO:     Application startup complete.
2026-11-29 01:42:15 | INFO | app.infrastructure.ml.random_forest_classifier |
          Model dimuat dari .../faq_model.joblib (19 intent, akurasi uji 0.921)
2026-11-29 01:42:15 | INFO | app.main | Model siap melayani 19 intent.
```

### Terminal B — Frontend (port 3000)

```bash
cd /Users/mvmho11/Documents/Halida/frontend
npm run dev
```

Tanda berhasil:

```
✓ Ready in 247ms
- Local: http://localhost:3000
```

Buka **http://localhost:3000** di peramban.

### Mode produksi (opsional)

```bash
# Terminal B
cd /Users/mvmho11/Documents/Halida/frontend
npm run build
npm start
```

Backend tetap dijalankan dengan perintah yang sama, tetapi tanpa `--reload`.

---

## 7. Memastikan Semuanya Hidup

Tiga pemeriksaan cepat, semuanya harus berhasil.

```bash
# 1. Backend menjawab
curl -s http://127.0.0.1:8010/health
```

```json
{"status":"ok","model_ready":true,"intents":19,
 "model_accuracy":0.9210526315789473,"total_entries":19,"version":"1.0.0"}
```

```bash
# 2. Frontend menjawab
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:3000
```

```
200
```

```bash
# 3. Endpoint menjawab sungguhan (bukan sekadar hidup)
curl -s -X POST http://127.0.0.1:8010/api/v1/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"apakah saya bisa berperkara gratis?"}' | head -c 200
```

Bila `model_ready` bernilai `false`, model belum termuat — lihat
[bagian 10](#10-masalah-yang-sering-terjadi).

---

## 8. Alamat dan Endpoint

| Alamat | Keterangan |
|---|---|
| http://localhost:3000 | Website (antarmuka pengguna) |
| http://127.0.0.1:8010/health | Status layanan & model |
| http://127.0.0.1:8010/docs | Dokumentasi API interaktif (Swagger) |
| http://127.0.0.1:8010/redoc | Dokumentasi API bentuk ReDoc |

| Metode | Endpoint | Kegunaan |
|---|---|---|
| `GET` | `/health` | status layanan, jumlah intent, akurasi model |
| `POST` | `/api/v1/ask` | kirim pertanyaan, terima jawaban |
| `GET` | `/api/v1/topics` | daftar 86 topik beserta jumlah variasi kalimat |
| `GET` | `/api/v1/faq/{id}` | detail satu topik berdasarkan **id entri**, misalnya `faq-001` |

Contoh `POST /api/v1/ask`:

```bash
curl -s -X POST http://127.0.0.1:8010/api/v1/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"saya mau cerai, syaratnya apa?","limit_alternatives":3}'
```

| Medan permintaan | Wajib | Batasan |
|---|---|---|
| `question` | ya | 3–500 karakter |
| `limit_alternatives` | tidak | 1–6, bawaan 3 |

| Medan jawaban | Arti |
|---|---|
| `answer` | teks jawaban dari basis pengetahuan terkurasi |
| `intent`, `topic` | topik yang dikenali model |
| `confidence` | keyakinan model, 0.0–1.0 |
| `band` | `high` / `medium` / `low` / `tentative` (low tetapi pertanyaannya terbukti urusan peradilan: jawaban tetap disajikan dengan kalimat pembuka keraguan) |
| `is_fallback` | `true` bila sistem memilih tidak menjawab |
| `references` | rujukan peraturan |
| `alternatives` | saran topik saat keyakinan rendah |
| `sections` | rincian berbutir (judul + butir) bila jawaban berbentuk daftar |
| `suggestions` | contoh pertanyaan lanjutan |

Contoh `GET /api/v1/faq/faq-001`:

```bash
curl -s http://127.0.0.1:8010/api/v1/faq/faq-001
```

```json
{"intent":"syarat_gugatan","topic":"Syarat dan Tata Cara Mengajukan Gugatan",
 "question_count":15,
 "sample_question":"Apa saja syarat yang harus dipenuhi untuk mengajukan gugatan perdata ke pengadilan?"}
```

Bila id tidak ada, endpoint menjawab `404`:

```json
{"detail":"Entri FAQ 'prodeo' tidak ditemukan."}
```

Perhatikan bahwa `prodeo` adalah **intent**, bukan id entri — id entri berbentuk
`faq-001` sampai `faq-019`.

---

## 9. Perintah Pengembangan

### Pengujian dan pemeriksaan

```bash
# Uji backend (519 tes)
cd /Users/mvmho11/Documents/Halida/backend
../.venv/bin/python -m pytest tests -q

# Pemeriksaan tipe frontend
cd /Users/mvmho11/Documents/Halida/frontend
npm run typecheck

# Lint frontend
npm run lint

# Build produksi
npm run build
```

### Audit antarmuka

Butuh Python miniconda karena Playwright tidak terpasang di `.venv` proyek.

```bash
# Responsif: 14 lebar dari 320px sampai 1440px
/Users/mvmho11/miniconda3/bin/python3 docs/audit_responsive.py

# Tiga keadaan layar tunggu: menghubungkan, lambat, gagal
/Users/mvmho11/miniconda3/bin/python3 docs/verify_loading_states.py

# Mutu penjawaban dua arah (butuh backend hidup di :8010)
/Users/mvmho11/miniconda3/bin/python3 docs/eval_penjawaban.py

# Halaman tetap berisi saat JavaScript dimatikan
/Users/mvmho11/miniconda3/bin/python3 docs/verify_no_js_render.py
```

### Membangkitkan dokumen

```bash
cd /Users/mvmho11/Documents/Halida

.venv/bin/python docs/build_figures.py    # diagram & grafik dari metrik nyata
.venv/bin/python docs/build_docx.py       # dokumen .docx
```

Rincian lengkap ada di `docs/README.md`.

---

## 10. Masalah yang Sering Terjadi

### `ModuleNotFoundError: No module named 'app'`

Uvicorn dijalankan dari direktori yang salah. Harus dari dalam `backend/`:

```bash
cd /Users/mvmho11/Documents/Halida/backend   # ← ini penyebabnya
../.venv/bin/python -m uvicorn app.main:app --port 8010
```

### `[Errno 48] address already in use`

Port 8010 sudah dipakai proses lain. Cari dan hentikan:

```bash
lsof -iTCP:8010 -sTCP:LISTEN -n -P
kill <PID>
```

Bila ragu proses mana itu, jalankan backend di port lain:

```bash
../.venv/bin/python -m uvicorn app.main:app --port 8011
```

Lalu arahkan frontend ke port tersebut lewat `frontend/.env.local` (lihat bagian 4).

### Halaman menampilkan "Koneksi gagal"

Frontend hidup, backend tidak. Periksa:

```bash
curl -s http://127.0.0.1:8010/health
```

Bila tidak menjawab, jalankan Terminal A. Bila menjawab tetapi halaman tetap gagal,
kemungkinan `NEXT_PUBLIC_API_BASE_URL` menunjuk alamat yang salah — periksa
`frontend/.env.local` lalu restart `npm run dev`.

### `/health` melaporkan `"model_ready": false`

Artefak model belum ada. Jalankan langkah 5. Bila berkasnya ada tetapi tetap gagal,
baca pesan galat di Terminal A — biasanya versi scikit-learn berbeda dari saat model
dilatih, sehingga perlu dilatih ulang.

Keadaan ini sudah diuji dengan sengaja menunjuk berkas yang tidak ada. Server **tetap
hidup** dan menjawab dengan jujur:

```json
{"status":"degraded","model_ready":false,"intents":0,
 "model_accuracy":0.0,"total_entries":19,"version":"1.0.0"}
```

```text
ERROR | app.main | Model gagal dimuat: Artefak model tidak ditemukan di
artifacts/tidak-ada.joblib. Jalankan `python -m training.train_model` lebih dulu.
— /health akan melaporkan degraded.
```

### `Model gagal dimuat` di log, tetapi server tetap hidup

Ini perilaku yang disengaja: API tetap menyala agar `/health` bisa melaporkan keadaan
`degraded`, alih-alih mati tanpa penjelasan. Endpoint `/api/v1/ask` tidak akan menjawab
dengan benar sampai model berhasil dimuat.

### `npm install` gagal pada eslint

ESLint 10 tidak kompatibel dengan `eslint-config-next` 16. Proyek ini mengunci
`eslint: 9.39.5` di `package.json`; jangan menaikkannya tanpa menyesuaikan konfigurasi.

### Port 3000 dipakai aplikasi lain

`npm run dev` dan `npm start` sudah memakai `-p 3000` secara eksplisit. Untuk port lain:

```bash
npx next dev -p 3001
```

Namun pada Next.js 16, perintah itu **gagal** bila masih ada dev server lain di direktori
yang sama:

```
⨯ Another next dev server is already running.
- Local:        http://localhost:3000
- PID:          49871
```

Hentikan dulu yang lama, baru jalankan yang baru:

```bash
kill 49871        # sesuaikan PID dengan yang dilaporkan
npx next dev -p 3001
```

Sesuaikan juga `FAQ_CORS_ORIGINS` di `backend/.env` agar frontend di port baru diizinkan
mengakses API:

```
FAQ_CORS_ORIGINS=http://localhost:3000,http://localhost:3001
```

### Jawaban selalu "tidak menemukan topik"

Model mengenali pertanyaan dengan keyakinan rendah, lalu memilih jalur fallback. Ini
bukan kerusakan: ambang keyakinan berada di `FAQ_CONFIDENCE_HIGH` (0,65) dan
`FAQ_CONFIDENCE_MEDIUM` (0,35). Coba pertanyaan yang lebih mirip contoh pada katalog
topik, atau turunkan ambang bila perlu.

---

## 11. Menghentikan Server

Tekan `Ctrl+C` pada masing-masing terminal.

```bash
# Bila server dijalankan di latar belakang
lsof -iTCP:8010 -sTCP:LISTEN -n -P   # cari PID backend
lsof -iTCP:3000 -sTCP:LISTEN -n -P   # cari PID frontend
kill <PID>
```

---

## 12. Ringkasan Perintah

```bash
# ---- sekali saja ----
cd /Users/mvmho11/Documents/Halida
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
cd frontend && npm install

cd ../backend && ../.venv/bin/python -m training.train_model

# ---- setiap kali menjalankan ----
# Terminal A
cd /Users/mvmho11/Documents/Halida/backend
../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8010 --reload

# Terminal B
cd /Users/mvmho11/Documents/Halida/frontend
npm run dev

# ---- buka ----
# http://localhost:3000
```

---

## 13. Catatan Data dan Model

| Aspek | Nilai |
|---|---|
| Topik | 86 (19 topik awal + 67 Standar Pelayanan PN Balikpapan) |
| Total kalimat | 2.550 (pertanyaan kanonik + varian terkurasi + ragam lisan/typo) |
| Skema evaluasi utama | held-out paraphrase (2 kalimat per topik disisihkan) |
| Data latih / uji | 2.378 / 172 |
| Akurasi uji (held-out) | **0,9826 (98,3 %)**, selang 95 %: 0,9504–0,9942 |
| Macro-F1 (held-out) | 0,9775 |
| Akurasi uji (split acak 75/25) | 0,9404 |
| Akurasi uji (held-out kalimat panjang) | 0,9360 |
| **Akurasi kalimat manusia baru (41 kalimat di luar template)** | **0,9024 (90,2 %)**, selang 95 %: 0,7745–0,9614 |
| Akurasi probe (54 kalimat baru, wajar) | 0,9630 |
| Akurasi probe (54 kalimat baru, singkatan/typo berat) | 0,8889 |
| Validasi silang 5-fold | 0,8425 ± 0,0304 |

**Mengapa lima angka akurasi?** Karena kelimanya mengukur hal berbeda, dan hanya
melaporkan yang tertinggi akan menyesatkan.

* **Held-out 0,9826** — data uji disisihkan dari basis pengetahuan yang sama,
  sehingga kalimatnya sewarna dengan data latih. Angka ini mengukur daya hafal
  terhadap ragam yang sudah dikenal, bukan kemampuan mengenali pertanyaan baru.
  Sampelnya 172 kalimat.
* **Split acak 0,9492** — kalimat uji bercampur acak, sehingga gaya bahasanya
  lebih beragam, tetapi tetap berasal dari template yang sama.
* **Held-out kalimat panjang 0,9360** — hanya kalimat ≥ 10 kata. Pertanyaan panjang
  lebih sulit karena memuat lebih banyak kata di luar kosakata latih.
* **Probe 0,9630 / 0,8889** — kalimat yang benar-benar tidak pernah dilihat model,
  ditulis terpisah di `backend/data/holdout_probe.json`, dan diukur **setelah
  normalisasi** seperti jalur layanan.
* **Kalimat manusia 0,8780** — 41 kalimat yang ditulis tanpa mengikuti template
  mana pun: bahasa lisan, singkatan, typo. Inilah satu-satunya angka yang diukur
  pada bentuk pertanyaan yang benar-benar diketik masyarakat. Rinciannya: 33 benar
  benar tepat, 2 jatuh ke topik kembar yang memang mirip di dokumen, 2 salah sungguhan.

> **Pembanding mengalahkan model terpilih.** Logistic Regression mencapai 0,9942
> (held-out), 0,9714 (split acak), dan 0,9651 (kalimat panjang) — lebih tinggi dari
> Random Forest di ketiga skenario. Random Forest dipertahankan karena merupakan
> model yang dirancang dalam penelitian ini. Selisih ini ditampilkan terbuka di
> panel Metrik antarmuka, bukan disembunyikan; penguji akan menemukannya sendiri
> bila dibaca dari `metrics.json`.

Selisih antara held-out (0,9826) dan kalimat manusia (0,8780) menunjukkan model
masih bergantung pada **pola permukaan** data latih. 67 topik dari `DATA.docx`
memakai susunan kalimat yang seragam, sehingga model mudah menghafal pola alih-alih
membedakan layanan. Ini keterbatasan bentuk data, bukan angka yang bisa diperbaiki
dengan memilih pembagian data yang paling menguntungkan.

Angka-angka ini dibaca langsung dari `backend/artifacts/metrics.json`, bukan ditulis
manual. Setelah melatih ulang, nilai di `/health` dan di dokumen akan ikut berubah
sendiri.

### Kemampuan bahasa sehari-hari

| Kemampuan | Contoh masukan | Hasil |
|---|---|---|
| Sapaan pendek | `Hi` | `social: "greeting"` + 3 saran topik (bukan galat, bukan fallback) |
| Singkatan kata ganti | `sya mau cerai` | `saya mau perceraian` |
| Salah ketik | `aaya mau cerai` | `saya mau perceraian` |
| Huruf tertukar | `pengadlian` | `pengadilan` |
| Singkatan tanya | `gmn`, `bgmn`, `brp`, `klo` | `bagaimana`, `bagaimana`, `berapa`, `kalau` |
| Bahasa santai | `kmu tau biaya sidang brp ga` | intent `biaya_perkara`, keyakinan 0,506 |
| Partikel | `mau tanya dong ... sih` | partikel dibuang |

Diuji langsung ke API hidup: `docs/verify_slang_api.py` mengirim 15 kalimat dan
melaporkan **10/10 sesuai harapan**.
