# Dataset Klasifikasi Intent SIPERDATA

## Isi

| Berkas | Ukuran | Keterangan |
|---|---|---|
| `faq_synthetic.csv` | 119.985 baris | Dataset siap latih |
| `faq_synthetic_manifest.json` | — | Statistik + cara pembangkitan |
| `faq_entries.json` | 495 kalimat | **Sumber kebenaran** — basis FAQ terkurasi |
| `holdout_probe.json` | 108 kalimat | Set uji eksternal, tidak pernah dipakai melatih |

Berkas CSV **bukan** pengganti `faq_entries.json`. Dataset hanya untuk melatih
pengenalan intent; seluruh jawaban tetap diambil dari basis terkurasi.

## Kolom CSV

| Kolom | Isi |
|---|---|
| `text` | Kalimat hasil augmentasi |
| `intent` | Label topik (19 kelas) |
| `group_id` | Hash 12 karakter dari (intent, teks seed **mentah**) |
| `split` | `train` / `val` / `test` |
| `faq_id` | Entri asal, mis. `faq-001` |
| `seed_kind` | `kanonik` / `varian` / `slang` |
| `augment_level` | 1 ringan, 2 sedang, 3 berat |
| `techniques` | Teknik yang diterapkan, mis. `sapaan+typo+partikel` |

## Sebaran

- 19 intent, **tepat 6.315 baris per intent** (seimbang sempurna)
- train 100.186 · val 8.654 · test 11.145
- 493 dari 495 kalimat seed terpakai
- 16,0 MB

## Cara membangun ulang

```bash
cd backend
../.venv/bin/python -m training.build_dataset            # 120.000 baris
../.venv/bin/python -m training.build_dataset --rows 200000
```

Deterministik: seed acak 42, jadi keluaran sama persis setiap kali dijalankan.

## Mengapa augmentasi permukaan, bukan generasi model bahasa

Yang diubah **hanya permukaan** kalimat: ejaan, singkatan, partikel, sapaan,
tanda baca, dan pembuangan kata sambung. Maksud kalimat tidak pernah berubah.

Karena maksud tetap, label intent tetap sahih. Ini tidak berlaku untuk kalimat
yang dihasilkan model bahasa: kalimat baru bisa memuat klaim hukum yang tidak
pernah diverifikasi siapa pun, dan labelnya hanya sekuat tebakan model itu.

Contoh (label sama, `biaya_perkara`):

| Tingkat | Kalimat |
|---|---|
| seed | Berapa panjar biaya perkara yang harus saya bayar? |
| 1 | brp biaya perkara di pengadilan deh terima kasih?? |
| 2 | halo, brp biaya perkara di pengadilan sih |
| 3 | pagi min, brp biaya perkara di pngadilan tq |

## Anti-kebocoran

Pemisahan latih/val/test memakai **`group_id`**, bukan nomor baris. Semua variasi
dari satu kalimat seed berada di split yang sama. Tanpa ini, variasi dari kalimat
yang sama bisa muncul di latih dan uji sekaligus, dan akurasi akan menggelembung
palsu.

Diverifikasi: **0 grup muncul di lebih dari satu split.**

## Temuan penting — jumlah baris bukan segalanya

Dataset ini sudah diuji benar-benar dipakai melatih, bukan hanya dibangkitkan:

| Resep latih | Validasi sintetis | Probe wajar | Probe keras |
|---|---|---|---|
| 315 kalimat kurasi saja | 0,8241 | 0,9630 | 0,8704 |
| + 10.000 sintetis (level ≤ 2) | 0,7913 | 0,9444 | **0,9444** |
| + 30.000 sintetis (level ≤ 2) | 0,7649 | 0,9444 | **0,9444** |
| + 60.000 sintetis (level ≤ 3) | 0,7584 | 0,9444 | **0,9444** |

Yang perlu dibaca dari tabel ini:

- Dataset besar **menaikkan probe keras dari 0,8704 ke 0,9444** (+7,4 poin).
  Probe keras berisi kalimat pendek penuh singkatan dan typo — justru bentuk
  pertanyaan yang paling sering diketik masyarakat.
- Tetapi **validasi sintetis turun** dari 0,8241 ke 0,7584. Kebisingan berat
  menggeser batas keputusan, sehingga kalimat yang mirip data latih justru
  sedikit lebih sering salah.
- Karena itu **lebih banyak baris tidak otomatis lebih baik**. Rekomendasi:
  campur 10.000–30.000 baris level ≤ 2 dengan kalimat kurasi, jangan pakai
  60.000+ baris level 3 sebagai satu-satunya sumber latih.

Laporan lengkap: `artifacts/blend_report.json` dan
`artifacts/synthetic_training_report.json`.

## Batas kejujuran

- Dataset ini **tidak menambah pengetahuan baru**. Ia hanya membuat model lebih
  tahan terhadap cara penulisan, bukan terhadap topik yang belum ada.
- Kalimat dengan maksud di luar 19 topik tetap tidak akan dikenali, berapa pun
  jumlah barisnya.
- Angka validasi di tabel berasal dari kalimat sintetis, bukan dari pertanyaan
  masyarakat sungguhan. Belum ada uji lapangan.
