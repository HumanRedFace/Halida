"""Domain layer — pengenalan sapaan dan obrolan ringan.

Kenapa di domain, bukan di antarmuka?
  "Apa yang dianggap sapaan" adalah aturan produk, bukan aturan HTTP. Menaruhnya
  di domain membuat aturan ini dapat diuji tanpa server, dan membuat lapisan
  antarmuka tetap tipis (hanya terjemahan HTTP ↔ use case).

Aturan inti: sapaan hanya dikenali bila pesan itu **murni** sosial.
  "halo min, apa syarat gugatan?" BUKAN sapaan — ada pertanyaan nyata di
  belakangnya, dan pertanyaan itulah yang harus dijawab. Kalau sapaan menang,
  pengguna yang menulis sopan justru tidak mendapat jawaban. Karena itu setiap
  kata harus habis terpakai sebagai sapaan/penyapa/sapaan-filler; satu kata isi
  saja sudah cukup untuk membatalkan deteksi.
"""

from __future__ import annotations

import re
from enum import Enum


class SocialIntent(str, Enum):
    """Jenis pesan sosial yang dikenali.

    `IDENTITY` sengaja ada: bila pengguna bertanya apakah ini bot atau manusia,
    jawaban jujur justru MENINGKATKAN kepercayaan. Berpura-pura menjadi manusia
    akan merusak kredibilitas begitu pengguna sadar, dan untuk layanan hukum itu
    risiko nyata.
    """

    GREETING = "greeting"
    THANKS = "thanks"
    FAREWELL = "farewell"
    HOW_ARE_YOU = "how_are_you"
    IDENTITY = "identity"


# Kata sapaan (diucapkan sendiri).
_GREETING_WORDS: frozenset[str] = frozenset(
    {
        "hi", "hai", "hei", "hey", "hy", "hallo", "halo", "helo", "hello", "hlo",
        "pagi", "siang", "sore", "malam", "salam", "assalamualaikum",
        "assalamu'alaikum", "salamualaikum", "permisi", "numpang",
    }
)

# Pembuka yang bukan sapaan tetapi juga tidak memuat topik.
_OPENER_WORDS: frozenset[str] = frozenset(
    {"mau", "ingin", "tanya", "nanya", "bertanya", "izin", "minta", "tolong", "boleh"}
)

# Sapaan kepada lawan bicara. Dihilangkan tanpa mengubah jenis pesan.
_ADDRESS_WORDS: frozenset[str] = frozenset(
    {
        "min", "admin", "kak", "kakak", "bang", "abang", "mas", "mbak", "mba",
        "pak", "bapak", "bu", "ibu", "dok", "gan", "sis", "semua", "semuanya",
        "saudara", "teman", "teman-teman",
    }
)

# Partikel yang tidak membawa isi.
_FILLER_WORDS: frozenset[str] = frozenset(
    {"dong", "ya", "yah", "nih", "deh", "kok", "kan", "sih", "aja", "saja", "yaa"}
)

_THANKS_PHRASES: tuple[str, ...] = (
    "terima kasih", "terimakasih", "trimakasih", "makasih", "makasi", "mksh",
    "thanks", "thank you", "thankyou", "tq", "thx", "trims", "nuhun", "suwun",
)
_THANKS_WORDS: frozenset[str] = frozenset({"thanks", "tq", "thx", "mksh", "trims"})

_FAREWELL_PHRASES: tuple[str, ...] = (
    "sampai jumpa", "sampai ketemu", "selamat tinggal", "wassalamualaikum",
    "wassalam", "bye bye", "good bye",
)
_FAREWELL_WORDS: frozenset[str] = frozenset(
    {"bye", "byee", "dadah", "dah", "pamit", "wassalam", "wassalamualaikum"}
)

_HOW_ARE_YOU_PHRASES: tuple[str, ...] = (
    "apa kabar", "bagaimana kabar", "gimana kabar", "kabar baik",
    "lagi apa", "sedang apa", "sehat",
)

_IDENTITY_PHRASES: tuple[str, ...] = (
    "kamu bot", "kamu robot", "kamu manusia", "ini bot", "ini robot",
    "apakah bot", "bukan manusia", "kamu siapa", "siapa kamu", "kamu asisten",
    "ini ai", "kamu ai", "pakai ai", "chatbot", "bot bukan", "manusia bukan",
)

# "selamat pagi/siang/sore/malam" — "selamat" saja bukan sapaan pembuka chat,
# bisa juga bagian dari kalimat lain, jadi harus berpasangan dengan waktu.
_SELAMAT_PHRASES: tuple[str, ...] = (
    "selamat pagi", "selamat siang", "selamat sore", "selamat malam",
    "pagi kak", "siang kak", "sore kak", "malam kak",
)

# Kata pendamping yang sah untuk satu jenis pesan sosial. Dipisah dari daftar
# global supaya "banyak" tidak diam-diam membuat "banyak biaya perkara" dianggap
# sapaan.
_THANKS_EXTRA: frozenset[str] = frozenset(
    {"banyak", "yaa", "banget", "sekali", "sudah", "udah", "atas", "infonya", "jawabannya"}
)
_IDENTITY_EXTRA: frozenset[str] = frozenset(
    {"bukan", "atau", "manusia", "bot", "robot", "asli", "sih", "ini", "itu", "yang"}
)

_PUNCTUATION = re.compile(r"[^\w\s']", flags=re.UNICODE)
_SPACES = re.compile(r"\s+", flags=re.UNICODE)


