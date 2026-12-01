# Dokumentasi

Seluruh berkas di direktori ini **dibangkitkan dari kode dan data nyata**, bukan ditulis
manual. Menjalankan ulang skrip pembangkit akan menghasilkan berkas yang sama dari data
yang sama, sehingga laporan tidak pernah memuat angka yang tidak pernah diukur.

## Berkas Keluaran

| Berkas | Isi |
|---|---|
| `Rekomendasi-Arsitektur-SIPERDATA.docx` | Dokumen arsitektur: 22 tabel, 21 gambar, 55 heading, 2,0 MB |
| `Rekomendasi-Arsitektur-SIPERDATA.pdf` | Versi PDF dari dokumen di atas: 46 halaman, 2,6 MB |
| `figures/` | 6 diagram & grafik (PNG, 220 dpi) |
| `screenshots/` | 26 tangkapan layar JPEG (2,6 MB): desktop 1440 px, tablet 768 px, mobile 390/320 px, dua tema, tiga keadaan layar tunggu, dan satu render tanpa JavaScript. JPEG dipakai karena PNG berukuran 9x lebih besar tanpa manfaat cetak |

## Skrip Pembangkit

| Skrip | Keluaran | Prasyarat |
|---|---|---|
| `prepare_assets.py` | `frontend/public/*.png` | Folder `logo/` berisi `logo.png` dan `tab_logo.png` |
| `build_figures.py` | `figures/*.png` | Model terlatih (`metrics.json`), venv proyek |
| `capture_screenshots.py` | `screenshots/*.png` (belum dioptimasi) | Backend :8010 **dan** frontend :3000 berjalan |
| `capture_theme_loading.py` | `screenshots/2*.png` (belum dioptimasi) | Frontend :3000 berjalan |
| `verify_loading_states.py` | `screenshots/25..27` + laporan lulus/gagal | Backend :8010 dan frontend :3000 berjalan |
| `optimize_screenshots.py` | PNG -> JPEG q88 pada lebar cetak (17,0 MB -> 2,6 MB) | — |
| `build_docx.py` | `Rekomendasi-Arsitektur-SIPERDATA.docx` | `figures/` dan `screenshots/` sudah ada |
| `build_notebook.py` | `backend/training/train_model.ipynb` (24 sel, 9 grafik) | venv proyek + `nbformat`/`nbconvert` |
| `expand_colloquial_data.py` | menambah `slang_variants` ke `faq_entries.json` | — (idempoten) |

Skrip dataset ada di `backend/training/`, bukan di sini, karena ikut masuk paket
`training`: `build_dataset.py` (bangun CSV), `augment.py` (teknik augmentasi),
`evaluate_synthetic.py` (model sintetis vs kurasi), `blend_synthetic.py`
(cari komposisi data latih terbaik).

## Skrip Pemeriksaan

