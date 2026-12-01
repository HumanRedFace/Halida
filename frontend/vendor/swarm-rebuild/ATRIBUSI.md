# Swarm Rebuild — kode pihak ketiga

Berkas `swarm.js` di folder ini **bukan karya proyek ini**. Berkas itu disalin
apa adanya dari repositori publik:

- Sumber   : https://github.com/DhvanilPatel/swarm-cursors
- Berkas    : `swarm-rebuild/swarm.js`
- Versi     : 1.2.0
- Penulis   : Dhvanil Patel

Proyek itu sendiri menyebut dirinya sebagai penghormatan kepada **Swarm** karya
**Joel Califa** (https://califa.github.io/swarm-site/), dan menyatakan bahwa
sebagian besar mesin animasinya — set kursor, fisika kawanan, koreografi
pembangunan (kotak, pengetikan, penggaris, duplikat) — diadaptasi langsung dari
situs tersebut.

## Status lisensi — baca sebelum memakai di produksi

Repositori sumber **tidak memiliki berkas lisensi**, dan bagian License di
README-nya menyatakan:

> "None yet. The original Swarm site is published without a license and this
> project adapts parts of it, so please don't reuse this code without checking
> with Joel Califa as well."

Artinya kode ini **tidak memberi izin pakai ulang secara eksplisit**. Memakainya
di lingkungan lokal, untuk belajar, atau sebagai demo internal masih wajar.
Menerapkannya pada situs resmi instansi pemerintah — apalagi tanpa atribusi dan
tanpa izin tertulis — adalah risiko hukum yang nyata.

Sebelum dipakai di produksi, salah satu dari ini harus dilakukan:

1. Minta izin tertulis kepada Dhvanil Patel dan Joel Califa, lalu cantumkan
   atribusi di halaman; atau
2. Ganti dengan implementasi sendiri yang tidak menyalin kode mereka.

Berkas ini disimpan sebagai rujukan agar keputusan di atas bisa diambil dengan
penuh informasi, bukan untuk menyatakan bahwa pemakaiannya sudah sah.

## Perbedaan dengan pemakaian aslinya

Di repo asal, `swarm.js` disuntikkan oleh `background.js` sebagai ekstensi
Chrome, setelah satu tangkapan layar khusus elemen media diambil. Di sini berkas
itu dimuat langsung sebagai skrip halaman. Konsekuensinya:

- Tangkapan layar media (kanvas WebGL, video yang sedang diputar, iframe lintas
  asal) tidak tersedia, sehingga elemen seperti itu akan tampil sebagai
  placeholder. Halaman SIPERDATA tidak memuat elemen tersebut di layar pertama.
- Tidak ada `chrome.runtime`, sehingga pesan `swarm:unhide` tidak terkirim.
  Skrip sudah menjaga ini dengan `typeof chrome !== "undefined"`, jadi tidak
  menimbulkan kesalahan.

Isi `swarm.js` sendiri **tidak diubah satu baris pun** (md5 dicatat saat
penyalinan) agar perilakunya tetap sama dengan yang diuji di repo asal.
