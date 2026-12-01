"""Augmentasi permukaan kalimat FAQ menjadi dataset klasifikasi intent.

Kenapa augmentasi, bukan generasi dengan model bahasa?
  Seluruh 18 jawaban pada basis pengetahuan adalah hasil kurasi manual dengan
  rujukan peraturan. Menghasilkan kalimat baru memakai model bahasa berisiko
  menyisipkan klaim hukum yang tidak pernah diverifikasi siapa pun. Augmentasi
  di sini HANYA mengubah permukaan kalimat kurasi — ejaan, singkatan, partikel,
  tanda baca, pembuangan kata — dan tidak pernah mengubah maksudnya. Karena
  maksud tetap, label intent tetap sahih.

Semua fungsi bersifat murni terhadap `random.Random` yang diberikan, sehingga
dataset dapat dibangun ulang persis sama dari seed yang sama.
"""

from __future__ import annotations

import random
import re

# --- Konstanta -------------------------------------------------------------
# Angka-angka ini adalah derajat kebisingan, bukan nilai ajaib: nilainya dipilih
# agar kalimat hasil augmentasi masih dapat dibaca manusia. Pada TYPO_RATE_HEAVY
# hampir separuh kata mengandung salah ketik — sengaja, untuk melatih ketahanan.

TYPO_RATE_LIGHT = 0.10
TYPO_RATE_MEDIUM = 0.22
TYPO_RATE_HEAVY = 0.38
ABBREV_RATE_MEDIUM = 0.45
DROP_RATE_HEAVY = 0.30
PARTICLE_CHANCE = 0.35
CASE_CHANCE = 0.30
GREETING_CHANCE = 0.22
FILLER_CHANCE = 0.12
CLOSING_CHANCE = 0.10

MIN_TYPO_LENGTH = 4  # kata lebih pendek dari ini terlalu rawan jadi kata lain

PARTICLES: tuple[str, ...] = ("dong", "sih", "ya", "nih", "deh", "kok", "kan")

# Sapaan dan kata pengantar yang sangat lazim di chat masyarakat. Menambahkannya
# TIDAK mengubah intent: "halo min, syarat gugatan apa?" tetap bertanya soal
# syarat gugatan. Inilah sebabnya perluasan ini tetap sahih sebagai data latih.
GREETINGS: tuple[str, ...] = (
    "halo", "hallo", "hai", "hi", "min", "admin", "permisi", "selamat siang",
    "selamat pagi", "selamat malam", "assalamualaikum", "pagi", "siang", "malam",
    "pak", "bu", "kak", "gan", "bang", "mas", "mba",
)

CLOSINGS: tuple[str, ...] = (
    "terima kasih", "makasih", "mohon dijawab", "mohon pencerahannya",
    "tolong bantu", "thanks", "tq", "mksh", "ditunggu jawabannya",
)

# Kata pengisi yang tidak membawa maksud topik.
FILLERS: tuple[str, ...] = (
    "mau tanya", "mau nanya", "numut", "nanya", "saya mau tanya",
    "aku mau nanya", "izin bertanya", "mau konsultasi",
)

MAX_TYPOS_HEAVY = 3

# Kata yang aman dibuang tanpa mengubah maksud pertanyaan.
DROPPABLE = frozenset(
    {"yang", "untuk", "itu", "adalah", "akan", "saja", "juga", "sudah", "dengan"}
)

# Bentuk baku -> bentuk percakapan. Hanya arah ini yang dipakai: mengubah
# singkatan menjadi baku adalah tugas normalizer, bukan tugas augmentasi.
ABBREVIATIONS: dict[str, str] = {
    "saya": "sya",
    "bagaimana": "gmn",
    "gimana": "gmn",
    "berapa": "brp",
    "tidak": "ga",
    "kamu": "kmu",
    "kalau": "klo",
    "sudah": "udh",
    "belum": "blm",
    "dengan": "dgn",
    "untuk": "utk",
    "yang": "yg",
    "saja": "aja",
    "perceraian": "cerai",
    "mengajukan": "ngajuin",
    "uang": "duit",
}