| Skrip | Yang diperiksa |
|---|---|
| `audit_consult_width.py` | verifikasi panel Konsultasi mengisi lebar+tinggi layar, **dan** bahwa kolom tulis berada di dalam kartu, menempel tepi bawahnya, serta menutup penuh sel percakapan (kiri & kanan) — berlaku baik saat daftar topik tampil maupun tidak | server dev :3000 hidup |
| `uji_balik_consult_width.py` | uji balik audit di atas: menyuntikkan tiga cacat nyata (form selebar kartu, form menyempit, form dikeluarkan dari kartu) dan memastikan audit **menolak** ketiganya. Dijalankan manual saat kriteria audit diubah. | server dev :3000 hidup |
| `audit_sidebar_topik.py` | **penjaga penghapusan panel topik sisi kiri**: memastikan panel itu tidak muncul lagi di SEMUA lebar (termasuk bila seseorang mengembalikannya di satu breakpoint), tidak ada luapan mendatar, dan kolom baca tetap terpusat dengan batas 768 px. Katalog topik kini hanya lewat menu "Topik" di navigasi atas | server dev :3000 hidup |
| `audit_kerataan_warna.py` | dua metrik terpisah pada latar kartu: **rona** (R−B) harus 0–5 supaya tidak belang, **terang** menurun harus 4–16 supaya gradasi terlihat tanpa kusam, dan luminans tidak boleh turun di bawah warna dasar kartu. Median per baris + buang baris pencilan. Argumen `light`/`dark`. | server dev :3000 hidup |
| `audit_panjang_baris.py` | Panjang baris NYATA pada paragraf jawaban (karakter/baris diukur dari tinggi paragraf ÷ line-height), kolom terpusat, dan tidak ada luapan. Ambang atas 120 karakter — dipilih setelah mengukur lebar karakter per ukuran huruf, karena pita ideal 45-90 tidak bisa dicapai bersamaan dengan permintaan melebarkan panel | server dev :3000 hidup |
| `tangkap_hp.py` | Tangkapan layar panel Konsultasi pada 390x844 dan 360x740 dengan pertanyaan nyata, untuk bukti visual bahwa percakapan tidak sempit di ponsel | server dev :3000 hidup |
| `tangkap_lebar.py` | Tangkapan layar desktop 1440/1920 dengan jawaban panjang, plus persentase lebar kolom terhadap kartu — bukti visual bahwa ruang kosong kiri/kanan sudah dipangkas | server dev :3000 hidup |
| `audit_responsive.py` | Limpahan horizontal, target sentuh < 40 px, dan teks < 10 px pada 14 lebar perangkat (320–1440 px) |
| `verify_loading_states.py` | Tiga keadaan layar tunggu benar-benar muncul, lalu hilang saat jawaban tiba |
| `verify_no_js_render.py` | Halaman tetap berisi saat JavaScript dimatikan; menangkap elemen bertekst yang transparan |
| `verify_slang_api.py` | 15 kalimat ragam lisan/typo dikirim ke API hidup; melaporkan intent yang didapat beserta keyakinannya |
| `audit_nav_width.py` | Strip navigasi diukur pada 320/360/390/414/768 px: melaporkan berapa piksel isi melebihi wadah dan apakah menu terakhir terpotong |
| `audit_pdf_layout.py` | PDF hasil konversi: halaman kosong, tinta melewati margin (uji piksel 150 dpi), teks bertumpuk, judul menggantung, kesinambungan nomor tabel/gambar, angka basi |
| `eval_penjawaban.py` | Mutu penjawaban **dua arah** lewat API hidup: berapa persen pertanyaan sah benar-benar dijawab, dan berapa persen pertanyaan di luar wilayah layanan benar-benar ditolak. Tiga set: 18 pertanyaan sah, 12 pertanyaan luar, 12 kalimat panjang alami |

`eval_penjawaban.py` ada karena optimasi satu arah selalu berhasil dan selalu menyesatkan:
turunkan ambang keyakinan dan "pertanyaan sah dijawab" menjadi 100 %, tetapi "pertanyaan
luar ditolak" ikut runtuh — "cara daftar gojek" mulai dijawab sebagai urusan pengadilan.
Karena itu skrip ini mencetak ketiga angka sekaligus (sah / luar / panjang) sebagai
hitungan pasti **dan** persen, lalu gagal bila salah satu di bawah target 90 %. Keluarganya
juga mengunci 12 kalimat panjang alami, karena data latih rata-rata hanya 6,0 kata
sehingga kalimat panjang adalah titik terlemah sistem.

Skrip ini mengirim 42 pertanyaan berurutan, sedangkan server membatasi 30 permintaan/menit
(`FAQ_RATE_LIMIT_PER_MINUTE`). Karena itu ia **menghormati `Retry-After`** dan mengulang
permintaan yang tertolak 429. Sebelum perbaikan ini skrip selalu mati di tengah jalan pada
setelan produksi — dan mati sebagai galat tumpukan, bukan sebagai hasil ukur. `build_docx.py`
menjalankan skrip ini dan membaca angka "18 dari 18"-nya dari keluaran, sehingga paragraf
mutu penjawaban di dokumen tidak lagi berupa teks tetap.

`audit_responsive.py` mengembalikan kode keluar apa adanya dan mencetak "Semua lebar
bersih" hanya bila keempat belas lebar lolos. Skrip ini pernah menemukan halaman yang
dapat digeser menyamping 17 px pada lebar 320 px — penyebabnya kata
"dipertanggungjawabkan" pada judul yang tidak dapat dipatahkan.

