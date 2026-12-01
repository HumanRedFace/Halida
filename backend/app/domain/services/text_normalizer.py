"""Domain layer — normalisasi teks (fungsi murni, tanpa I/O).

Kenapa ada di domain, bukan di infrastructure?
  Normalisasi adalah aturan bisnis: "pertanyaan pengguna dianggap sama bila
  setelah dibersihkan bentuknya identik". Model TF-IDF di infrastructure
  menerima teks yang SUDAH dinormalisasi, sehingga perilaku preprocessing
  bisa diuji tanpa memuat model sama sekali.

Tiga lapis penanganan ragam masyarakat:
  1. Kamus singkatan & ragam lisan  (sya -> saya, kmu -> kamu, gmn -> bagaimana)
  2. Perbaikan typo berbasis pola   (huruf kembar, huruf terlewat, akhiran -y)
  3. Pembuangan partikel percakapan (sih, dong, nih, mah, ya)

Lapis 2 sengaja berbasis pola, bukan kamus: pengguna mengetik salah ketik
secara tak terbatas, dan kamus tidak akan pernah cukup. Pola yang sama
menangani "aap", "syrat", "pengadila", dan "bagaimna" sekaligus.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

_PUNCTUATION = re.compile(r"[^\w\s]", flags=re.UNICODE)
_WHITESPACE = re.compile(r"\s+", flags=re.UNICODE)
_REPEATED_CHAR = re.compile(r"(.)\1{2,}", flags=re.UNICODE)

# Huruf kembar yang memang sah dalam Bahasa Indonesia. Tanpa pengecualian ini,
# "maaf" akan menjadi "maf" dan "keadaan" menjadi "kadaan".
_DOUBLE_LETTER_OK = frozenset(
    {"aa", "ee", "ii", "oo", "uu", "kk", "ll", "mm", "nn", "pp", "rr", "ss", "tt", "gg", "dd", "bb", "jj", "tt", "zz", "cc", "ff", "hh", "vv", "ww", "yy", "xx"}
)

# Akhiran percakapan yang aman dibuang: HANYA "-nya"/"-ny".
#
# Awalnya daftar ini juga memuat "-lah", "-kah", "-tah", "-pun". Itu keliru:
# "setelah" menjadi "sete", "sekalipun" menjadi "sekali", "betulkah" menjadi
# "betul" — kata bakunya rusak, bukan partikelnya yang dibuang. Akhiran "-nya"
# jauh lebih aman karena hampir selalu merupakan kepemilikan yang bisa
# dilepas tanpa mengubah topik ("prosedurnya" -> "prosedur").
_CHAT_SUFFIX = re.compile(r"(nya|ny)$", flags=re.UNICODE)

# Singkatan, ragam lisan, dan salah ketik yang lazim. Kunci = bentuk yang
# mungkin diketik; nilai = bentuk baku yang dipakai model.
DEFAULT_SYNONYMS: dict[str, str] = {
    # --- kata ganti & sapaan ---
    "sya": "saya", "sy": "saya", "ak": "aku", "aq": "aku", "gw": "saya", "gue": "saya",
    "gua": "saya", "gwe": "saya", "ane": "saya", "syapa": "saya",
    # Salah ketik kata ganti yang paling sering muncul. "aaya" sengaja masuk
    # kamus: aturan pemampatan huruf kembar tidak bisa menanganinya sendiri
    # karena "aa" adalah ejaan sah dalam "maaf" dan "keadaan".
    "aaya": "saya", "saya2": "saya", "sayaa": "saya", "saay": "saya",
    "aaku": "aku", "akku": "aku", "kamu2": "kamu", "kamuu": "kamu", "kaamu": "kamu",
    "kmu": "kamu", "km": "kamu", "kau": "kamu", "lu": "kamu", "loe": "kamu",
    "engkau": "kamu", "antum": "kamu", "u": "kamu",
    "dya": "dia", "dy": "dia", "dya": "dia", "beliau": "dia",
    # --- kata tanya & penghubung ---
    "gimana": "bagaimana", "gmn": "bagaimana", "gmana": "bagaimana",
    "bgmn": "bagaimana", "bgn": "bagaimana", "bagaimna": "bagaimana",
    "gmna": "bagaimana", "gimna": "bagaimana", "bagaimanaa": "bagaimana",
    "knp": "kenapa", "knapa": "kenapa", "napa": "kenapa", "kenap": "kenapa",
    "brp": "berapa", "brpa": "berapa", "brapa": "berapa", "berpa": "berapa",
    "kpn": "kapan", "kapan2": "kapan",
    "dmn": "dimana", "dimna": "dimana", "dmna": "dimana", "dmana": "dimana",
    "apa2": "apa", "ap2": "apa", "gmn2": "bagaimana",
    "klo": "kalau", "kalo": "kalau", "kl": "kalau", "kalu": "kalau", "klao": "kalau",
    "klu": "kalau", "bila2": "bila",
    "krn": "karena", "karna": "karena", "krna": "karena", "kerna": "karena",
    "tp": "tetapi", "tpi": "tetapi", "tapi": "tetapi", "tetpi": "tetapi",
    "jd": "jadi", "jdi": "jadi", "jadinya": "jadi",
    "sdh": "sudah", "udh": "sudah", "udah": "sudah", "dah": "sudah", "sdah": "sudah",
    "blm": "belum", "blom": "belum", "belom": "belum", "blum": "belum",
    "bs": "bisa", "bsa": "bisa", "bis": "bisa", "bisaa": "bisa",
    "gabisa": "tidak bisa", "gaboleh": "tidak boleh", "gamau": "tidak mau",
    "gada": "tidak ada", "gakada": "tidak ada", "gaada": "tidak ada",
    "hrs": "harus", "hrus": "harus", "haruz": "harus",
    "mau": "mau", "maw": "mau",
    "lg": "lagi", "lgi": "lagi", "lagy": "lagi",
    "skrg": "sekarang", "skrng": "sekarang", "skarang": "sekarang",
    "trs": "terus", "trus": "terus", "teruz": "terus",
    "gitu": "begitu", "gt": "begitu", "gini": "begini", "gtu": "begitu",
    "yg": "yang", "yng": "yang", "dgn": "dengan", "dg": "dengan",
    "utk": "untuk", "untk": "untuk", "utuk": "untuk",
    "tau": "tahu", "tau2": "tahu", "thu": "tahu", "tw": "tahu",
    "spt": "seperti", "sperti": "seperti", "sprti": "seperti",
    "jdnya": "jadi", "krnya": "karena",
    # --- typo huruf hilang (sering pada pengetikan cepat di ponsel) ---
    "aap": "apa", "ap": "apa", "apakah2": "apakah",
    "syrat": "syarat", "syaratn": "syarat", "syaratny": "syarat",
    "gugatn": "gugatan", "gugatan2": "gugatan", "guatan": "gugatan",
    "prosedurny": "prosedur", "prosedur2": "prosedur",
    "biay": "biaya", "biyaya": "biaya", "bayai": "biaya",
    "perkar": "perkara", "perkaranya": "perkara", "perkaa": "perkara",
    "ceri": "perceraian", "ceraI": "perceraian",
    "ank": "anak", "nafkah2": "nafkah",
    "warisn": "waris", "wariz": "waris",
    "medias": "mediasi", "medasi": "mediasi",
    "bandig": "banding", "bandin": "banding",
    "putusn": "putusan", "putusa": "putusan",
    "hkasuh": "hak asuh", "hakasuh": "hak asuh", "asuhn": "asuh",
    "bantuan2": "bantuan", "bantuann": "bantuan",
    "sidng": "sidang", "sidag": "sidang", "sidang2": "sidang",
    "salinan2": "salinan", "salinann": "salinan",
    # --- negasi ---
    "ga": "tidak", "gak": "tidak", "gk": "tidak", "engga": "tidak", "enggak": "tidak",
    "nggak": "tidak", "ngga": "tidak", "tdk": "tidak", "tak": "tidak", "g": "tidak",
    "gda": "tidak ada", "gara2": "karena",
    # --- kata kerja & proses ---
    "ngajuin": "mengajukan", "ngajukan": "mengajukan", "ajuin": "ajukan",
    "ngurus": "mengurus", "ngurusin": "mengurus",
    "daftar": "pendaftaran", "daftarin": "mendaftarkan", "dftr": "daftar",
    "urus": "urus", "uruz": "urus",
    "bayar": "bayar", "byr": "bayar", "dibayar": "dibayar",
    "dpt": "dapat", "dapet": "dapat", "dpet": "dapat", "dptin": "dapatkan",
    "gugat": "gugatan", "menggugat": "gugatan", "nuntut": "menuntut",
    "cerai": "perceraian", "ceraikan": "perceraian", "ncrai": "perceraian",
    "warisan": "waris", "nikah": "pernikahan",
    "wakilin": "mewakilkan", "diwakilin": "diwakilkan", "mewakili": "mewakilkan",
    # --- benda & istilah ---
    "biayanya": "biaya", "bayarnya": "bayar", "sidangnya": "sidang", "caranya": "cara",
    "syarat2": "syarat", "syarat'y": "syarat", "syaratny": "syarat",
    "berkas2": "berkas", "berkas'y": "berkas",
    "duit": "uang", "duitnya": "uang", "doku": "uang", "bey": "biaya",
    "pengadila": "pengadilan", "pengadiln": "pengadilan", "pngadilan": "pengadilan",
    "pengadilan2": "pengadilan", "pengadilannya": "pengadilan",
    "prodeo": "prodeo", "prodeo2": "prodeo",
    "advokat": "advokat", "lawyer": "advokat", "pengacara": "advokat",
    "pengacaranya": "advokat", "lawyernya": "advokat",
    "org": "orang", "orng": "orang", "orang2": "orang",
    "ga mampu": "tidak mampu", "gakmampu": "tidak mampu",
    "gratis": "prodeo", "geratis": "prodeo", "gratisan": "prodeo",
    "cuma": "hanya", "cuman": "hanya", "cm": "hanya",
    # --- penanda waktu ---
    "brp lama": "berapa lama", "brapahari": "berapa hari",
    "harinya": "hari", "minggunya": "minggu", "bulannya": "bulan",
}

# Partikel percakapan murni — dibuang karena tidak membawa makna topik.
# Dibedakan dari stopwords: stopword DIPERTAHANKAN (keep_stopwords=True),
# sementara partikel ini selalu dibuang karena hanya menambah derau.
DEFAULT_PARTICLES: frozenset[str] = frozenset(
    {
        "sih", "dong", "deh", "nih", "tuh", "mah", "loh", "lho", "kok", "yah",
        "ya", "yaa", "kak", "gan", "bang", "mas", "mbak", "pak", "bu", "bapak", "ibu",
        "wkwk", "hehe", "hmm", "eh", "ah", "oh", "kan", "lah", "kah", "tah", "pun",
        "saja", "aja", "aj", "doang", "bgt", "banget", "sgt", "sekali",
    }
)

# Stopwords dipertahankan secara bawaan karena TF-IDF memakai n-gram: frasa
# seperti "apa itu" membantu membedakan topik. Daftar ini disediakan untuk
# keperluan eksperimen, bukan dipakai memotong secara agresif.
DEFAULT_STOPWORDS: frozenset[str] = frozenset(
    {
        "a", "adalah", "ada", "aku", "anda", "apa", "apakah", "apabila", "atas",
        "atau", "bagi", "bahwa", "bila", "bisa", "dalam", "dan", "dari", "dengan",
        "di", "dia", "hal", "hanya", "ingin", "ini", "itu", "jika", "juga",
        "kalau", "kami", "kamu", "karena", "ke", "kepada", "kita",
        "mau", "mohon", "oleh", "pada", "para", "saya", "sebuah", "seperti",
        "supaya", "tentang", "terima", "terkait", "tolong", "untuk", "yang",
    }
)


@dataclass(frozen=True, slots=True)
class NormalizationConfig:
    """Parameter normalisasi — tidak ada magic string di dalam kode."""

    synonyms: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_SYNONYMS))
    stopwords: frozenset[str] = DEFAULT_STOPWORDS
    particles: frozenset[str] = DEFAULT_PARTICLES
    min_token_length: int = 2
    keep_stopwords: bool = True
    collapse_repeats: bool = True
    strip_chat_suffix: bool = True
    fuzzy_vocabulary: frozenset[str] = frozenset()
    fuzzy_max_distance: int = 1
    fuzzy_min_length: int = 5  # kata pendek ("mana", "apa", "jadi") terlalu rawan salah koreksi


def _bounded_distance(left: str, right: str, limit: int) -> int | None:
    """Jarak Damerau-Levenshtein (optimal string alignment) yang dibatasi.

    Dibanding Levenshtein biasa, varian ini menghitung TUKAR dua huruf
    bersebelahan sebagai satu suntingan. Ini penting karena salah ketik paling
    sering di ponsel justru berupa huruf tertukar ("pengadlian" untuk
    "pengadilan"), bukan huruf hilang.

    Berhenti lebih awal bila seluruh baris sudah melewati `limit`. Kamus bakal
    bisa berisi ratusan kata; tanpa pemangkasan awal, setiap token akan
    dibandingkan penuh dengan semua kata dan koreksi menjadi lambat.
    Mengembalikan None bila jaraknya melebihi `limit`.
    """
    if left == right:
        return 0
    if abs(len(left) - len(right)) > limit:
        return None
    if not left or not right:
        return len(left) + len(right) if len(left) + len(right) <= limit else None

    # Tiga baris terakhir diperlukan untuk mendeteksi pertukaran bersebelahan.
    rows: list[list[int]] = [
        list(range(len(right) + 1)),
        [0] * (len(right) + 1),
        [0] * (len(right) + 1),
    ]
    rows[1][0] = 1

    for i in range(1, len(left) + 1):
        current = rows[i % 3]
        current[0] = i
        row_min = i
        for j in range(1, len(right) + 1):
            cost = 0 if left[i - 1] == right[j - 1] else 1
            value = min(
                rows[(i - 1) % 3][j] + 1,      # hapus
                current[j - 1] + 1,           # sisip
                rows[(i - 1) % 3][j - 1] + cost,  # ganti
            )
            if (
                i > 1
                and j > 1
                and left[i - 1] == right[j - 2]
                and left[i - 2] == right[j - 1]
            ):
                value = min(value, rows[(i - 2) % 3][j - 2] + 1)  # tukar
            current[j] = value
            row_min = min(row_min, value)
        if row_min > limit:
            return None

    distance = rows[len(left) % 3][len(right)]
    return distance if distance <= limit else None


class TextNormalizer:
    """Normalisasi teks Bahasa Indonesia untuk konsumsi TF-IDF."""

    def __init__(self, config: NormalizationConfig | None = None) -> None:
        self._config = config or NormalizationConfig()
        # Frasa multi-kata (mis. "ga mampu") harus diganti lebih dulu, sebelum
        # tokenisasi, karena pencocokan per token tidak akan menemukannya.
        self._phrases = {
            phrase: repl
            for phrase, repl in self._config.synonyms.items()
            if " " in phrase
        }

    # ------------------------------------------------------------------ publik
    def normalize(self, text: str) -> str:
        if not text or not text.strip():
            return ""

        folded = unicodedata.normalize("NFKD", text.lower())
        without_marks = "".join(ch for ch in folded if not unicodedata.combining(ch))
        without_punct = _PUNCTUATION.sub(" ", without_marks)

        for phrase, repl in sorted(self._phrases.items(), key=lambda kv: -len(kv[0])):
            without_punct = without_punct.replace(phrase, repl)

        tokens: list[str] = []
        for raw_token in without_punct.split():
            token = self._canonical(raw_token)
            if not token:
                continue
            if token in self._config.particles:
                continue
            if len(token) < self._config.min_token_length and token not in self._config.synonyms:
                continue
            # "zz" / "qq" lolos ambang panjang tetapi tidak bermakna: seluruh
            # hurufnya sama. Token seperti ini hanya menambah derau bagi TF-IDF.
            if len(set(token)) == 1:
                continue
            if not self._config.keep_stopwords and token in self._config.stopwords:
                continue
            tokens.append(token)

        return _WHITESPACE.sub(" ", " ".join(tokens)).strip()

    def tokenize(self, text: str) -> list[str]:
        normalized = self.normalize(text)
        return normalized.split() if normalized else []

    # ------------------------------------------------------------------ internal
    def _canonical(self, token: str) -> str:
        """Ubah satu token menjadi bentuk bakunya."""
        if token in self._config.synonyms:
            return self._config.synonyms[token]

        if self._config.strip_chat_suffix and len(token) > 5:
            stripped = _CHAT_SUFFIX.sub("", token)
            if stripped in self._config.synonyms:
                return self._config.synonyms[stripped]
            if len(stripped) >= 4:
                token = stripped

        if self._config.collapse_repeats:
            collapsed = self._collapse(token)
            # Pemampatan hanya boleh menghasilkan kata yang masih bermakna.
            # "bagusss" -> "bagus" boleh; "zzz" -> "z" tidak, karena hasilnya
            # akan terbuang dan seluruh pertanyaan bisa berubah menjadi kosong
            # (lalu ditolak sebagai "terlalu pendek", padahal pengguna hanya
            # mengetik kata tak dikenal dan seharusnya mendapat jawaban saran).
            if len(collapsed) >= self._config.min_token_length:
                token = collapsed

        if token in self._config.synonyms:
            return self._config.synonyms[token]

        # Kemiripan fuzzy: menangani typo yang tidak terduga ("pengadlan",
        # "gugtan") tanpa harus mendaftarkannya satu per satu. Hanya dilakukan
        # bila kamus bakal tidak ada — tanpa itu fungsi ini pasif.
        corrected = self._fuzzy_correct(token)
        if corrected is not None:
            # Hasil koreksi wajib dipetakan ulang lewat kamus. Tanpa ini,
            # kandidat seperti "gmana" dikembalikan apa adanya padahal ia
            # sebenarnya kunci kamus yang berarti "bagaimana".
            return self._config.synonyms.get(corrected, corrected)

        return token

    def _fuzzy_correct(self, token: str) -> str | None:
        """Cari kata baku terdekat bila selisihnya hanya satu suntingan.

        KENAPA KANDIDAT DIURUTKAN DAN TIDAK BERHENTI DI TEMUAN PERTAMA
            Versi sebelumnya menelusuri `frozenset` kosakata dan mengambil
            kandidat pertama yang berjarak sama. Urutan iterasi frozenset
            bergantung pada hash string, dan Python mengacak hash string per
            proses (PYTHONHASHSEED). Akibatnya, bila satu token punya beberapa
            kandidat berjarak sama, koreksi yang dipilih bisa BERBEDA antar-run
            meskipun data dan hyperparameter sama.

            Gejalanya nyata dan sempat membingungkan: akurasi Random Forest pada
            held-out paraphrase dilaporkan 0,9444 pada satu run dan 0,9722 pada
            run lain, padahal seluruh masukan identik. Angka skripsi yang berubah
            sendiri tidak dapat dipertanggungjawabkan.

            Perbaikannya: kandidat diurutkan, lalu dipilih berdasarkan kunci
            (jarak, kata) secara leksikografis. Hasilnya deterministik lintas
            proses. Pintasan `break` saat jarak 1 dihapus karena justru menjadi
            sumber ketidakpastian ketika ada lebih dari satu kandidat berjarak 1
            — biayanya kecil: kosakata hanya ratusan kata dan jarak dibatasi.
        """
        vocabulary = self._config.fuzzy_vocabulary
        if not vocabulary:
            return None
        if len(token) < self._config.fuzzy_min_length:
            return None
        # Token yang sudah dikenal tidak perlu dikoreksi. Ini juga mencegah
        # kata sah berubah menjadi kata lain yang kebetulan berjarak satu.
        if token in vocabulary:
            return token

        best: str | None = None
        best_key: tuple[int, str] | None = None
        for candidate in sorted(vocabulary):
            if abs(len(candidate) - len(token)) > self._config.fuzzy_max_distance:
                continue
            distance = _bounded_distance(
                token, candidate, self._config.fuzzy_max_distance
            )
            if distance is None:
                continue
            key = (distance, candidate)
            if best_key is None or key < best_key:
                best, best_key = candidate, key
        return best

    @staticmethod
    def _collapse(token: str) -> str:
        """Rapikan huruf kembar berlebih: "aap" -> "ap", "bagusss" -> "bagus"."""
        # Kembaran panjang (3+) selalu disederhanakan menjadi satu.
        token = _REPEATED_CHAR.sub(r"\1", token)
        # Kembaran dua huruf dipertahankan bila memang sah dalam ejaan Indonesia.
        result: list[str] = []
        index = 0
        while index < len(token):
            char = token[index]
            if index + 1 < len(token) and token[index + 1] == char:
                pair = char * 2
                if pair in _DOUBLE_LETTER_OK:
                    result.append(pair)
                    index += 2
                    continue
                result.append(char)
                index += 2
                continue
            result.append(char)
            index += 1
        return "".join(result)