def _tokens(text: str) -> list[str]:
    """Pecah teks menjadi kata huruf kecil tanpa tanda baca."""
    bersih = _PUNCTUATION.sub(" ", text.lower())
    return [kata for kata in _SPACES.split(bersih) if kata]


def _only_filler(tokens: list[str]) -> bool:
    """Benar bila sisa kata semuanya sapaan/penyapa/partikel."""
    sisa = [
        kata
        for kata in tokens
        if kata not in _ADDRESS_WORDS
        and kata not in _FILLER_WORDS
        and kata not in _GREETING_WORDS
    ]
    return not sisa


def _residual(tokens: list[str], phrases: tuple[str, ...]) -> list[str]:
    """Kata isi yang tersisa setelah kata-kata frasa yang cocok dibuang.

    Diperlukan karena frasa banyak kata tidak bisa diuji lewat keanggotaan
    himpunan: pada "apa kabar", kata "apa" dan "kabar" bukan sapaan satu per
    satu, tetapi gabungannya justru seluruh isi pesan. Tanpa pembuangan ini,
    "apa kabar" tidak dikenali dan pengguna mendapat fallback dingin.
    """
    rapi = " ".join(tokens)
    dipakai: set[str] = set()
    for frasa in phrases:
        if frasa in rapi:
            dipakai.update(frasa.split())
    return [kata for kata in tokens if kata not in dipakai]


def _is_social_only(tokens: list[str], extra: frozenset[str] = frozenset()) -> bool:
    """Benar bila sisa kata hanya kata sosial (bukan kata isi/pertanyaan).

    `extra` menampung kata yang sah mendampingi satu jenis pesan tetapi tidak
    universal — mis. "banyak" pada "terima kasih banyak", atau "bukan" pada
    "ini bot, bukan?". Tanpa parameter ini setiap varian memaksa tambalan baru.
    """
    sisa = [
        kata
        for kata in tokens
        if kata not in _ADDRESS_WORDS
        and kata not in _FILLER_WORDS
        and kata not in _GREETING_WORDS
        and kata not in extra
    ]
    return not sisa


def _contains_phrase(text: str, phrases: tuple[str, ...]) -> bool:
    """Cek frasa pada teks yang spasinya sudah dirapikan."""
    return any(frasa in text for frasa in phrases)


def detect_social(text: str) -> SocialIntent | None:
    """Tentukan apakah pesan ini murni sosial (tanpa pertanyaan nyata).

    Urutan pemeriksaan penting: `IDENTITY` didahulukan karena "kamu bot atau
    manusia" bisa memuat kata yang mirip sapaan, dan jawabannya harus jujur —
    bukan sapaan balik.
    """
    tokens = _tokens(text)
    if not tokens:
        return None

    rapi = " ".join(tokens)
    isi = [
        kata
        for kata in tokens
        if kata not in _ADDRESS_WORDS and kata not in _FILLER_WORDS
    ]

    if _contains_phrase(rapi, _IDENTITY_PHRASES):
        # Hanya bila tidak ada pertanyaan nyata di belakangnya: "kamu siapa yang
        # menangani perkara saya" tetap soal perkara, bukan soal identitas saya.
        if _is_social_only(_residual(tokens, _IDENTITY_PHRASES), _IDENTITY_EXTRA):
            return SocialIntent.IDENTITY

    # "apa kabar" / "kabar baik": seluruh isi pesan habis oleh frasa itu.
    if _contains_phrase(rapi, _HOW_ARE_YOU_PHRASES) and _is_social_only(
        _residual(tokens, _HOW_ARE_YOU_PHRASES)
    ):
        return SocialIntent.HOW_ARE_YOU

    # Terima kasih dicek sebelum perpisahan: "sudah, terima kasih" adalah
    # ucapan syukur, bukan pamit.
    ada_terima_kasih = _contains_phrase(rapi, _THANKS_PHRASES) or any(
        kata in _THANKS_WORDS for kata in isi
    )
    if ada_terima_kasih:
        sisa = _residual(tokens, _THANKS_PHRASES)
        sisa = [k for k in sisa if k not in _THANKS_WORDS]
        if _is_social_only(sisa, _THANKS_EXTRA):
            return SocialIntent.THANKS

    if _contains_phrase(rapi, _FAREWELL_PHRASES) and _is_social_only(
        _residual(tokens, _FAREWELL_PHRASES)
    ):
        return SocialIntent.FAREWELL
    if len(isi) == 1 and isi[0] in _FAREWELL_WORDS:
        return SocialIntent.FAREWELL

    # Sapaan murni: semua kata isi harus berupa sapaan atau pembuka.
    if isi and all(kata in _GREETING_WORDS or kata in _OPENER_WORDS for kata in isi):
        return SocialIntent.GREETING

    # "selamat pagi" / "selamat malam": "selamat" bukan sapaan sendirian,
    # tetapi berpasangan dengan waktu ia menjadi sapaan utuh.
    if _contains_phrase(rapi, _SELAMAT_PHRASES) and _is_social_only(
        _residual(tokens, _SELAMAT_PHRASES)
    ):
        return SocialIntent.GREETING

    return None


def is_arabic_greeting(text: str) -> bool:
    """Benar bila pengguna mengucapkan salam Arab, agar balasannya tepat."""
    return "assalam" in text.lower() or "salamualaikum" in text.lower()