# Tetangga tombol pada papan QWERTY. Dipakai untuk meniru salah tekan yang
# benar-benar terjadi saat mengetik di ponsel, bukan salah ketik acak.
KEYBOARD_NEIGHBORS: dict[str, str] = {
    "q": "wa", "w": "qes", "e": "wrd", "r": "etf", "t": "ryg",
    "y": "tuh", "u": "yij", "i": "uok", "o": "ipl", "p": "ol",
    "a": "qsz", "s": "awdx", "d": "sefc", "f": "drgv", "g": "fthb",
    "h": "gyjn", "j": "hukm", "k": "jil", "l": "kop",
    "z": "asx", "x": "zsdc", "c": "xdfv", "v": "cfgb", "b": "vghn",
    "n": "bhjm", "m": "njk",
}

_WORD = re.compile(r"[A-Za-z]+")


def _clean(text: str) -> str:
    """Rapatkan spasi berlebih tanpa menyentuh isi kata."""
    return " ".join(text.split())


def _typo(word: str, rng: random.Random) -> str:
    """Rusak satu kata dengan satu operasi salah ketik."""
    if len(word) < MIN_TYPO_LENGTH or not word.isalpha():
        return word

    operation = rng.choice(("hapus", "tukar", "ganda", "tetangga"))
    index = rng.randrange(len(word) - 1)

    if operation == "hapus":
        return word[:index] + word[index + 1:]
    if operation == "tukar":
        return word[:index] + word[index + 1] + word[index] + word[index + 2:]
    if operation == "ganda":
        return word[:index] + word[index] + word[index:]

    neighbors = KEYBOARD_NEIGHBORS.get(word[index].lower())
    if not neighbors:
        return word
    return word[:index] + rng.choice(neighbors) + word[index + 1:]


def _typo_multi(word: str, rng: random.Random, count: int) -> str:
    """Rusak satu kata dengan beberapa operasi berlapis.

    Di chat nyata, satu kata sering memuat lebih dari satu salah ketik
    ("pengadlian" dari "pengadilan" adalah tukar + hapus). Versi berlapis ini
    menambah keragaman yang tidak bisa dicapai dengan satu operasi saja.
    """
    hasil = word
    for _ in range(count):
        hasil = _typo(hasil, rng)
    return hasil


def inject_typos(text: str, rng: random.Random, rate: float, layered: int = 1) -> str:
    """Terapkan salah ketik pada sebagian kata, sesuai `rate`.

    `layered` menentukan berapa operasi ditumpuk pada satu kata. Nilai 1 berarti
    perilaku biasa; nilai lebih tinggi dipakai pada level kebisingan berat.
    """
    if layered <= 1:
        return " ".join(
            _typo(word, rng) if rng.random() < rate else word for word in text.split()
        )
    return " ".join(
        _typo_multi(word, rng, rng.randint(1, layered)) if rng.random() < rate else word
        for word in text.split()
    )


def add_greeting(text: str, rng: random.Random) -> str:
    """Tambahkan sapaan di depan — pola pembuka chat yang paling umum."""
    greeting = rng.choice(GREETINGS)
    separator = rng.choice((", ", " ", ", ", " "))
    return f"{greeting}{separator}{text}"


def add_filler(text: str, rng: random.Random) -> str:
    """Tambahkan kata pengisi sebelum pertanyaan inti."""
    filler = rng.choice(FILLERS)
    return f"{filler} {text}"


def add_closing(text: str, rng: random.Random) -> str:
    """Tambahkan penutup sopan di belakang pertanyaan."""
    closing = rng.choice(CLOSINGS)
    return f"{text.rstrip('?.!')} {closing}"


