"""Audit clean code & clean architecture — mengukur, tidak menebak.

Kenapa skrip, bukan daftar periksa manual
-----------------------------------------
"Apakah kode ini bersih" mudah dijawab dengan opini. Skrip ini menggantinya
dengan angka yang bisa diulang: panjang berkas, panjang fungsi, kedalaman
sarang, jumlah parameter, duplikasi blok, `any` di TypeScript, impor terlarang
antar-lapis, dan kode mati.

Ambang yang dipakai (dan dari mana asalnya)
-------------------------------------------
  berkas  <= 400 baris   — di atas ini biasanya ada >1 tanggung jawab.
  fungsi  <= 120 baris   — ambang proyek ini (tercatat di catatan kerja).
  sarang  <= 5           — >5 tingkat if/for hampir selalu bisa diratakan.
  param   <= 6           — >6 argumen berarti fungsinya memikul >1 tugas.
  duplikasi >= 12 baris  — blok sependek itu biasanya masih wajar.

Kegagalan dilaporkan sebagai daftar, bukan satu angka, supaya bisa ditindak.
"""

from __future__ import annotations

import ast
import hashlib
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

AKAR = Path(__file__).resolve().parent.parent
BACKEND = AKAR / "backend" / "app"
TES_BACKEND = AKAR / "backend" / "tests"
FRONTEND = AKAR / "frontend" / "src"

MAKS_BERKAS = 400
MAKS_FUNGSI = 120
MAKS_SARANG = 5
MAKS_PARAM = 6
MIN_DUPLIKASI = 12


@dataclass
class Temuan:
    """Satu ketidaksesuaian, dengan lokasi supaya bisa langsung dibuka."""

    jenis: str
    berkas: str
    baris: int
    pesan: str

    def __str__(self) -> str:
        return f"[{self.jenis}] {self.berkas}:{self.baris} — {self.pesan}"


@dataclass
class Laporan:
    ditemukan: list[Temuan] = field(default_factory=list)
    jumlah_python: int = 0
    jumlah_ts: int = 0
    baris_python: int = 0
    baris_ts: int = 0

    def tambah(self, jenis: str, berkas: Path, baris: int, pesan: str) -> None:
        self.ditemukan.append(Temuan(jenis, str(berkas.relative_to(AKAR)), baris, pesan))

    def per_jenis(self) -> dict[str, list[Temuan]]:
        hasil: dict[str, list[Temuan]] = defaultdict(list)
        for t in self.ditemukan:
            hasil[t.jenis].append(t)
        return dict(hasil)


# ---------------------------------------------------------------- Python ----


