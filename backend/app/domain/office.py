"""Domain layer — kantor fisik dan pengalihan saat pertanyaan belum terpetakan.

Masalah yang dijawab modul ini
------------------------------
Sampai sekarang, pertanyaan yang tidak dapat dipetakan hanya dijawab dengan
"maaf, belum bisa" lalu tiga saran topik. Untuk sebagian warga itu jalan buntu:
mereka membaca daftar topik, tidak menemukan yang cocok, lalu menutup halaman.

Padahal ada kanal yang selalu tersedia dan tidak pernah salah: datang ke kantor
pengadilan. Petugas kepaniteraan dapat menjawab pertanyaan yang tidak ada di
basis pengetahuan mana pun. Mengarahkan ke sana bukan pengakuan kalah — itu
jawaban yang benar untuk pertanyaan yang di luar cakupan.

Kenapa URL peta dan tautan telepon dibangun di domain
-----------------------------------------------------
Bila antarmuka yang menyusun URL `google.com/maps/dir/?api=1&destination=...`,
maka setiap klien baru (web, Android, WhatsApp bot) harus menyusunnya ulang, dan
salah satu pasti akan menyusunnya berbeda. Format tautan adalah aturan, dan
aturan tinggal di domain. Modul ini tetap murni: hanya standard library, tanpa
jaringan, tanpa berkas.

Kenapa koordinat memakai titik bangunan, bukan titik kamera
------------------------------------------------------------
EXIF foto kantor mencatat titik kamera (1°16'32,3"S 116°51'55,31"E). Titik itu
berada di dalam batas gedung menurut OpenStreetMap, tetapi bisa saja di halaman
parkir atau di seberang jalan. Untuk tujuan navigasi, titik tengah bangunan
(-1,2757793; 116,8653521) lebih tepat: pengemudi diarahkan ke pintu, bukan ke
tempat pemotret berdiri.
"""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote


@dataclass(frozen=True, slots=True)
class Kantor:
    """Satu kantor pengadilan yang dapat ditunjukkan kepada warga.

    Kolom opsional dibiarkan `None` bila belum ada sumber tertulis. Antarmuka
    wajib menyembunyikan yang `None`, bukan menebaknya: jam layanan atau nomor
    telepon yang salah lebih merugikan daripada tidak ditampilkan, karena warga
    akan datang atau menelepon berdasarkan angka itu.
    """

    id: str
    nama: str
    jenis: str
    alamat: str
    alamat_singkat: str
    kota: str
    provinsi: str
    lintang: float
    bujur: float
    foto: str | None = None
    foto_alt: str | None = None
    kode_pos: str | None = None
    jam_layanan: str | None = None
    telepon: str | None = None
    catatan_jam: str | None = None
    catatan_kunjungan: str | None = None

    def __post_init__(self) -> None:
        if not self.id or not self.nama or not self.alamat:
            raise ValueError("Kantor wajib punya id, nama, dan alamat")
        if not -90.0 <= self.lintang <= 90.0:
            raise ValueError(f"Lintang {self.lintang} di luar rentang -90..90")
        if not -180.0 <= self.bujur <= 180.0:
            raise ValueError(f"Bujur {self.bujur} di luar rentang -180..180")

    @property
    def koordinat(self) -> str:
        """Koordinat dalam bentuk yang dikenali Google Maps: 'lat,lon'."""
        return f"{self.lintang:.7f},{self.bujur:.7f}"

    @property
    def tautan_rute(self) -> str:
        """Tautan rute perjalanan Google Maps, langsung ke titik bangunan.

        Memakai `dir_action=navigate` supaya di ponsel langsung membuka mode
        navigasi, bukan sekadar menampilkan pin. `travelmode=driving` dipilih
        karena warga yang datang membawa berkas umumnya berkendara; Google tetap
        menawarkan moda lain di dalam aplikasi bila pengguna ingin berjalan kaki.
        """
        return (
            "https://www.google.com/maps/dir/?api=1"
            f"&destination={quote(self.koordinat)}"
            "&travelmode=driving&dir_action=navigate"
        )

    @property
    def tautan_peta(self) -> str:
        """Tautan membuka lokasi pada peta, tanpa rute."""
        return f"https://www.google.com/maps/search/?api=1&query={quote(self.koordinat)}"

    @property
    def tautan_telepon(self) -> str | None:
        """Tautan `tel:` — None bila nomor belum terverifikasi."""
        if not self.telepon:
            return None
        angka = "".join(ch for ch in self.telepon if ch.isdigit() or ch == "+")
        return f"tel:{angka}" if angka else None


@dataclass(frozen=True, slots=True)
class ArahanKantor:
    """Alasan pengalihan ke kantor, bukan sekadar penolakan.

    `alasan` dipakai antarmuka untuk memilih kalimat pembuka yang tepat:
      * "di luar wilayah"   — pertanyaannya memang bukan urusan pengadilan;
      * "topik belum ada"   — urusannya pengadilan, tetapi basis pengetahuan
                              belum memuatnya;
      * "diminta langsung"  — warga sendiri yang menanyakan lokasi/jam layanan.
    """

    kantor: Kantor
    alasan: str
    pesan: str

    def __post_init__(self) -> None:
        if not self.pesan.strip():
            raise ValueError("ArahanKantor wajib punya pesan")