def abbreviate(text: str, rng: random.Random, rate: float) -> str:
    """Ganti sebagian kata baku menjadi bentuk percakapan."""

    def replace(match: re.Match[str]) -> str:
        word = match.group(0)
        target = ABBREVIATIONS.get(word.lower())
        if target is None or rng.random() >= rate:
            return word
        return target

    return _WORD.sub(replace, text)


def add_particle(text: str, rng: random.Random) -> str:
    """Sisipkan partikel percakapan di awal kalimat atau di ujungnya."""
    words = text.split()
    if not words:
        return text
    particle = rng.choice(PARTICLES)
    if rng.random() < 0.5:
        position = rng.randint(1, min(2, len(words)))
        words.insert(position, particle)
        return " ".join(words)
    return f"{text.rstrip('?.!')} {particle}"


def drop_words(text: str, rng: random.Random, rate: float) -> str:
    """Buang kata yang tidak mengubah maksud — meniru kalimat yang diringkas."""
    kept = [
        word
        for word in text.split()
        if not (word.lower().strip(",.?!") in DROPPABLE and rng.random() < rate)
    ]
    return " ".join(kept) if kept else text


def tweak_case(text: str, rng: random.Random) -> str:
    """Ubah kapitalisasi dan tanda baca akhir seperti orang mengetik cepat."""
    if rng.random() < 0.55:
        text = text.lower()
    if rng.random() < 0.4:
        text = text.rstrip("?.! ") + rng.choice(("", "?", "??", " !", "..."))
    return text


def augment(text: str, rng: random.Random, level: int) -> tuple[str, str]:
    """Hasilkan satu variasi permukaan dari `text`.

    `level` 1..3 menentukan seberapa agresif kebisingan yang diterapkan. Nilai
    kembali kedua adalah nama teknik yang dipakai, dipakai sebagai kolom
    provenance sehingga tiap baris dataset dapat ditelusuri asal-usulnya.
    """
    if level not in (1, 2, 3):
        raise ValueError(f"level harus 1, 2, atau 3 — diterima {level}")

    techniques: list[str] = []
    result = text

    if level >= 3:
        result = drop_words(result, rng, DROP_RATE_HEAVY)
        techniques.append("hapus_kata")

    if level >= 2:
        result = abbreviate(result, rng, ABBREV_RATE_MEDIUM)
        techniques.append("singkatan")

    # Sapaan dan kata pengisi menambah keragaman besar tanpa menyentuh maksud.
    # Tanpa keduanya, ruang variasi kalimat pendek cepat jenuh dan target baris
    # tidak tercapai hanya karena deduplikasi.
    if rng.random() < GREETING_CHANCE:
        result = add_greeting(result, rng)
        techniques.append("sapaan")

    if rng.random() < FILLER_CHANCE:
        result = add_filler(result, rng)
        techniques.append("kata_pengisi")

    typo_rate = {
        1: TYPO_RATE_LIGHT,
        2: TYPO_RATE_MEDIUM,
        3: TYPO_RATE_HEAVY,
    }[level]
    result = inject_typos(
        result, rng, typo_rate, layered=MAX_TYPOS_HEAVY if level >= 3 else 1
    )
    techniques.append("typo")

    if rng.random() < PARTICLE_CHANCE:
        result = add_particle(result, rng)
        techniques.append("partikel")

    if rng.random() < CLOSING_CHANCE:
        result = add_closing(result, rng)
        techniques.append("penutup")

    if rng.random() < CASE_CHANCE:
        result = tweak_case(result, rng)
        techniques.append("kapital_tanda_baca")

    result = _clean(result)

    # Jangan pernah menulis baris yang identik dengan kalimat seed: baris
    # identik tidak menambah informasi apa pun tetapi menggandakan bobotnya.
    if result == _clean(text):
        result = f"{result.rstrip('?.!')} {rng.choice(PARTICLES)}"
        techniques.append("partikel")

    return result, "+".join(techniques)