def _sarangkan(akar: ast.AST) -> int:
    """Kedalaman sarang pernyataan kendali (if/for/while/with/try).

    Dihitung dari simpul terluar ke dalam. `else` ikut dihitung karena ia juga
    menambah beban baca. Fungsi bersarang dihitung terpisah (bukan menambah
    sarang fungsi induk) — kalau tidak, satu helper kecil di dalam fungsi besar
    akan membuat induknya tampak lebih buruk dari kenyataannya.
    """
    jenis_kendali = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)
    terdalam = 0

    def jelajah(simpul: ast.AST, kedalaman: int) -> None:
        nonlocal terdalam
        for anak in ast.iter_child_nodes(simpul):
            if isinstance(anak, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                continue
            if isinstance(anak, jenis_kendali):
                terdalam = max(terdalam, kedalaman + 1)
                jelajah(anak, kedalaman + 1)
            else:
                jelajah(anak, kedalaman)

    jelajah(akar, 0)
    return terdalam


def audit_python(laporan: Laporan) -> None:
    for berkas in sorted(BACKEND.rglob("*.py")):
        sumber = berkas.read_text(encoding="utf-8")
        baris_berkas = sumber.count("\n") + 1
        laporan.jumlah_python += 1
        laporan.baris_python += baris_berkas

        if baris_berkas > MAKS_BERKAS:
            laporan.tambah(
                "berkas-panjang", berkas, 1, f"{baris_berkas} baris (batas {MAKS_BERKAS})"
            )

        try:
            pohon = ast.parse(sumber)
        except SyntaxError as galat:  # pragma: no cover - penjaga
            laporan.tambah("sintaks", berkas, galat.lineno or 1, str(galat.msg))
            continue

        for simpul in ast.walk(pohon):
            if not isinstance(simpul, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            panjang = (simpul.end_lineno or simpul.lineno) - simpul.lineno + 1
            if panjang > MAKS_FUNGSI:
                laporan.tambah(
                    "fungsi-panjang",
                    berkas,
                    simpul.lineno,
                    f"{simpul.name}() {panjang} baris (batas {MAKS_FUNGSI})",
                )
            # Yang dihitung hanya parameter WAJIB (tanpa nilai bawaan) ditambah
            # parameter posisional. Parameter keyword-only yang punya nilai
            # bawaan tidak dihitung: `def sekarang(alasan, pertanyaan, *,
            # intent=None, topik=None, ...)` mudah dibaca justru KARENA setiap
            # argumen tambahan bernama dan opsional. Menghitungnya sebagai
            # pelanggaran akan memaksa penulis membungkusnya jadi objek khusus,
            # yang untuk dua-tiga bidang malah menambah lapisan tanpa manfaat.
            wajib = [
                arg
                for arg in simpul.args.args
                if arg.arg not in {"self", "cls"} and arg not in simpul.args.defaults
            ]
            # `args.defaults` sejajar dengan EKOR `args.args`, jadi perbandingan
            # di atas hanya benar bila dihitung dari belakang.
            jumlah_default = len(simpul.args.defaults)
            batas_default = len(simpul.args.args) - jumlah_default
            wajib = [
                arg
                for i, arg in enumerate(simpul.args.args)
                if arg.arg not in {"self", "cls"} and i < batas_default
            ]
            jumlah_wajib = len(wajib) + sum(
                1
                for arg, bawaan in zip(simpul.args.kwonlyargs, simpul.args.kw_defaults)
                if bawaan is None and arg.arg not in {"self", "cls"}
            )
            if jumlah_wajib > MAKS_PARAM and simpul.name != "__init__":
                laporan.tambah(
                    "param-banyak",
                    berkas,
                    simpul.lineno,
                    f"{simpul.name}() punya {jumlah_wajib} parameter wajib "
                    f"(batas {MAKS_PARAM})",
                )
            sarang = _sarangkan(simpul)
            if sarang > MAKS_SARANG:
                laporan.tambah(
                    "sarang-dalam",
                    berkas,
                    simpul.lineno,
                    f"{simpul.name}() bersarang {sarang} tingkat (batas {MAKS_SARANG})",
                )


# ------------------------------------------------- clean architecture ----


def audit_arah_impor(laporan: Laporan) -> None:
    """Domain tidak boleh tahu infrastruktur. Application tidak boleh tahu HTTP.

    Aturan ini yang membuat lapisan bisa diuji tanpa jaringan dan tanpa berkas.
    Kalau dilanggar sekali saja, ketergantungannya menyebar dan tes cepat
    berubah menjadi tes integrasi.
    """
    aturan = {
        "domain": ("infrastructure", "interface", "fastapi", "sqlalchemy", "starlette"),
        "application": ("infrastructure", "interface", "fastapi", "starlette"),
    }
    for berkas in sorted(BACKEND.rglob("*.py")):
        relatif = berkas.relative_to(BACKEND)
        if not relatif.parts:
            continue
        lapisan = relatif.parts[0]
        terlarang = aturan.get(lapisan)
        if not terlarang:
            continue
        isi = berkas.read_text(encoding="utf-8")
        for nomor, teks in enumerate(isi.splitlines(), 1):
            if not re.match(r"\s*(from|import)\s", teks):
                continue
            for kata in terlarang:
                if kata in teks:
                    laporan.tambah(
                        "impor-terlarang",
                        berkas,
                        nomor,
                        f"lapisan '{lapisan}' mengimpor '{kata}'",
                    )


# ------------------------------------------------------------ TypeScript ----


_POLA_FUNGSI_TS = re.compile(
    r"^(?:export\s+)?(?:async\s+)?function\s+(\w+)|"
    r"^(?:export\s+)?const\s+(\w+)\s*=\s*(?:async\s*)?\(",
    re.MULTILINE,
)


def _ukur_fungsi_ts(baris: list[str]) -> list[tuple[str, int, int]]:
    """Perkirakan batas fungsi TS dengan mencocokkan kurawal.

    Bukan parser sungguhan — cukup untuk menandai fungsi yang jelas kepanjangan.
    Kekurangannya: satu baris berisi `{` dan `}` sekaligus (objek satu baris)
    bisa membuat hitungan meleset. Karena itu ambangnya longgar (120 baris),
    sehingga galat kecil tidak menghasilkan temuan palsu.
    """
    hasil: list[tuple[str, int, int]] = []
    for cocok in _POLA_FUNGSI_TS.finditer("\n".join(baris)):
        nama = cocok.group(1) or cocok.group(2)
        awal = "\n".join(baris)[: cocok.start()].count("\n")
        kedalaman = 0
        mulai = None
        akhir = awal
        for i in range(awal, len(baris)):
            for karakter in baris[i]:
                if karakter == "{":
                    kedalaman += 1
                    if mulai is None:
                        mulai = i
                elif karakter == "}":
                    kedalaman -= 1
                    if kedalaman == 0 and mulai is not None:
                        akhir = i
                        break
            if kedalaman == 0 and mulai is not None:
                break
        if mulai is not None:
            hasil.append((nama, awal + 1, akhir - awal + 1))
    return hasil


def audit_ts(laporan: Laporan) -> None:
    for berkas in sorted(FRONTEND.rglob("*.ts*")):
        if berkas.name.endswith(".d.ts"):
            continue
        sumber = berkas.read_text(encoding="utf-8")
        baris = sumber.splitlines()
        laporan.jumlah_ts += 1
        laporan.baris_ts += len(baris)

        if len(baris) > MAKS_BERKAS:
            laporan.tambah(
                "berkas-panjang", berkas, 1, f"{len(baris)} baris (batas {MAKS_BERKAS})"
            )

        for nama, awal, panjang in _ukur_fungsi_ts(baris):
            if panjang > MAKS_FUNGSI:
                laporan.tambah(
                    "fungsi-panjang",
                    berkas,
                    awal,
                    f"{nama}() ~{panjang} baris (batas {MAKS_FUNGSI})",
                )

        # `any` melemahkan pemeriksaan tipe yang justru alasan proyek memakai TS.
        for nomor, teks in enumerate(baris, 1):
            if re.search(r":\s*any\b|<any>|as any\b", teks):
                laporan.tambah("tipe-any", berkas, nomor, teks.strip()[:90])


# ------------------------------------------------------------- duplikasi ----


def _sidik(teks: str) -> str:
    """Sidik blok: buang spasi & komentar, sisakan token saja."""
    teks = re.sub(r"//.*$|#.*$", "", teks)
    teks = re.sub(r"/\*.*?\*/", "", teks, flags=re.DOTALL)
    return hashlib.sha1(re.sub(r"\s+", " ", teks).strip().encode()).hexdigest()


def _panjang_bermakna(teks: str) -> int:
    """Jumlah karakter SETELAH komentar dibuang.

    Penting: memeriksa panjang sebelum membuang komentar membuat blok yang
    seluruhnya komentar (mis. kepala berkas berisi penjelasan) lolos ambang,
    lalu sidiknya menjadi kosong untuk SEMUA blok seperti itu — dan setiap
    kepala berkas akan dilaporkan sebagai "duplikasi". Itu tuduhan palsu, dan
    tuduhan palsu membuat seluruh laporan audit tidak dipercaya.
    """
    tanpa = re.sub(r"//.*$|#.*$", "", teks, flags=re.MULTILINE)
    tanpa = re.sub(r"/\*.*?\*/", "", tanpa, flags=re.DOTALL)
    return len(re.sub(r"\s+", " ", tanpa).strip())


def audit_duplikasi(laporan: Laporan) -> None:
    """Cari blok identik >= MIN_DUPLIKASI baris di antara berkas berbeda.

    Duplikasi dihitung per berkas, bukan per proyek, dan hanya dilaporkan bila
    muncul di DUA berkas atau lebih — salinan di dalam satu berkas biasanya
    memang bagian dari satu algoritma.
    """
    peta: dict[str, list[tuple[Path, int]]] = defaultdict(list)
    berkas_terpindai = [
        *(BACKEND.rglob("*.py")),
        *(FRONTEND.rglob("*.ts")),
        *(FRONTEND.rglob("*.tsx")),
    ]
    for berkas in sorted(berkas_terpindai):
        baris = berkas.read_text(encoding="utf-8").splitlines()
        for i in range(len(baris) - MIN_DUPLIKASI + 1):
            blok = "\n".join(baris[i : i + MIN_DUPLIKASI])
            if _panjang_bermakna(blok) < 200:
                continue
            peta[_sidik(blok)].append((berkas, i + 1))

    dilaporkan: set[str] = set()
    for sidik, lokasi in peta.items():
        berkas_unik = {b for b, _ in lokasi}
        if len(berkas_unik) < 2 or sidik in dilaporkan:
            continue
        dilaporkan.add(sidik)
        pertama_berkas, pertama_baris = lokasi[0]
        lain = ", ".join(sorted({str(b.relative_to(AKAR)) for b, _ in lokasi[1:3]}))
        laporan.tambah(
            "duplikasi",
            pertama_berkas,
            pertama_baris,
            f"{MIN_DUPLIKASI} baris identik juga ada di: {lain}",
        )


# --------------------------------------------------------------- kode mati ----


def audit_kode_mati(laporan: Laporan) -> None:
    """Komponen/berkas frontend yang tidak diimpor siapa pun.

    Hanya untuk frontend: impor di sana eksplisit, jadi "tidak pernah diimpor"
    adalah bukti kuat. Di Python, dekorator/router membuat pemeriksaan ini
    rawan positif palsu, jadi sengaja tidak dilakukan.
    """
    semua_ts = [p for p in FRONTEND.rglob("*.ts*") if not p.name.endswith(".d.ts")]
    isi_semua = "\n".join(p.read_text(encoding="utf-8") for p in semua_ts)

    for berkas in sorted(semua_ts):
        if berkas.name in {"main.tsx", "layout.tsx", "page.tsx", "globals.css"}:
            continue
        batang = berkas.stem
        # Cari rujukan ke nama berkas (tanpa ekstensi) di berkas LAIN.
        pola = re.compile(rf"""["'./]{re.escape(batang)}["']""")
        dirujuk = any(
            pola.search(p.read_text(encoding="utf-8"))
            for p in semua_ts
            if p != berkas
        )
        if not dirujuk and batang not in isi_semua.replace(berkas.read_text(encoding="utf-8"), ""):
            laporan.tambah("kode-mati", berkas, 1, f"'{batang}' tidak diimpor berkas lain")


# ------------------------------------------------------------------ cetak ----


def cetak(laporan: Laporan) -> int:
    print("=" * 74)
    print("AUDIT CLEAN CODE & CLEAN ARCHITECTURE")
    print("=" * 74)
    print(f"Python : {laporan.jumlah_python} berkas, {laporan.baris_python:,} baris")
    print(f"TS/TSX : {laporan.jumlah_ts} berkas, {laporan.baris_ts:,} baris")
    print()

    kelompok = laporan.per_jenis()
    urutan = [
        "impor-terlarang",
        "berkas-panjang",
        "fungsi-panjang",
        "sarang-dalam",
        "param-banyak",
        "duplikasi",
        "tipe-any",
        "kode-mati",
        "sintaks",
    ]
    if not kelompok:
        print("Tidak ada temuan.")
    for jenis in urutan:
        temuan = kelompok.get(jenis, [])
        if not temuan:
            continue
        print(f"— {jenis.upper()} ({len(temuan)}) —")
        for t in temuan[:20]:
            print(f"   {t.berkas}:{t.baris}  {t.pesan}")
        if len(temuan) > 20:
            print(f"   … dan {len(temuan) - 20} lainnya")
        print()

    sisa = {k: v for k, v in kelompok.items() if k not in urutan}
    for jenis, temuan in sisa.items():
        print(f"— {jenis.upper()} ({len(temuan)}) —")
        for t in temuan[:10]:
            print(f"   {t.berkas}:{t.baris}  {t.pesan}")
        print()

    print("=" * 74)
    print(f"TOTAL TEMUAN: {len(laporan.ditemukan)}")
    print("=" * 74)
    return 1 if laporan.ditemukan else 0


def main() -> int:
    laporan = Laporan()
    audit_arah_impor(laporan)
    audit_python(laporan)
    audit_ts(laporan)
    audit_duplikasi(laporan)
    audit_kode_mati(laporan)
    return cetak(laporan)


if __name__ == "__main__":
    sys.exit(main())