`audit_nav_width.py` dan `audit_pdf_layout.py` menutup dua celah yang sebelumnya
tidak terperiksa. Yang pertama menemukan bahwa label menu "Tentang" terpotong
menjadi "Te" pada 320-414 px meskipun komentar di kode menyatakan kelima menu
selalu muat; perbaikannya adalah lambang persegi 32 px di layar sempit dan label
satu kata. Yang kedua menemukan bahwa uji bbox teks memberi positif palsu pada
teks rata kanan-kiri, sehingga pemeriksaan limpahan margin harus memakai piksel.

## Urutan Menjalankan

```bash
cd /Users/mvmho11/Documents/Halida

# 0. Aset logo (hanya bila logo diganti)
/Users/mvmho11/miniconda3/bin/python3 docs/prepare_assets.py

# 1. Diagram & grafik (membaca backend/artifacts/metrics.json)
.venv/bin/python docs/build_figures.py

# 2. Terminal A: backend      cd backend && ../.venv/bin/python -m uvicorn app.main:app --port 8010
#    Terminal B: frontend     cd frontend && npm run dev

# 3a. Tangkapan layar utama
/Users/mvmho11/miniconda3/bin/python3 docs/capture_screenshots.py

# 3b. Tangkapan layar tema (gelap/terang, mobile/tablet/desktop)
/Users/mvmho11/miniconda3/bin/python3 docs/capture_theme_loading.py

# 3c. Tangkapan + verifikasi tiga keadaan layar tunggu
/Users/mvmho11/miniconda3/bin/python3 docs/verify_loading_states.py

# 3d. Bukti halaman tetap berisi tanpa JavaScript
/Users/mvmho11/miniconda3/bin/python3 docs/verify_no_js_render.py

# 4. PNG -> JPEG q88 (17,0 MB -> 2,6 MB). Wajib dijalankan SEBELUM build_docx.py,
#    karena build_docx.py merujuk berkas .jpg
/Users/mvmho11/miniconda3/bin/python3 docs/optimize_screenshots.py

# 5. Dokumen .docx
.venv/bin/python docs/build_docx.py

# 6. PDF (memakai LibreOffice)
cd docs && /Applications/LibreOffice.app/Contents/MacOS/soffice --headless \
  --convert-to pdf --outdir . Rekomendasi-Arsitektur-SIPERDATA.docx

# 7. Audit tata letak PDF (wajib setelah konversi)
/Users/mvmho11/miniconda3/bin/python3 docs/audit_pdf_layout.py
```

## Isi Gambar

| Berkas | Keterangan | Sumber data |
|---|---|---|
| `figures/01-arsitektur-clean.png` | Empat lapisan + arah dependensi | Struktur kode |
| `figures/02-alur-request.png` | Alur satu permintaan end-to-end | `answer_faq.py` |
| `figures/03-benchmark-model.png` | Akurasi, macro-F1, CV empat kandidat | `metrics.json` |
| `figures/04-distribusi-dataset.png` | Jumlah kalimat per topik | `faq_entries.json` |
| `figures/05-confusion-matrix.png` | Confusion matrix, dihitung ulang dari model | Model nyata |
| `figures/06-pipeline-nlp.png` | Tahapan NLP + contoh kasus nyata | Kode + keluaran API |

## Catatan Penting bila Model Dilatih Ulang

1. Jalankan `python -m training.train_model` dari direktori `backend/`.
2. Jalankan `docs/build_figures.py` — grafik akan mengikuti metrik baru otomatis.
3. Jalankan `docs/build_docx.py` — seluruh tabel dan angka di dokumen ikut diperbarui.

Tidak ada angka yang perlu disunting manual di mana pun. Ini disengaja: dokumen skripsi
tidak boleh memuat angka yang berbeda dari hasil pengukuran terakhir.

## Lingkungan

Dua juru bahasa Python dipakai karena kebutuhannya berbeda:

- `.venv/bin/python` — scikit-learn, FastAPI, matplotlib, python-docx.
- `/Users/mvmho11/miniconda3/bin/python3` — Playwright dan PyMuPDF (tidak ada di venv).

Skrip tangkapan layar harus memakai yang kedua; skrip pembangkit dokumen memakai yang
pertama.
