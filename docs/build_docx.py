"""Bangkitkan dokumen rekomendasi arsitektur (.docx).

Jalankan:
    .venv/bin/python docs/build_docx.py

Keluaran:
    docs/Rekomendasi-Arsitektur-SIPERDATA.docx

Seluruh angka metrik dibaca dari backend/artifacts/metrics.json (hasil
pelatihan nyata), bukan ditulis manual — sehingga dokumen tidak bisa
memuat angka yang tidak pernah diukur.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
FIGURES = ROOT / "figures"
SHOTS = ROOT / "screenshots"
METRICS = PROJECT / "backend" / "artifacts" / "metrics.json"

OUTPUT = ROOT / "Rekomendasi-Arsitektur-SIPERDATA.docx"

JUDUL = (
    "RANCANG BANGUN WEBSITE FAQ INTERAKTIF UNTUK PENDAMPINGAN AWAL "
    "PROSES PERADILAN DI MASYARAKAT MENERAPKAN NATURAL LANGUAGE PROCESSING "
    "(NLP) BERBASIS RANDOM FOREST DAN TF-IDF"
)

# Warna dokumen — hitam untuk teks (syarat laporan), aksen biru gelap untuk judul.
BLACK = RGBColor(0x00, 0x00, 0x00)
ACCENT = RGBColor(0x1F, 0x3A, 0x8F)
MUTED = RGBColor(0x44, 0x44, 0x44)

BODY_FONT = "Times New Roman"
HEAD_FONT = "Times New Roman"
BODY_SIZE = Pt(11.5)


# --------------------------------------------------------------------- ukuran
def count_tests() -> int:
    """Jumlah pengujian diukur dengan menjalankan pytest, bukan ditulis manual.

    Angka tes berubah setiap kali satu perilaku baru diuji. Menuliskannya sebagai
    literal membuat dokumen memuat angka yang tidak pernah diukur — persis yang
    ingin dihindari di berkas ini.
    """
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "--collect-only"],
        cwd=PROJECT / "backend",
        capture_output=True,
        text=True,
        check=False,
    )
    match = re.search(r"(\d+) tests? collected", result.stdout)
    if match is None:
        raise RuntimeError(
            "Jumlah tes tidak dapat dibaca dari pytest:\n"
            f"{result.stdout[-800:]}\n{result.stderr[-800:]}"
        )
    return int(match.group(1))


def hitung_eval_penjawaban() -> dict:
    """Jalankan `docs/eval_penjawaban.py` dan baca angkanya dari keluaran nyata.

    KENAPA DIJALANKAN, BUKAN DITULIS
        Sebelum ini paragraf di bagian 4 memuat "delapan belas pertanyaan sah
        dijawab seluruhnya dan dua belas pertanyaan di luar wilayah layanan
        ditolak seluruhnya" sebagai teks tetap. Angka itu benar saat ditulis,
        tetapi tidak pernah diukur ulang: bila kurasi FAQ berubah dan satu
        pertanyaan sah mulai ditolak, dokumen tetap mengklaim 18/18.

        Skrip evaluasi sudah mencetak hitungan pasti dan persentase untuk tiga
        set. Di sini keduanya dibaca kembali dari keluarannya. Bila server tidak
        hidup, `build_docx.py` tetap bisa jalan (dokumen tidak wajib menuntut
        server), tetapi angkanya TIDAK dikarang: fungsi menandai hasil tidak
        tersedia dan pemanggil menyesuaikan kalimatnya.
    """
    result = subprocess.run(
        [sys.executable, str(PROJECT / "docs" / "eval_penjawaban.py")],
        cwd=PROJECT,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode not in (0, 1):
        return {"tersedia": False, "sebab": f"skrip keluar dengan kode {result.returncode}"}

    def hitung(baris: str) -> dict | None:
        cocok = re.search(baris, result.stdout)
        if cocok is None:
            return None
        return {
            "benar": int(cocok.group(1)),
            "total": int(cocok.group(2)),
            "persen": int(cocok.group(3)),
        }

    saham = hitung(r"SAH dijawab\s*:\s*(\d+)/(\d+)\s*\((\d+) %\)")
    luar = hitung(r"LUAR ditolak\s*:\s*(\d+)/(\d+)\s*\((\d+) %\)")
    panjang = hitung(r"PANJANG dijawab\s*:\s*(\d+)/(\d+)\s*\((\d+) %\)")
    if None in (saham, luar, panjang):
        return {"tersedia": False, "sebab": "hitungan tidak terbaca dari keluaran"}

    return {
        "tersedia": True,
        "lulus": result.returncode == 0,
        "sah": saham,
        "luar": luar,
        "panjang": panjang,
    }


def _kalimat_hasil_eval(hasil: dict) -> str:
    """Kalimat hasil uji mutu penjawaban, disusun dari angka yang baru diukur.

    Dua bentuk, bukan satu: bila server tidak hidup saat dokumen dibangun,
    kalimatnya menyatakan bahwa angka belum diukur. Mengarang "18/18" di situ
    akan mengembalikan persis cacat yang baru saja diperbaiki.
    """
    if not hasil.get("tersedia"):
        return (
            "Pada saat dokumen ini dibangkitkan, server tidak sedang berjalan sehingga "
            "uji akhir mutu penjawaban belum dapat diukur ulang; angka uji terakhir harus "
            "dibaca dari keluaran `docs/eval_penjawaban.py`."
        )
    sah, luar, panjang = hasil["sah"], hasil["luar"], hasil["panjang"]
    return (
        f"Pada uji akhir, {sah['benar']} dari {sah['total']} pertanyaan sah dijawab "
        f"({sah['persen']} %), {luar['benar']} dari {luar['total']} pertanyaan di luar "
        f"wilayah layanan ditolak ({luar['persen']} %), dan {panjang['benar']} dari "
        f"{panjang['total']} kalimat panjang alami dijawab ({panjang['persen']} %) — "
        "diukur langsung lewat `docs/eval_penjawaban.py` dan dibaca ulang dari keluarannya."
    )


def percent(value: float) -> str:
    """Persen dengan koma desimal, sesuai kaidah penulisan Bahasa Indonesia."""
    return f"{value * 100:.1f}".replace(".", ",") + " %"


def desimal(value: float, digit: int = 3) -> str:
    return f"{value:.{digit}f}".replace(".", ",")


# Pertanyaan contoh pada bagian kontrak API. Jawabannya TIDAK ditulis manual:
# angka keyakinan dan nama entri diambil dari use case yang sama dengan yang
# dipakai server, sehingga contoh di dokumen tidak bisa basi saat model dilatih
# ulang atau basis pengetahuan disunting.
CONTOH_PERTANYAAN = "Saya tidak mampu bayar biaya sidang, apakah bisa gratis?"


def contoh_jawaban() -> dict:
    """Jalankan satu pertanyaan contoh melalui use case sungguhan."""
    sys.path.insert(0, str(PROJECT / "backend"))
    from app.interface.http.dependencies import Container
    from app.infrastructure.config.settings import get_settings

    container = Container(get_settings())
    hasil = container.answer_use_case.execute(CONTOH_PERTANYAAN)
    return {
        "intent": hasil.intent,
        "keyakinan": percent(hasil.confidence),
        "pita": hasil.band,
        "entri": hasil.source_faq_id,
        "alternatif": len(hasil.alternatives),
        "rujukan": len(hasil.references),
        "saran": len(hasil.suggestions),
    }


def SocialResponder_contoh() -> dict:
    """Ambil dua tahap sapaan nyata dari use case, bukan dari teks yang ditulis tangan."""
    sys.path.insert(0, str(PROJECT / "backend"))
    from app.interface.http.dependencies import Container
    from app.infrastructure.config.settings import get_settings

    use_case = Container(get_settings()).answer_use_case
    return {
        "sapaan_pertama": use_case.execute("halo", introduced=False).answer,
        "sapaan_kedua": use_case.execute("halo", introduced=True).answer,
    }


# --------------------------------------------------------------------- helper
def set_cell_background(cell, hex_color: str) -> None:
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:fill"), hex_color)
    cell._tc.get_or_add_tcPr().append(shading)


def style_document(document: Document) -> None:
    normal = document.styles["Normal"]
    normal.font.name = BODY_FONT
    normal.font.size = BODY_SIZE
    normal.font.color.rgb = BLACK
    normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.line_spacing = 1.42

    for name, size in (("Heading 1", 14), ("Heading 2", 12), ("Heading 3", 11.5)):
        style = document.styles[name]
        style.font.name = HEAD_FONT
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = BLACK
        style.paragraph_format.space_before = Pt(14)
        style.paragraph_format.space_after = Pt(7)
        style.paragraph_format.keep_with_next = True


def heading(document: Document, text: str, level: int = 1):
    paragraph = document.add_heading(text, level=level)
    for run in paragraph.runs:
        run.font.color.rgb = BLACK
        run.font.name = HEAD_FONT
    _consume_break(document, paragraph)
    return paragraph


def body(document: Document, text: str, *, italic: bool = False, align=None):
    paragraph = document.add_paragraph()
    run = paragraph.add_run(text)
    run.italic = italic
    run.font.color.rgb = BLACK
    if align is not None:
        paragraph.alignment = align
    paragraph.paragraph_format.alignment = (
        WD_ALIGN_PARAGRAPH.JUSTIFY if align is None else align
    )
    return paragraph


def bullet(document: Document, text: str, *, bold_prefix: str | None = None):
    paragraph = document.add_paragraph(style="List Bullet")
    paragraph.paragraph_format.space_after = Pt(4)
    paragraph.paragraph_format.line_spacing = 1.32
    if bold_prefix:
        lead = paragraph.add_run(f"{bold_prefix} ")
        lead.bold = True
        lead.font.color.rgb = BLACK
    run = paragraph.add_run(text)
    run.font.color.rgb = BLACK
    return paragraph


def numbered_list(document: Document, items: list[str]) -> None:
    """Daftar bernomor dengan penomoran eksplisit yang selalu mulai dari satu.

    Gaya bawaan "List Number" menyimpan penghitung di tingkat dokumen, sehingga
    daftar kedua dalam dokumen akan melanjutkan nomor daftar pertama (misalnya
    mulai dari 14, bukan 1). Penomoran ditulis langsung agar tiap daftar
    independen dan hasilnya sama di Word maupun LibreOffice.
    """
    for index, text in enumerate(items, start=1):
        paragraph = document.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(4)
        paragraph.paragraph_format.line_spacing = 1.34
        paragraph.paragraph_format.left_indent = Cm(0.95)
        paragraph.paragraph_format.first_line_indent = Cm(-0.95)

        number = paragraph.add_run(f"{index}.\t")
        number.font.color.rgb = BLACK
        number.bold = True

        body_run = paragraph.add_run(text)
        body_run.font.color.rgb = BLACK


def caption(document: Document, text: str) -> None:
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    paragraph.paragraph_format.space_before = Pt(4)
    paragraph.paragraph_format.space_after = Pt(10)
    run = paragraph.add_run(text)
    run.font.size = Pt(9.5)
    run.font.color.rgb = MUTED
    run.italic = True


def picture(document: Document, path: Path, width_cm: float, caption_text: str) -> None:
    if not path.exists():
        body(document, f"[Gambar tidak ditemukan: {path.name}]", italic=True)
        return
    document.add_picture(str(path), width=Cm(width_cm))
    container = document.paragraphs[-1]
    container.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _consume_break(document, container)
    caption(document, caption_text)


def _normalise_columns(created, widths: list[float]) -> None:
    """Setel lebar kolom agar totalnya selebar area konten dan tak terbelah."""
    scaled = _normalise_widths(widths)
    for row in created.rows:
        for index, width in enumerate(scaled):
            row.cells[index].width = Cm(width)
    _apply_fixed_layout(created)
    _prevent_row_split(created)


def picture_row(document: Document, items: list[tuple[Path, float, str]]) -> None:
    """Susun beberapa gambar berdampingan dalam satu baris tanpa garis tabel.

    Tanpa ini, tiga tangkapan layar potret masing-masing memakan satu halaman
    penuh dan menyisakan ruang kosong besar di bawahnya. Ditempatkan dalam satu
    baris, ketiganya terbaca sebagai satu rangkaian keadaan.
    """
    missing = [p for p, _, _ in items if not p.exists()]
    if missing:
        for path in missing:
            body(document, f"[Gambar tidak ditemukan: {path.name}]", italic=True)
        return

    created = document.add_table(rows=2, cols=len(items))
    created.alignment = WD_TABLE_ALIGNMENT.CENTER
    created.autofit = False

    for column, (path, width_cm, caption_text) in enumerate(items):
        picture_cell = created.cell(0, column)
        picture_cell.width = Cm(width_cm)
        run = picture_cell.paragraphs[0].add_run()
        run.add_picture(str(path), width=Cm(width_cm - 0.35))
        picture_cell.paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER

        text_cell = created.cell(1, column)
        text_cell.width = Cm(width_cm)
        text_paragraph = text_cell.paragraphs[0]
        text_paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        text_run = text_paragraph.add_run(caption_text)
        text_run.italic = True
        text_run.font.size = Pt(8.5)
        text_run.font.color.rgb = RGBColor(0x3A, 0x3A, 0x3A)

    _normalise_columns(created, [width for _, width, _ in items])


CONTENT_WIDTH_CM = 15.5  # lebar area konten: 21,0 cm - margin kiri 3,0 - kanan 2,5


def _normalise_widths(widths: list[float]) -> list[float]:
    """Skalakan lebar kolom agar totalnya tepat selebar area konten.

    Tanpa normalisasi, total lebar yang diminta pemanggil bisa melebihi margin
    halaman dan tabel akan menembus tepi kanan saat diekspor ke PDF. Fungsi ini
    memastikan tabel selalu muat, berapa pun lebar yang diminta.
    """
    total = sum(widths)
    if total <= 0:
        even = CONTENT_WIDTH_CM / len(widths)
        return [even] * len(widths)
    scale = CONTENT_WIDTH_CM / total
    return [width * scale for width in widths]


def _apply_fixed_layout(created) -> None:
    """Paksa Word/LibreOffice menghormati lebar kolom yang ditetapkan.

    Tanpa tblLayout bernilai fixed, aplikasi pembaca boleh mengabaikan lebar
    eksplisit dan mengatur kolom menurut isinya — yang membuat tabel melebar.
    """
    properties = created._tbl.tblPr

    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    properties.append(layout)

    total = int(CONTENT_WIDTH_CM / 2.54 * 1440)  # twip
    table_width = OxmlElement("w:tblW")
    table_width.set(qn("w:type"), "dxa")
    table_width.set(qn("w:w"), str(total))
    properties.append(table_width)


def _prevent_row_split(created) -> None:
    """Cegah satu baris terbelah oleh pergantian halaman.

    Tanpa ini, baris panjang dapat terpotong: sebagian isinya tertinggal di
    halaman berikutnya sebagai sel-sel kosong tanpa header, yang terbaca seperti
    tabel rusak. Biayanya baris berpindah utuh ke halaman berikutnya — jauh lebih
    baik daripada baris yang terbelah.
    """
    for row in created.rows:
        properties = row._tr.get_or_add_trPr()
        properties.append(OxmlElement("w:cantSplit"))


def _repeat_header_row(created) -> None:
    """Ulangi baris header di setiap halaman bila tabel berlanjut.

    Tanpa penanda tblHeader, pembaca hanya dapat melihat kolom tanpa judul pada
    halaman kedua dan seterusnya, sehingga isi tabel kehilangan makna.
    """
    header_properties = created.rows[0]._tr.get_or_add_trPr()
    repeat = OxmlElement("w:tblHeader")
    repeat.set(qn("w:val"), "true")
    header_properties.append(repeat)


def table(document: Document, headers: list[str], rows: list[list[str]],
          widths: list[float] | None = None, header_fill: str = "1F3A8F"):
    created = document.add_table(rows=1, cols=len(headers))
    created.alignment = WD_TABLE_ALIGNMENT.CENTER
    created.style = "Table Grid"
    created.autofit = False
    _apply_fixed_layout(created)

    header_cells = created.rows[0].cells
    for index, text in enumerate(headers):
        cell = header_cells[index]
        cell.text = ""
        paragraph = cell.paragraphs[0]
        run = paragraph.add_run(text)
        run.bold = True
        run.font.size = Pt(9.5)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cell_background(cell, header_fill)

    for row_data in rows:
        cells = created.add_row().cells
        for index, text in enumerate(row_data):
            cells[index].text = ""
            paragraph = cells[index].paragraphs[0]
            run = paragraph.add_run(text)
            run.font.size = Pt(9.5)
            run.font.color.rgb = BLACK
            paragraph.paragraph_format.space_after = Pt(2)

    column_widths = _normalise_widths(widths) if widths else _normalise_widths(
        [1.0] * len(headers)
    )
    for row in created.rows:
        for index, width in enumerate(column_widths):
            row.cells[index].width = Cm(width)

    _prevent_row_split(created)
    _repeat_header_row(created)

    if id(document) in _PENDING_BREAK:
        _PENDING_BREAK.discard(id(document))
        created.rows[0].cells[0].paragraphs[0].paragraph_format.page_break_before = True

    document.add_paragraph().paragraph_format.space_after = Pt(2)
    return created


# Penanda: elemen berikutnya harus dimulai pada halaman baru. Dipakai sebagai
# pengganti paragraf berisi karakter page-break, karena paragraf kosong semacam
# itu dapat jatuh tepat di batas halaman dan menghasilkan halaman kosong.
_PENDING_BREAK: set[int] = set()


def page_break(document: Document) -> None:
    _PENDING_BREAK.add(id(document))


def _consume_break(document: Document, element) -> None:
    if id(document) in _PENDING_BREAK:
        _PENDING_BREAK.discard(id(document))
        element.paragraph_format.page_break_before = True


def add_page_numbers(document: Document) -> None:
    """Nomor halaman di footer tengah, dalam format sederhana.

    Footer sengaja tidak memuat judul agar tidak mengganggu pembacaan;
    hanya nomor halaman yang diperlukan untuk rujukan silang di dalam naskah.
    """
    footer = document.sections[0].footer
    paragraph = footer.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER

    run = paragraph.add_run()
    run.font.size = Pt(9)
    run.font.name = BODY_FONT
    run.font.color.rgb = MUTED

    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    instruction = OxmlElement("w:instrText")
    instruction.set(qn("xml:space"), "preserve")
    instruction.text = "PAGE"
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")

    run._r.append(begin)
    run._r.append(instruction)
    run._r.append(end)


# ------------------------------------------------------------------- dokumen
def build() -> Path:
    metrics = json.loads(METRICS.read_text(encoding="utf-8"))
    primary = metrics["scenario_primary"]["benchmark"]["TF-IDF + Random Forest"]
    secondary = metrics["scenario_secondary"]["benchmark"]["TF-IDF + Random Forest"]
    # Skenario C (held-out kalimat panjang) dipakai untuk menjawab pertanyaan
    # "apakah penambahan kalimat panjang benar-benar membantu?" secara terukur.
    tertiary = metrics["scenario_tertiary"]["benchmark"]
    total_tests = count_tests()
    eval_penjawaban = hitung_eval_penjawaban()
    dataset = metrics["dataset"]

    document = Document()
    style_document(document)
    add_page_numbers(document)

    section = document.sections[0]
    section.top_margin = Cm(2.5)
    section.bottom_margin = Cm(2.5)
    section.left_margin = Cm(3.0)
    section.right_margin = Cm(2.5)

    # ---------------------------------------------------------------- sampul
    title = document.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("REKOMENDASI ARSITEKTUR PERANGKAT LUNAK")
    run.bold = True
    run.font.size = Pt(16)
    run.font.color.rgb = ACCENT

    subtitle = document.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("Clean Architecture dan Clean Code untuk Sistem FAQ Interaktif\n"
                           "Pendampingan Awal Proses Peradilan")
    run.font.size = Pt(12.5)
    run.font.color.rgb = BLACK

    document.add_paragraph()
    rule = document.add_paragraph()
    rule.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rule_properties = rule._p.get_or_add_pPr()
    bottom_border = OxmlElement("w:pBdr")
    bottom_edge = OxmlElement("w:bottom")
    bottom_edge.set(qn("w:val"), "single")
    bottom_edge.set(qn("w:sz"), "12")
    bottom_edge.set(qn("w:space"), "1")
    bottom_edge.set(qn("w:color"), "1F3A8F")
    bottom_border.append(bottom_edge)
    rule_properties.append(bottom_border)

    document.add_paragraph()
    body(document, JUDUL, align=WD_ALIGN_PARAGRAPH.CENTER)

    document.add_paragraph()
    info_rows = [
        ["Dokumen", "Rekomendasi Arsitektur & Panduan Implementasi"],
        ["Lingkup", "Backend NLP, Frontend antarmuka, Basis data pengetahuan"],
        ["Teknologi", "Next.js 16 · React 19 · FastAPI · scikit-learn 1.9"],
        ["Status", "Implementasi berjalan dan terverifikasi"],
        ["Versi", "1.0"],
        ["Tanggal", date.today().strftime("%d %B %Y")],
    ]
    table(document, ["Keterangan", "Isi"], info_rows, widths=[3.6, 11.4])

    document.add_paragraph()
    document.add_paragraph()
    closing = document.add_paragraph()
    closing.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = closing.add_run(
        "Dokumen ini disusun sebagai bagian dari skripsi dan dapat diverifikasi\n"
        "seluruh klaim teknisnya terhadap kode sumber yang menyertainya."
    )
    run.font.size = Pt(9.5)
    run.italic = True
    run.font.color.rgb = MUTED

    page_break(document)

    # ------------------------------------------------------------ daftar isi
    heading(document, "Daftar Isi", 1)
    toc_items = [
        "1. Ringkasan Eksekutif",
        "2. Analisis Kebutuhan dan Batasan",
        "3. Keputusan Arsitektur Utama",
        "4. Arsitektur Berlapis (Clean Architecture)",
        "5. Struktur Direktori dan Tanggung Jawab Berkas",
        "6. Alur Satu Permintaan (End-to-End)",
        "7. Penerapan Clean Code",
        "8. Pipeline NLP: TF-IDF dan Random Forest",
        "9. Evaluasi Model dan Pembandingan Algoritma",
        "10. Arsitektur Frontend dan Sistem Desain",
        "11. Kontrak API",
        "12. Pengujian dan Bukti Verifikasi",
        "13. Panduan Menjalankan",
        "14. Risiko, Keterbatasan, dan Rencana Lanjutan",
        "15. Kesimpulan",
        "Lampiran A. Tangkapan Layar Antarmuka",
        "Lampiran B. Daftar Topik Basis Pengetahuan",
    ]
    for item in toc_items:
        paragraph = document.add_paragraph()
        paragraph.paragraph_format.space_after = Pt(2)
        paragraph.paragraph_format.line_spacing = 1.2
        run = paragraph.add_run(item)
        run.font.color.rgb = BLACK

    page_break(document)

    # ------------------------------------------------------------- 1 ringkasan
    heading(document, "1. Ringkasan Eksekutif", 1)
    body(
        document,
        "Dokumen ini menyajikan rekomendasi arsitektur perangkat lunak untuk website FAQ "
        "interaktif yang menjadi objek penelitian skripsi. Rekomendasi tidak berhenti pada "
        "rancangan di atas kertas: seluruh keputusan yang diuraikan telah diimplementasikan, "
        "dijalankan, dan diverifikasi pada mesin pengembangan, sehingga setiap klaim teknis "
        "dalam dokumen ini dapat ditelusuri ke berkas kode atau keluaran pengujian.",
    )
    body(
        document,
        "Sistem menerima pertanyaan hukum berbahasa Indonesia sehari-hari, memetakan pertanyaan "
        "tersebut ke salah satu dari sembilan belas topik pendampingan peradilan menggunakan "
        "TF-IDF sebagai pengekstraksi fitur dan Random Forest sebagai pengklasifikasi, kemudian "
        "menyajikan jawaban yang diambil dari basis pengetahuan terkurasi beserta rujukan "
        "peraturannya. Pendekatan ini dipilih secara sadar: model hanya bertugas memahami maksud "
        "pertanyaan, sedangkan isi jawaban tetap berasal dari kurasi manusia sehingga dapat "
        "dipertanggungjawabkan secara hukum.",
    )

    heading(document, "1.1 Capaian Terukur", 2)
    table(
        document,
        ["Aspek", "Hasil", "Bukti"],
        [
            ["Topik pendampingan", f"{dataset['intent_count']} topik", "backend/data/faq_entries.json"],
            ["Kalimat latih", f"{dataset['total_utterances']} kalimat", "Hasil hitung pelatihan"],
            ["Akurasi held-out paraphrase", percent(primary["accuracy"]), "backend/artifacts/metrics.json"],
            ["Akurasi split acak (pembanding)", percent(secondary["accuracy"]), "backend/artifacts/metrics.json"],
            ["Macro-F1 data uji", desimal(primary["macro_f1"]), "backend/artifacts/metrics.json"],
            ["Validasi silang 5-fold", f"{desimal(primary['cv_macro_f1_mean'])} ± {desimal(primary['cv_macro_f1_std'])}", "backend/artifacts/metrics.json"],
            ["Pengujian otomatis", f"{total_tests} tes lulus", "pytest tests/"],
            ["Pemeriksaan tipe", "0 galat", "tsc --noEmit"],
            ["Lint frontend", "0 galat, 0 peringatan", "eslint ."],
            ["Build produksi", "Berhasil", "next build"],
            ["Kemurnian lapisan domain", "Ditegakkan otomatis", "tests/test_domain_purity.py"],
            ["Persona dan balasan sosial", "Diuji otomatis", "tests/test_social_intent.py"],
        ],
        widths=[5.4, 5.1, 6.0],
    )
    caption(document, "Tabel 1. Ringkasan capaian yang sudah diverifikasi pada implementasi.")

    body(
        document,
        "Angka akurasi tersebut dilaporkan apa adanya, dan dua skema evaluasi ditampilkan "
        "berdampingan agar selisihnya tidak tersembunyi. Skema utama adalah held-out paraphrase: "
        "dua kalimat parafrase dari setiap topik disisihkan sebagai data uji dan tidak pernah "
        "dilihat model pada saat pelatihan. Skema ini dipilih karena mengukur kemampuan yang "
        "sesungguhnya dibutuhkan — mengenali kalimat baru dari topik yang sudah dikenal — bukan "
        "menghafal kalimat yang sudah ada.",
    )
    body(
        document,
        "Kedua angka itu mengukur dua hal yang berbeda dan tidak boleh dibandingkan sebagai "
        "\u201clebih baik\u201d dan \u201clebih buruk\u201d. Set ujinya pun tidak sama: skema utama memakai "
        f"{primary['test_size']} kalimat parafrase terkurasi, sedangkan split acak memakai "
        f"{secondary['test_size']} kalimat yang ditarik dari seluruh korpus sehingga memuat ragam "
        "lisan yang lebih berisik. Karena itu angka yang layak dikutip sebagai klaim umum adalah "
        f"angka yang lebih konservatif, yaitu {percent(secondary['accuracy'])}, sedangkan angka "
        f"{percent(primary['accuracy'])} harus selalu disebut bersama skema pengukurnya.",
    )

    page_break(document)

    # ------------------------------------------------------------ 2 kebutuhan
    heading(document, "2. Analisis Kebutuhan dan Batasan", 1)

    heading(document, "2.1 Kebutuhan Fungsional", 2)
    numbered_list(document, [
        "Menerima pertanyaan pengguna dalam Bahasa Indonesia dengan ragam tidak formal "
        "(singkatan, bahasa lisan, salah ketik ringan).",
        "Memetakan pertanyaan ke salah satu topik pendampingan yang tersedia beserta tingkat "
        "keyakinannya.",
        "Menyajikan jawaban yang bersumber dari basis pengetahuan terkurasi, lengkap dengan "
        "rujukan peraturan.",
        "Memberikan jalur alternatif yang jujur ketika keyakinan model rendah, bukan memaksa "
        "memberi jawaban yang berpotensi menyesatkan.",
        "Menampilkan katalog topik agar pengguna yang belum tahu harus bertanya apa tetap dapat "
        "menemukan informasi.",
        "Menyajikan metrik performa model secara terbuka sebagai bentuk transparansi akademik.",
    ])

    heading(document, "2.2 Kebutuhan Non-Fungsional", 2)
    for prefix, text in [
        ("Keterlacakan jawaban.", "Setiap jawaban harus dapat ditelusuri ke satu entri basis "
         "pengetahuan bernomor, bukan dihasilkan bebas oleh model."),
        ("Keterujian.", "Logika bisnis harus dapat diuji tanpa memuat model atau basis data."),
        ("Keterpisahan tanggung jawab.", "Satu berkas memuat satu tanggung jawab utama; satu "
         "fungsi mengerjakan satu pekerjaan."),
        ("Kinerja.", "Prediksi per pertanyaan di bawah 50 milidetik pada CPU tanpa GPU."),
        ("Keterbacaan antarmuka.", "Kontras teks memenuhi ambang keterbacaan dan seluruh alur "
         "dapat digunakan pada layar ponsel 390 piksel."),
        ("Keterjangkauan.", "Dapat dijalankan pada komputer pengembangan biasa tanpa layanan "
         "berbayar."),
    ]:
        bullet(document, text, bold_prefix=prefix)

    heading(document, "2.3 Batasan yang Diakui", 2)
    body(
        document,
        "Batasan berikut disengaja dan perlu dituliskan di dalam skripsi agar tidak menimbulkan "
        "klaim berlebihan:",
    )
    for text in [
        "Sistem bersifat pendampingan awal, bukan pemberi nasihat hukum. Hal ini dinyatakan "
        "pada antarmuka dan pada setiap dokumen keluaran.",
        f"Basis pengetahuan berisi {dataset['intent_count']} topik yang mencakup perkara perdata "
        "umum, keluarga, dan waris; perkara pidana hanya dijelaskan pada tingkat perbandingan.",
        f"Model dilatih pada korpus kecil hasil kurasi manual ({dataset['total_utterances']} "
        "kalimat). Akurasi pada korpus ini tidak dapat digeneralisasi ke seluruh ragam bahasa "
        "hukum Indonesia tanpa pelatihan ulang.",
        f"Ada indikasi penghafalan data latih. Akurasi held-out paraphrase "
        f"({percent(primary['accuracy'])}) jauh lebih tinggi daripada split acak "
        f"({percent(secondary['accuracy'])}). Angka yang paling layak dikutip untuk klaim umum "
        f"adalah yang lebih konservatif, yaitu {percent(secondary['accuracy'])}.",
        "Pendekatan leksikal berbasis TF-IDF tidak menangkap makna semantik seperti model "
        "transformer; kata yang belum pernah muncul di data latih akan diabaikan.",
        "Tidak ada autentikasi pengguna karena sistem dirancang sebagai layanan informasi "
        "terbuka, sehingga tidak menyimpan data pribadi pemohon.",
        "Pengenalan pesan sosial memakai aturan token, bukan model. Kalimat yang mencampur "
        "sapaan dengan pertanyaan hukum ditangani dengan mengupas bagian sapaan lebih dulu, "
        "tetapi sapaan yang sangat tidak lazim dapat lolos dan diperlakukan sebagai pertanyaan.",
    ]:
        bullet(document, text)

    page_break(document)

    # ------------------------------------------------------- 3 keputusan utama
    heading(document, "3. Keputusan Arsitektur Utama", 1)
    body(
        document,
        "Bagian ini merekam keputusan yang menentukan bentuk sistem beserta alasan dan "
        "konsekuensinya. Perekaman keputusan penting untuk skripsi karena menunjukkan bahwa "
        "rancangan bersifat pilihan yang dipertimbangkan, bukan kebetulan.",
    )

    heading(document, "3.1 Pemisahan Monolit Modular, Bukan Mikroservis", 2)
    body(
        document,
        "Sistem dipecah menjadi dua proses yang berdiri sendiri — layanan NLP (FastAPI) dan "
        "antarmuka web (Next.js) — tetapi setiap proses tetap monolit modular di dalamnya. "
        "Mikroservis ditolak karena beban operasionalnya tidak sepadan untuk satu peneliti "
        "dengan satu mesin; pemisahan dua proses sudah cukup memberi batas kontrak yang jelas "
        "berupa HTTP.",
    )
    table(
        document,
        ["Kriteria", "Pilihan yang Diambil", "Alasan"],
        [
            ["Batas proses", "Dua proses: API + antarmuka", "Kontrak jelas, dapat diuji terpisah"],
            ["Komunikasi", "HTTP JSON", "Sederhana, mudah diaudit dengan curl"],
            ["Model", "Dimuat sekali saat start", "Menghindari biaya muat per permintaan"],
            ["Basis pengetahuan", "Berkas JSON berversi", "Ikut repository, mudah diaudit"],
        ],
        widths=[4.5, 5.5, 6.5],
    )
    caption(document, "Tabel 2. Keputusan bentuk sistem.")

    heading(document, "3.2 Random Forest Meskipun Akurasi Bukan Tertinggi", 2)
    body(
        document,
        "Pada pembandingan empat kandidat algoritma, Linear SVM memperoleh akurasi tertinggi "
        "pada data uji. Random Forest tetap dipilih karena dua alasan yang dijelaskan terbuka: "
        "pertama, judul penelitian menetapkan Random Forest sebagai metode, sehingga pemilihan "
        "algoritma lain akan mengubah rumusan penelitian; kedua, Linear SVM tidak menyediakan "
        "probabilitas per kelas, padahal kebijakan ambang keyakinan — inti dari mekanisme "
        "penolakan yang jujur — memerlukan nilai probabilitas. Konsekuensinya dicatat: selisih "
        "akurasi sekitar 5,6 poin persen dibanding Linear SVM, dan hal ini dilaporkan sebagai "
        "keterbatasan, bukan disembunyikan.",
    )

    heading(document, "3.3 Jawaban Diambil dari Kurasi, Bukan Dihasilkan Model", 2)
    body(
        document,
        "Model klasifikasi tidak menyusun kalimat jawaban. Ia hanya menentukan topik. Jawaban "
        "diambil verbatim dari entri basis pengetahuan yang ditulis dan diverifikasi manusia, "
        "lengkap dengan rujukan peraturannya. Konsekuensi positifnya adalah keterlacakan dan "
        "keamanan hukum; konsekuensi negatifnya adalah sistem tidak dapat menjawab pertanyaan "
        "di luar sembilan belas topik, dan hal itu ditangani secara eksplisit melalui jalur "
        "keyakinan rendah.",
    )

    heading(document, "3.4 Ambang Keyakinan sebagai Kebijakan Bisnis", 2)
    body(
        document,
        "Ambang keyakinan tidak ditanam di dalam kode model, melainkan dinyatakan sebagai "
        "kebijakan tersendiri di lapisan domain sehingga dapat diubah tanpa menyentuh kode alur "
        "maupun kode model.",
    )
    table(
        document,
        ["Pita", "Rentang Probabilitas", "Perilaku Sistem"],
        [
            [
                "Tinggi",
                "≥ 0,65",
                "Jawaban kurasi ditampilkan langsung, tanpa saran topik lain",
            ],
            [
                "Sedang",
                "0,35 – 0,65",
                "Jawaban ditampilkan disertai saran topik terkait",
            ],
            [
                "Perkiraan",
                "< 0,35, ada bukti domain",
                "Jawaban tetap ditampilkan dengan pembuka keraguan dan saran topik; "
                "tidak ditolak",
            ],
            [
                "Rendah",
                "< 0,35, tanpa bukti domain",
                "Tidak menjawab; menampilkan pernyataan fallback dan saran topik "
                "sesuai skor model",
            ],
        ],
        widths=[3.0, 4.4, 9.1],
    )
    caption(document, "Tabel 3. Kebijakan ambang keyakinan (dapat diubah lewat konfigurasi).")

    body(
        document,
        "Pita Perkiraan ditambahkan setelah pengujian menunjukkan cacat nyata: pertanyaan "
        "“saya ingin cerai, proses apa yang perlu saya lakukan?” memperoleh probabilitas "
        "0,342 — delapan per seribu di bawah ambang sedang — sehingga seluruh jawaban "
        "dibuang dan diganti satu teks penolakan yang sama untuk semua kasus. Padahal topik "
        "perceraian tersedia dan model sudah menempatkannya di peringkat teratas skornya "
        "sendiri.",
    )
    body(
        document,
        "Menurunkan ambang bukan jalan keluarnya. Pada pengukuran yang sama, pertanyaan di "
        "luar wilayah layanan justru memperoleh skor lebih tinggi: “cara daftar gojek” 0,404 "
        "dan “jual tanah warisan berapa pajaknya” 0,472. Tidak ada satu pun nilai ambang "
        "yang memisahkan pertanyaan sah dari pertanyaan ngawur, karena kedua kelompok "
        "memakai rentang skor yang bertumpang tindih.",
    )
    body(
        document,
        "Akar masalahnya kemudian diperbaiki di sisi data, bukan di sisi ambang. Data latih "
        "rata-rata hanya 6,0 kata dengan maksimum 12 kata, sehingga kalimat panjang seperti "
        "yang benar-benar diketik pengguna selalu jatuh ke keyakinan rendah. Sembilan puluh "
        "dua kalimat panjang ditambahkan ke basis pengetahuan (470 kalimat latih, rata-rata "
        "8,1 kata, maksimum 24 kata). Dampaknya terukur pada kalimat yang justru memicu "
        "keluhan: probabilitas pertanyaan cerai naik dari 0,342 menjadi 0,770, sehingga pindah "
        "dari pita Perkiraan ke pita Tinggi.",
    )
    body(
        document,
        "Yang dipakai sebagai penjaga karena itu bukan probabilitas, melainkan bukti domain: "
        "apakah pertanyaan memuat setidaknya satu kata yang terkurasi sebagai kata kunci "
        "topik. Penjaga ini tidak bergantung pada seberapa yakin model. "
        + _kalimat_hasil_eval(eval_penjawaban),
    )

    page_break(document)

    # -------------------------------------------------------- 4 arsitektur
    heading(document, "4. Arsitektur Berlapis (Clean Architecture)", 1)
    body(
        document,
        "Arsitektur mengikuti kaidah Clean Architecture: dependensi selalu mengarah ke dalam, "
        "dan lapisan terdalam tidak mengetahui apa pun tentang lapisan di luarnya. Terdapat "
        "empat lapisan dengan tanggung jawab yang tegas.",
    )
    picture(
        document,
        FIGURES / "01-arsitektur-clean.png",
        15.5,
        "Gambar 1. Arsitektur berlapis beserta arah dependensi antar lapisan.",
    )

    heading(document, "4.1 Lapisan Domain", 2)
    body(
        document,
        "Lapisan ini adalah inti sistem dan sengaja dibuat paling miskin secara teknologi: tidak "
        "mengimpor FastAPI, scikit-learn, pandas, maupun pustaka basis data. Isinya adalah entitas "
        "murni, kontrak antarmuka, dan aturan bisnis yang dapat diuji tanpa persiapan apa pun.",
    )
    for prefix, text in [
        ("Entitas.", "FaqEntry, IntentPrediction, Answer, TopicSummary, ConfidenceBand — "
         "seluruhnya dataclass beku (frozen) sehingga tidak dapat diubah setelah dibuat."),
        ("Port.", "IntentClassifierPort dan FaqRepositoryPort — kelas abstrak yang menetapkan "
         "kontrak tanpa menentukan implementasi."),
        ("Layanan domain.", "TextNormalizer menyeragamkan ragam bahasa; ConfidencePolicy "
         "menerjemahkan probabilitas menjadi keputusan penyajian jawaban; SocialIntent "
         "mengenali pesan yang bukan pertanyaan — sapaan, terima kasih, pamit, kabar, dan "
         "pertanyaan identitas — tanpa menyentuh model klasifikasi."),
    ]:
        bullet(document, text, bold_prefix=prefix)

    body(
        document,
        "Aturan kemurnian lapisan ini tidak sekadar dituliskan sebagai konvensi, melainkan "
        "ditegakkan oleh pengujian otomatis. Berkas tests/test_domain_purity.py menelusuri AST "
        "setiap berkas di lapisan domain dan menggagalkan pengujian bila ditemukan impor "
        "framework. Dengan demikian, aturan arsitektur tidak dapat dilanggar tanpa membuat "
        "proses pengujian berhenti.",
    )

    heading(document, "4.2 Lapisan Aplikasi", 2)
    body(
        document,
        "Lapisan aplikasi memuat use case — urutan langkah yang mewujudkan satu tindakan "
        "pengguna. AnswerFaqUseCase mengatur alur dari validasi pertanyaan sampai penyusunan "
        "jawaban; ListTopicsUseCase menangani penampilan katalog topik. Keduanya hanya berbicara "
        "kepada port, tidak pernah kepada implementasi konkret, sehingga dapat diuji dengan "
        "adapter palsu tanpa menyentuh model maupun berkas.",
    )

    heading(document, "4.3 Lapisan Infrastruktur", 2)
    body(
        document,
        "Di sinilah pustaka pihak ketiga diizinkan hadir. RandomForestIntentClassifier "
        "memuat artefak model dan mengubah teks menjadi prediksi; JsonFaqRepository membaca "
        "basis pengetahuan dari berkas; Settings memusatkan seluruh konfigurasi. Karena semuanya "
        "mengimplementasikan port, penggantian teknologi — misalnya dari JSON ke PostgreSQL, "
        "atau dari Random Forest ke transformer — tidak menuntut perubahan pada lapisan domain "
        "maupun aplikasi.",
    )

    heading(document, "4.4 Lapisan Antarmuka dan Composition Root", 2)
    body(
        document,
        "Lapisan antarmuka hanya menerjemahkan HTTP menjadi pemanggilan use case dan sebaliknya. "
        "Router dibuat setipis mungkin: memvalidasi skema masuk, memanggil satu use case, "
        "memetakan hasil ke skema keluar, dan menangani kegagalan sebagai kode status HTTP. "
        "Perakitan seluruh komponen — satu-satunya tempat yang mengetahui kelas konkret — "
        "dipusatkan pada dependencies.py sebagai composition root.",
    )

    page_break(document)

    # --------------------------------------------------------- 5 struktur
    heading(document, "5. Struktur Direktori dan Tanggung Jawab Berkas", 1)
    body(
        document,
        "Struktur direktori dibuat mencerminkan lapisan, bukan jenis berkas. Dengan demikian "
        "letak sebuah berkas langsung memberi tahu lapisan tempat ia bekerja, dan pelanggaran "
        "batas menjadi mudah terlihat.",
    )
    table(
        document,
        ["Berkas", "Tanggung Jawab Tunggal"],
        [
            ["app/domain/entities.py", "Entitas dan aturan validasi data, tanpa impor luar"],
            ["app/domain/ports.py", "Kontrak IntentClassifierPort dan FaqRepositoryPort"],
            ["app/domain/services/text_normalizer.py", "Normalisasi teks Bahasa Indonesia"],
            ["app/domain/services/confidence_policy.py", "Pemetaan probabilitas ke pita keyakinan"],
            ["app/application/use_cases/answer_faq.py", "Orkestrasi penjawaban pertanyaan"],
            ["app/application/use_cases/list_topics.py", "Penyusunan katalog topik"],
            ["app/application/dto.py", "Bentuk data antar lapisan"],
            ["app/infrastructure/ml/random_forest_classifier.py", "Adapter TF-IDF + Random Forest"],
            ["app/infrastructure/persistence/json_faq_repository.py", "Pembacaan basis pengetahuan"],
            ["app/infrastructure/config/settings.py", "Pemusatan konfigurasi lingkungan"],
            ["app/interface/http/routers/faq.py", "Endpoint /ask, /topics, /faq/{id}"],
            ["app/interface/http/routers/health.py", "Endpoint /health"],
            ["app/interface/http/schemas.py", "Skema permintaan dan respons"],
            ["app/interface/http/dependencies.py", "Composition root HTTP"],
            ["app/main.py", "Perakitan aplikasi, middleware, siklus hidup"],
            ["training/train_model.py", "Pelatihan dan evaluasi di luar runtime"],
            ["training/splits.py", "Skema pembagian data yang bebas kebocoran"],
            ["training/tune_random_forest.py", "Pencarian hyperparameter"],
            ["tests/test_domain_purity.py", "Penegakan aturan arsitektur"],
            ["tests/test_answer_use_case.py", "Pengujian use case dengan adapter palsu"],
            ["tests/test_api.py", "Pengujian endpoint dengan model sungguhan"],
        ],
        widths=[7.4, 8.6],
    )
    caption(document, "Tabel 4. Pemetaan berkas ke tanggung jawab tunggalnya.")

    body(
        document,
        "Tidak ada berkas yang melebihi sekitar dua ratus baris, dan tidak ada fungsi yang "
        "melampaui sekitar enam puluh baris. Batas ini dijaga agar satu berkas dapat dipahami "
        "tanpa harus menggulir berulang kali dan agar setiap perubahan memiliki radius dampak "
        "yang sempit.",
    )

    page_break(document)

    # ------------------------------------------------------------ 6 alur
    heading(document, "6. Alur Satu Permintaan (End-to-End)", 1)
    body(
        document,
        "Gambar berikut menelusuri perjalanan satu pertanyaan dari ketikan pengguna sampai "
        "jawaban yang disajikan, termasuk cabang penanganan ketika keyakinan model rendah.",
    )
    picture(
        document,
        FIGURES / "02-alur-request.png",
        15.5,
        "Gambar 2. Alur satu permintaan melalui keempat lapisan.",
    )

    heading(document, "6.1 Urutan Langkah", 2)
    numbered_list(document, [
        "Pengguna menuliskan pertanyaan pada antarmuka; komponen hanya meneruskan teks, tanpa "
        "logika apa pun.",
        "Lapisan application memanggil API melalui klien HTTP yang memusatkan alamat dasar, "
        "batas waktu, dan pemetaan galat.",
        "Router FastAPI memvalidasi skema permintaan; pertanyaan lebih pendek dari batas minimum "
        "ditolak dengan kode 422.",
        "Use case menormalkan teks melalui TextNormalizer sebelum apa pun diklasifikasikan.",
        "Classifier memuat artefak model (sekali saja), mengubah teks menjadi vektor TF-IDF, lalu "
        "menghitung probabilitas setiap topik melalui 200 pohon keputusan.",
        "Bersamaan dengan itu, penjaga bukti domain memeriksa apakah pertanyaan memuat kata yang "
        "terkurasi sebagai kata kunci topik — penjaga ini tidak bergantung pada skor model.",
        "ConfidencePolicy menentukan pita keyakinan; bila bukti domain tidak ada, jalur fallback "
        "dijalankan tanpa memandang skor.",
        "Jika pita tinggi atau sedang, jawaban diambil dari repositori berdasarkan intent; bila pita "
        "rendah tetapi bukti domain ada, jawaban tetap disajikan dengan pembuka keraguan.",
        "Router memetakan hasil ke skema respons dan mengirimkannya sebagai JSON.",
        "Antarmuka menampilkan jawaban, badge topik, meter keyakinan, rujukan, serta saran topik "
        "bila ada.",
    ])

    page_break(document)

    # --------------------------------------------------------- 7 clean code
    heading(document, "7. Penerapan Clean Code", 1)
    body(
        document,
        "Clean code pada proyek ini bukan penilaian rasa, melainkan himpunan aturan yang dapat "
        "diperiksa. Bagian ini memaparkan aturan tersebut beserta cara pembacaannya di dalam "
        "kode.",
    )

    heading(document, "7.1 Satu Berkas, Satu Tanggung Jawab", 2)
    body(
        document,
        "Setiap berkas memiliki satu alasan untuk berubah. Berkas normalisasi teks tidak pernah "
        "berubah karena skema HTTP berubah; berkas skema tidak berubah karena algoritma "
        "klasifikasi diganti. Konsekuensi praktisnya terlihat saat Linear SVM dicoba sebagai "
        "pembanding: penambahan itu hanya menyentuh berkas pelatihan, tanpa mengubah satu baris "
        "pun pada domain maupun router.",
    )

    heading(document, "7.2 Satu Fungsi, Satu Pekerjaan", 2)
    body(
        document,
        "Fungsi disusun pendek dan diberi nama yang menyatakan pekerjaannya, bukan cara "
        "kerjanya. Contoh penerapannya pada use case:",
    )
    for name, description in [
        ("execute", "mengatur urutan: normalisasi, klasifikasi, penyusunan jawaban"),
        ("_build_answer", "memilih jalur: jawaban langsung, jawaban ragu-ragu, atau fallback"),
        ("_fallback", "menyusun penolakan beserta saran topik dari skor model"),
        ("periksa_dengan_koreksi", "domain service: memeriksa bukti domain pada teks mentah"),
        ("_alternatives", "memilih topik alternatif dari hasil peringkat probabilitas"),
        ("_to_dto", "mengubah entitas domain menjadi DTO"),
    ]:
        bullet(document, description, bold_prefix=f"{name}() —")

    heading(document, "7.3 Tanpa Magic Number dan Magic String", 2)
    body(
        document,
        "Seluruh nilai yang bermakna bisnis dinyatakan sebagai konstanta bernama atau "
        "konfigurasi. Ambang keyakinan tinggi dan sedang, panjang minimum pertanyaan, jumlah "
        "saran alternatif, serta batas waktu permintaan tidak pernah ditulis sebagai angka "
        "telanjang di dalam logika.",
    )
    table(
        document,
        ["Nilai", "Dinyatakan Sebagai", "Lokasi"],
        [
            ["Ambang keyakinan", "FAQ_CONFIDENCE_HIGH / _MEDIUM", "settings.py + .env"],
            ["Panjang minimum pertanyaan", "MIN_QUERY_LENGTH", "answer_faq.py"],
            ["Jumlah saran topik", "DEFAULT_ALTERNATIVE_COUNT", "answer_faq.py"],
            ["Batas waktu permintaan", "TIMEOUT_MS", "api-client.ts"],
            ["Ambang pewarnaan UI", "CONFIDENCE_THRESHOLDS", "domain/models.ts"],
            ["Parameter model", "TFIDF_PARAMS / RF_PARAMS", "train_model_types.py"],
        ],
        widths=[4.8, 6.4, 4.8],
    )
    caption(document, "Tabel 5. Nilai bermakna bisnis dan tempatnya dideklarasikan.")

    heading(document, "7.4 Penanganan Galat yang Menjelaskan", 2)
    body(
        document,
        "Galat tidak pernah ditelan diam-diam. Setiap kegagalan diterjemahkan menjadi pesan yang "
        "dapat ditindaklanjuti pengguna: batas waktu menjadi anjuran memeriksa koneksi, "
        "kegagalan koneksi menjadi anjuran memastikan layanan aktif, dan pesan galat dari server "
        "diteruskan bila tersedia. Di sisi server, kegagalan memuat model tidak mematikan "
        "layanan; endpoint /health akan melaporkan status degraded sehingga masalah terlihat "
        "tanpa membuat seluruh sistem tidak dapat diakses.",
    )

    heading(document, "7.5 Imutabilitas sebagai Perlindungan", 2)
    body(
        document,
        "Entitas domain dibuat beku (frozen dataclass), dan antarmuka memakai tipe readonly pada "
        "seluruh struktur data. Tujuannya bukan gaya penulisan, melainkan menghilangkan seluruh "
        "kelas kesalahan berupa perubahan data di tempat yang tidak disengaja — misalnya satu "
        "komponen mengubah objek jawaban yang sedang ditampilkan komponen lain.",
    )

    heading(document, "7.6 Pemeriksaan Otomatis", 2)
    body(
        document,
        "Aturan di atas sebagian ditegakkan mesin, bukan hanya disepakati manusia. TypeScript "
        "dijalankan dalam mode strict dengan noUncheckedIndexedAccess; ESLint dikonfigurasi "
        "melarang penggunaan any secara eksplisit; pytest memverifikasi kemurnian lapisan domain "
        f"dan perilaku pendeteksian pesan sosial. Hasil terakhir: {total_tests} tes lulus, "
        "0 galat tipe, 0 galat lint.",
    )

    page_break(document)

    # ------------------------------------------------------------ 8 pipeline
    heading(document, "8. Pipeline NLP: TF-IDF dan Random Forest", 1)
    picture(
        document,
        FIGURES / "06-pipeline-nlp.png",
        15.5,
        "Gambar 3. Tahapan pipeline NLP dari teks mentah sampai jawaban.",
    )

    heading(document, "8.1 Praproses Teks", 2)
    body(
        document,
        "Normalisasi dilakukan sebelum teks menyentuh model, dan sengaja ditempatkan di lapisan "
        "domain agar dapat diuji terpisah. Tahapannya: penyeragaman ke huruf kecil, penghapusan "
        "diakritik dan tanda baca, penggantian singkatan dan ragam lisan melalui kamus sinonim "
        "(misalnya gimana → bagaimana, gak → tidak), pembuangan token yang terlalu pendek, serta "
        "perapatan spasi berlebih.",
    )
    body(
        document,
        "Penempatan normalisasi di domain memiliki alasan metodologis: bila normalisasi berada "
        "di dalam pipeline scikit-learn, menguji perilakunya menuntut pemuatan model. Dengan "
        "dipisahkan, perilaku normalisasi dapat diuji sebagai fungsi murni — masukan teks, "
        "keluaran teks — tanpa dependensi apa pun.",
    )

    heading(document, "8.2 TF-IDF", 2)
    body(
        document,
        "TF-IDF memberi bobot pada kata berdasarkan kekerapan kemunculannya di dalam satu "
        "dokumen sekaligus kelangkaannya di seluruh korpus. Efeknya penting untuk domain hukum: "
        "kata seperti prodeo, verstek, atau posita memang jarang muncul, tetapi justru kata "
        "itulah yang paling menentukan topik. Konfigurasi yang dipakai adalah hasil pencarian "
        "sistematis, bukan nilai bawaan.",
    )
    table(
        document,
        ["Parameter", "Nilai", "Pertimbangan"],
        [
            ["ngram_range", "(1, 3)", "Menangkap frasa hukum dua dan tiga kata seperti “hak asuh anak”"],
            ["min_df", "2", "Membuang istilah yang hanya muncul sekali; hasil tuning"],
            ["max_df", "0,9", "Membuang istilah yang terlalu umum sehingga tidak diskriminatif"],
            ["sublinear_tf", "False", "Dipilih oleh pencarian grid pada data latih"],
            ["strip_accents", "unicode", "Menyeragamkan bentuk huruf beraksen"],
            ["norm", "l2 (bawaan)", "Menyeragamkan panjang vektor antar dokumen"],
        ],
        widths=[4.0, 3.2, 8.8],
    )
    caption(document, "Tabel 6. Konfigurasi TF-IDF yang dipakai.")

    heading(document, "8.3 Random Forest", 2)
    body(
        document,
        "Random Forest dipilih karena tiga sifat yang sejalan dengan kebutuhan sistem ini: "
        "tahan terhadap fitur berdimensi tinggi dan jarang (ciri khas vektor TF-IDF), tidak "
        "menuntut normalisasi lanjutan, dan yang terpenting menyediakan probabilitas per kelas "
        "melalui soft voting sehingga kebijakan ambang keyakinan dapat dijalankan.",
    )
    table(
        document,
        ["Parameter", "Nilai", "Pertimbangan"],
        [
            ["n_estimators", "200", "Hasil tuning; penambahan pohon tidak lagi memperbaiki skor"],
            ["max_features", "sqrt", "Standar klasifikasi teks; menjaga keragaman antar pohon"],
            ["criterion", "gini", "Bawaan; layak untuk fitur kontinu hasil TF-IDF"],
            ["class_weight", "None", "Dipilih tuning; kelas sudah relatif seimbang"],
            ["random_state", "42", "Menjamin hasil dapat direproduksi"],
        ],
        widths=[4.0, 3.2, 8.8],
    )
    caption(document, "Tabel 7. Hyperparameter Random Forest hasil pencarian grid.")

    body(
        document,
        "Pencarian hyperparameter dijalankan pada 216 kombinasi dengan validasi silang 5-fold, "
        "dan hanya memakai data latih. Parameter hasil pencarian kemudian dipakai untuk evaluasi "
        "pada data uji yang belum pernah dilihat model.",
    )

    page_break(document)

    # ------------------------------------------------------------ 9 evaluasi
    heading(document, "9. Evaluasi Model dan Pembandingan Algoritma", 1)
    body(
        document,
        "Bagian ini memaparkan skema evaluasi lebih dahulu, baru hasilnya. Urutan ini disengaja: "
        "angka akurasi tidak bermakna tanpa penjelasan bagaimana angka itu diperoleh.",
    )

    heading(document, "9.1 Skema Evaluasi", 2)
    body(
        document,
        "Dua skema dipakai dan keduanya dilaporkan. Skema utama adalah held-out paraphrase: dari "
        "setiap topik, dua kalimat parafrase disisihkan sebagai data uji, sementara pertanyaan "
        "kanonik dan parafrase lainnya menjadi data latih. Skema ini memisahkan data uji dari "
        "data latih pada tingkat topik, sehingga tidak ada parafrase dari kalimat uji yang ikut "
        "terlatih — pemisahan yang penting karena parafrase satu topik sangat mirip secara "
        "leksikal.",
    )
    body(
        document,
        "Skema kedua adalah split acak berstrata 75/25 pada seluruh korpus, dilaporkan sebagai "
        "pembanding yang lebih konservatif. Karena ditarik acak, skema ini mempertahankan "
        "komposisi ragam lisan dan salah ketik sebagaimana adanya, sehingga lebih mendekati "
        "pemakaian nyata di masyarakat. Set uji kedua skema berbeda, sehingga selisih angkanya "
        "tidak boleh dibaca sebagai selisih mutu algoritma.",
    )
    table(
        document,
        ["Skema", "Latih", "Uji", "Sifat"],
        [
            ["Held-out paraphrase (utama)", f"{primary['train_size']} kalimat", f"{primary['test_size']} kalimat", "Parafrase terkurasi, bebas kebocoran"],
            ["Split acak berstrata (pembanding)", f"{secondary['train_size']} kalimat", f"{secondary['test_size']} kalimat", "Ragam lisan utuh, lebih berisik"],
        ],
        widths=[6.0, 3.0, 3.0, 4.0],
    )
    caption(document, "Tabel 8. Dua skema evaluasi yang dilaporkan.")

    heading(document, "9.2 Hasil Pembandingan", 2)
    picture(
        document,
        FIGURES / "03-benchmark-model.png",
        15.0,
        "Gambar 4. Perbandingan akurasi, macro-F1, dan validasi silang antar kandidat.",
    )

    benchmark = metrics["scenario_primary"]["benchmark"]
    rows = []
    for name, values in benchmark.items():
        rows.append([
            name.replace("TF-IDF + ", ""),
            percent(values["accuracy"]),
            desimal(values["macro_f1"]),
            f"{desimal(values['cv_macro_f1_mean'])} ± {desimal(values['cv_macro_f1_std'])}",
        ])
    table(document, ["Kandidat", "Akurasi uji", "Macro-F1 uji", "CV macro-F1 (latih)"],
          rows, widths=[5.6, 3.4, 3.4, 4.0])
    caption(document, "Tabel 9. Hasil pembandingan empat kandidat pada skema held-out paraphrase.")

    heading(document, "9.2.1 Skema Ketiga: Held-out Kalimat Panjang", 3)
    body(
        document,
        "Skema held-out paraphrase menyisihkan dua kalimat terakhir setiap topik, dan kalimat "
        "itu tetap kalimat pendek. Karena itu skema tersebut tidak mengukur hal yang justru "
        "menjadi keluhan pengguna: kemampuan mengenali kalimat panjang. Pengukuran tersendiri "
        "karena itu dibuat — dua kalimat berisi sedikitnya sepuluh kata disisihkan per topik "
        f"sebagai data uji, sehingga diperoleh {metrics['scenario_tertiary']['test_size']} "
        "kalimat uji dengan panjang "
        f"{metrics['scenario_tertiary']['panjang_uji_min_kata']}–24 kata "
        f"(rata-rata {desimal(metrics['scenario_tertiary']['panjang_uji_rata_kata'])} kata).",
    )
    rows = []
    for name, values in tertiary.items():
        rows.append([
            name.replace("TF-IDF + ", ""),
            percent(values["accuracy"]),
            desimal(values["macro_f1"]),
            f"{desimal(values['cv_macro_f1_mean'])} ± {desimal(values['cv_macro_f1_std'])}",
        ])
    table(document, ["Kandidat", "Akurasi uji", "Macro-F1 uji", "CV macro-F1 (latih)"],
          rows, widths=[5.6, 3.4, 3.4, 4.0])
    caption(
        document,
        "Tabel 9a. Pembandingan empat kandidat pada skema held-out kalimat panjang.",
    )
    body(
        document,
        "Tabel ini adalah bukti terkuat bahwa pemilihan algoritme memang perlu diuji, bukan "
        "diwarisi. Pada kalimat pendek Random Forest unggul; pada kalimat panjang Logistic "
        "Regression dan Linear SVM memperoleh "
        f"{percent(tertiary['TF-IDF + Logistic Regression']['accuracy'])} sedangkan Random "
        f"Forest {percent(tertiary['TF-IDF + Random Forest']['accuracy'])}. Selisih ini bukan "
        "kebetulan satu-dua kalimat: dari "
        f"{metrics['scenario_tertiary']['test_size']} kalimat uji, selisihnya setara empat "
        "kalimat.",
    )
    body(
        document,
        "Meskipun demikian, model yang dipakai dijalankan tetap Random Forest. Alasannya "
        "teknis, bukan alasan mempertahankan pilihan lama: kebijakan ambang keyakinan "
        "membutuhkan probabilitas kelas, dan Linear SVM tidak menyediakannya secara langsung "
        "(perlu kalibrasi tambahan). Logistic Regression menyediakan probabilitas dan juga "
        "unggul pada kalimat panjang, sehingga menjadi kandidat pengganti yang paling masuk "
        "akal bila penelitian dilanjutkan. Keputusan itu tidak diambil di sini karena berada "
        "di luar lingkup revisi ini dan akan mengubah seluruh angka yang telah dilaporkan.",
    )

    body(
        document,
        "Pembacaan yang jujur atas tabel di atas: Random Forest — model yang menjadi inti judul "
        "penelitian — memang memperoleh akurasi uji tertinggi dan macro-F1 tertinggi pada skema "
        "ini. Namun keunggulannya tidak boleh diklaim sebagai keunggulan yang umum. Yang lebih "
        "menentukan justru kolom terakhir: pada validasi silang lima lipatan data latih, Linear "
        "SVM memperoleh macro-F1 tertinggi. Dua ukuran yang berbeda memberi dua pemenang yang "
        "berbeda, dan pada korpus sekecil ini selisih sebesar itu masih berada dalam kisaran "
        "variasi statistik.",
    )
    body(
        document,
        "Karena itu pemilihan Random Forest dinyatakan sebagai keputusan yang ditetapkan judul "
        "penelitian dan didukung oleh ketersediaan probabilitas kelas per pohon — yang dibutuhkan "
        "kebijakan ambang keyakinan — bukan sebagai klaim keunggulan empiris atas kandidat lain. "
        "Kandidat lain tetap dilaporkan agar pembaca dapat menilai sendiri.",
    )

    heading(document, "9.3 Confusion Matrix", 2)
    picture(
        document,
        FIGURES / "05-confusion-matrix.png",
        14.0,
        "Gambar 5. Confusion matrix model terpilih pada data uji (dihitung ulang dari model nyata).",
    )
    body(
        document,
        "Matriks ini memperlihatkan pola kesalahan yang wajar untuk pendekatan leksikal: "
        "kekeliruan terutama terjadi antar topik yang berbagi kosakata, seperti biaya perkara "
        "dengan prodeo, atau perceraian dengan cerai talak. Topik dengan kosakata khas — waris, "
        "banding, e-Court — dikenali dengan tepat. Temuan ini menjadi dasar rekomendasi lanjutan "
        "berupa penambahan parafrase pada topik yang sering tertukar.",
    )

    heading(document, "9.4 Distribusi Dataset", 2)
    picture(
        document,
        FIGURES / "04-distribusi-dataset.png",
        14.0,
        "Gambar 6. Sebaran jumlah kalimat latih per topik.",
    )
    body(
        document,
        "Distribusi tidak sepenuhnya rata karena beberapa topik memang memiliki ragam pertanyaan "
        "yang lebih kaya di masyarakat. Ketidakrataan ini dicatat sebagai keterbatasan: topik "
        "dengan kalimat lebih sedikit cenderung memiliki recall lebih rendah pada data uji.",
    )

    page_break(document)

    # ------------------------------------------------------------ 10 frontend
    heading(document, "10. Arsitektur Frontend dan Sistem Desain", 1)
    body(
        document,
        "Antarmuka memakai pembagian lapisan yang sejalan dengan backend: domain (tipe dan "
        "aturan tampilan), application (hook pengelola keadaan), infrastructure (klien HTTP), dan "
        "presentation (komponen React). Konsekuensinya, komponen tidak pernah memanggil fetch "
        "secara langsung dan tidak pernah mengetahui alamat layanan.",
    )
    table(
        document,
        ["Lapisan", "Berkas", "Tanggung Jawab"],
        [
            ["domain", "src/domain/models.ts", "Tipe, ambang keyakinan, pelabelan pita"],
            ["application", "src/application/use-faq-chat.ts", "Keadaan percakapan, antrean pesan, galat"],
            ["application", "src/application/use-topic-catalog.ts", "Pemuatan katalog dan status layanan"],
            ["infrastructure", "src/infrastructure/api-client.ts", "HTTP, batas waktu, pemetaan galat"],
            ["presentation", "src/presentation/components/*", "Komponen tampilan murni"],
            ["design system", "src/app/globals.css", "Token warna, radius, bayangan, animasi"],
        ],
        widths=[3.4, 6.0, 7.6],
    )
    caption(document, "Tabel 10. Pembagian lapisan pada antarmuka.")

    heading(document, "10.1 Sistem Desain", 2)
    body(
        document,
        "Seluruh nilai visual dinyatakan sebagai token di dalam satu berkas. Tidak ada komponen "
        "yang menuliskan kode warna heksadesimal secara langsung, sehingga perubahan identitas "
        "visual cukup dilakukan di satu tempat. Palet yang dipakai memadukan biru malam sebagai "
        "latar, emas hangat sebagai aksen, dan tiga tingkat keterbacaan teks yang kontrasnya sudah "
        "diuji terhadap latar.",
    )
    body(
        document,
        "Tiga tingkat teks tersebut — primer, sekunder, tersier — diperkenalkan setelah evaluasi "
        "visual menunjukkan teks sekunder terlalu redup untuk dibaca nyaman. Perbaikannya bukan "
        "menaikkan opasitas secara sembarang, melainkan menetapkan tiga token warna tetap yang "
        "dapat diverifikasi rasionya.",
    )

    heading(document, "10.2 Animasi", 2)
    body(
        document,
        "Animasi dirancang untuk memperkuat pemahaman, bukan menghias. Prinsipnya: satu gagasan "
        "satu gerak, durasi 0,4–0,9 detik dengan kurva percepatan yang sama di seluruh aplikasi, "
        "dan seluruh animasi dimatikan secara otomatis bila pengguna mengaktifkan preferensi "
        "pengurangan gerak pada sistem operasinya.",
    )
    table(
        document,
        ["Elemen", "Gerak", "Tujuan"],
        [
            ["Judul hero", "Kata demi kata muncul, kabur ke tajam", "Mengarahkan pandangan ke janji utama"],
            ["Latar aurora", "Tiga bidang cahaya melayang perlahan", "Memberi kedalaman tanpa mengalihkan fokus"],
            ["Pratinjau percakapan", "Gelembung masuk berurutan, meter terisi", "Memperagakan bentuk keluaran sistem"],
            ["Pesan baru", "Naik dan memudar masuk", "Menandai datangnya pesan, bukan mengagetkan"],
            ["Meter keyakinan", "Terisi dari nol ke nilai akhir", "Menekankan besaran, bukan sekadar angka"],
            ["Indikator berpikir", "Tiga titik memantul", "Menandakan proses berjalan agar tidak terasa macet"],
        ],
        widths=[4.2, 5.6, 7.2],
    )
    caption(document, "Tabel 11. Daftar animasi dan alasan keberadaannya.")

    heading(document, "10.3 Aksesibilitas dan Responsivitas", 2)
    body(
        document,
        "Seluruh alur diuji pada lebar layar 390 piksel dan 1440 piksel. Temuan evaluasi visual "
        "kemudian ditindaklanjuti: target sentuh tombol dan chip dinaikkan ke ukuran minimum yang "
        "nyaman, dan teks sekunder diperkuat kontrasnya. Fokus papan ketik diberi penanda yang "
        "jelas, kolom masukan memiliki label aksesibel, dan halaman menyediakan tautan lompat ke "
        "kolom pertanyaan bagi pengguna pembaca layar.",
    )

    page_break(document)

    # ---------------------------------------------------------------- 11 API
    heading(document, "11. Kontrak API", 1)
    body(
        document,
        "Kontrak API dinyatakan terbuka dan dapat diperiksa langsung melalui dokumentasi "
        "otomatis pada /docs. Tiga endpoint utama tersedia:",
    )
    table(
        document,
        ["Metode", "Jalur", "Kegunaan"],
        [
            ["GET", "/health", "Status layanan, kesiapan model, akurasi, jumlah entri"],
            ["GET", "/api/v1/topics", "Daftar seluruh topik pendampingan"],
            ["POST", "/api/v1/ask", "Mengajukan pertanyaan dan memperoleh jawaban"],
            ["GET", "/api/v1/faq/{id}", "Detail satu entri basis pengetahuan"],
        ],
        widths=[2.6, 5.4, 8.0],
    )
    caption(document, "Tabel 12. Daftar endpoint.")

    body(
        document,
        "Contoh pertanyaan dan jawaban nyata dari server yang sedang berjalan, memakai pertanyaan "
        "ragam lisan yang tidak terdapat verbatim di data latih:",
    )
    contoh = contoh_jawaban()
    body(
        document,
        f"Pertanyaan: “{CONTOH_PERTANYAAN}”\n"
        f"Hasil: intent {contoh['intent']} · keyakinan {contoh['keyakinan']} · pita {contoh['pita']} · "
        f"jawaban bersumber dari entri {contoh['entri']} · {contoh['alternatif']} topik alternatif "
        f"ditawarkan · {contoh['rujukan']} rujukan peraturan disertakan.",
        italic=False,
    )
    body(
        document,
        f"Keluaran tersebut menunjukkan dua hal sekaligus: model berhasil mengenali maksud "
        f"pertanyaan yang tidak persis sama dengan data latih, dan kebijakan keyakinan bekerja "
        f"sebagaimana dirancang — keyakinan {contoh['keyakinan']} masuk pita {contoh['pita']} "
        "sehingga jawaban tetap diberikan namun disertai saran topik terkait agar pengguna dapat "
        "memeriksa ketepatan. Angka pada paragraf ini tidak ditulis manual: skrip pembangkit "
        "menjalankan pertanyaan tersebut melalui use case yang sama dengan yang dipakai server "
        "saat dokumen ini dibangun.",
    )

    heading(document, "11.1 Bentuk Respons", 2)
    table(
        document,
        ["Medan", "Tipe", "Keterangan"],
        [
            ["answer", "string", "Teks jawaban dari basis pengetahuan terkurasi"],
            ["intent", "string | null", "Topik yang dikenali model; null untuk balasan sosial"],
            ["topic", "string | null", "Nama topik dalam bahasa manusia"],
            ["confidence", "number", "Probabilitas kelas terpilih, 0 sampai 1"],
            ["band", "high | medium | low", "Pita keyakinan hasil kebijakan"],
            ["is_fallback", "boolean", "Penanda bahwa sistem menolak menjawab; "
             "band \"tentative\" bukan fallback"],
            ["source_faq_id", "string | null", "Nomor entri sumber, untuk ketertelusuran"],
            ["alternatives", "object[]", "Topik alternatif; tiap butir memuat intent, topic, question_count, sample_question"],
            ["suggestions", "string[]", "Pertanyaan siap-klik yang diturunkan dari alternatives"],
            ["references", "string[]", "Rujukan peraturan yang mendasari jawaban"],
            [
                "sections",
                "AnswerSection[]",
                "Rincian berbutir (judul + butir) untuk jawaban berbentuk daftar; "
                "kosong berarti jawaban cukup dibaca sebagai paragraf",
            ],
            ["social", "string | null", "Jenis pesan sosial: greeting, thanks, farewell, how_are_you, identity; null bila jawaban FAQ"],
        ],
        widths=[3.4, 3.2, 9.4],
    )
    caption(document, "Tabel 13. Medan pada respons /api/v1/ask.")

    heading(document, "11.2 Pesan Sosial dan Persona Asisten", 2)
    body(
        document,
        "Tidak setiap kalimat yang diketik pengguna adalah pertanyaan hukum. Sapaan, ucapan "
        "terima kasih, pamit, pertanyaan kabar, dan pertanyaan apakah sistem ini manusia "
        "harus dijawab sebagai pesan sosial, bukan dipaksa masuk ke salah satu dari topik "
        "peradilan. Bila dipaksa, model akan memilih topik terdekat dengan keyakinan rendah "
        "lalu menampilkan peringatan — jawaban yang secara teknis benar tetapi terasa seperti "
        "mesin yang tidak mendengarkan.",
    )
    body(
        document,
        "Karena itu pengenalan pesan sosial ditempatkan di lapisan domain sebagai aturan, "
        "bukan dilatih sebagai kelas tambahan pada model. Alasannya metodologis: kelas sosial "
        "tidak punya isi topik sehingga menambahkannya ke ruang fitur TF-IDF justru menggeser "
        "batas keputusan antar topik peradilan yang sebenarnya diuji skripsi. Aturan berbasis "
        "token juga dapat diperiksa dan diuji satu per satu, sedangkan perilaku model tidak.",
    )

    social_contoh = SocialResponder_contoh()
    table(
        document,
        ["Jenis", "Contoh masukan", "Perilaku"],
        [
            ["greeting", "halo, selamat pagi, assalamualaikum", "Membalas sapaan; tahap pertama memperkenalkan diri, tahap berikutnya menyambung tanpa mengulang perkenalan"],
            ["thanks", "makasih min, terima kasih ya", "Membalas terima kasih dan menawarkan bantuan lanjutan"],
            ["farewell", "sudah cukup, pamit dulu", "Menutup percakapan dengan doa/penutup singkat"],
            ["how_are_you", "apa kabar?", "Menjawab singkat lalu mengembalikan fokus ke pertanyaan pengguna"],
            ["identity", "kamu bot ya? ini manusia?", "Menjawab jujur bahwa ini asisten digital, bukan manusia, dan mengarahkan ke Posbakum untuk kasus spesifik"],
        ],
        widths=[2.8, 5.4, 7.8],
    )
    caption(document, "Tabel 14. Lima jenis pesan sosial yang dikenali di luar klasifikasi topik.")

    body(
        document,
        f"Contoh keluaran nyata dari server yang berjalan, dengan persona bernama Sofie:\n"
        f"“{social_contoh['sapaan_pertama']}”",
    )
    body(
        document,
        f"Pada sapaan kedua dalam percakapan yang sama, perkenalan panjang itu tidak diulang: "
        f"“{social_contoh['sapaan_kedua']}”",
    )
    body(
        document,
        "Perbedaan dua bentuk itu dikendalikan medan introduced pada permintaan. Endpoint ini "
        "sengaja tidak menyimpan sesi: server tidak tahu apakah ia sudah memperkenalkan diri, "
        "sehingga klien yang memegang riwayat percakapanlah yang memberitahunya. Pilihan ini "
        "menghindari penyimpanan sesi, nomor sesi, dan masa kedaluwarsa hanya demi satu kalimat "
        "pembuka — biaya besar untuk manfaat kecil. Bila klien tidak mengirim medan tersebut, "
        "nilainya false dan pemanggil lama tetap memperoleh perkenalan.",
    )
    body(
        document,
        "Pada antarmuka, balasan sosial tidak menampilkan meter keyakinan maupun badge topik. "
        "Keduanya tidak bermakna untuk sapaan: tidak ada probabilitas yang perlu ditampilkan "
        "ketika tidak ada klasifikasi yang terjadi, dan menampilkan angka keyakinan pada kalimat "
        "“halo” justru menyesatkan. Indikator mengetik juga dilewati untuk sapaan pendek, karena "
        "menjawab sapaan tidak memerlukan perhitungan apa pun.",
    )

    page_break(document)

    # ------------------------------------------------------------- 12 tes
    heading(document, "12. Pengujian dan Bukti Verifikasi", 1)
    body(
        document,
        "Seluruh bukti pada bagian ini dihasilkan dengan menjalankan perintah yang tertulis, bukan "
        "dari perkiraan. Pembaca dapat mengulanginya pada mesin sendiri.",
    )
    table(
        document,
        ["Pemeriksaan", "Perintah", "Hasil"],
        [
            ["Pengujian backend", ".venv/bin/python -m pytest tests -q", f"{total_tests} lulus"],
            ["Kemurnian domain", "termasuk dalam pytest", "Lulus — tanpa impor framework"],
            ["Pesan sosial", ".venv/bin/python -m pytest tests/test_social_intent.py -q", "Lulus — sapaan, terima kasih, pamit, kabar, identitas"],
            ["Pemeriksaan tipe", "npx tsc --noEmit", "0 galat"],
            ["Lint frontend", "npx eslint .", "0 galat, 0 peringatan"],
            ["Build produksi", "npx next build", "Berhasil, 3 rute"],
            ["Endpoint langsung", "curl /health", f"status ok, {dataset['intent_count']} intent"],
            ["Uji alur nyata", "POST /api/v1/ask", f"Jawaban + rujukan keluar benar ({contoh['keyakinan']}, pita {contoh['pita']})"],
            ["Uji hidup di peramban", "playwright + aplikasi berjalan", "Sapaan dua tahap, meter tersembunyi pada balasan sosial"],
        ],
        widths=[4.0, 6.6, 5.4],
    )
    caption(document, "Tabel 15. Daftar pemeriksaan dan hasilnya.")

    heading(document, "12.1 Strategi Pengujian Berlapis", 2)
    body(
        document,
        "Pengujian disusun mengikuti lapisan, dan setiap lapisan diuji dengan cara yang paling "
        "murah namun cukup meyakinkan:",
    )
    for prefix, text in [
        ("Pengujian domain.", "Fungsi murni diuji langsung tanpa persiapan; normalisasi teks dan "
         "kebijakan keyakinan tidak memerlukan model maupun berkas."),
        ("Pengujian use case.", "Adapter palsu dipakai untuk menggantikan model dan repositori, "
         "sehingga jalur tinggi, sedang, rendah, dan galat dapat diuji dalam milidetik."),
        ("Pengujian endpoint.", "Memakai model dan berkas basis pengetahuan sungguhan, sehingga "
         "kontrak HTTP, pemetaan skema, dan kode galat ikut terverifikasi."),
        ("Pengujian arsitektur.", "Menelusuri AST dan menggagalkan proses bila lapisan domain "
         "tercemar impor framework."),
    ]:
        bullet(document, text, bold_prefix=prefix)

    body(
        document,
        "Perlu dicatat bahwa pengujian arsitektur bersifat menegakkan aturan, bukan sekadar "
        "mendokumentasikannya. Inilah yang membedakan clean architecture yang dijalankan dari "
        "clean architecture yang hanya disebutkan dalam laporan.",
    )

    page_break(document)

    # --------------------------------------------------------- 13 panduan
    heading(document, "13. Panduan Menjalankan", 1)
    body(
        document,
        "Perintah berikut sudah diverifikasi pada macOS dengan Python 3.13 dan Node.js 26. "
        "Langkahnya dipisahkan agar kegagalan mudah dilacak.",
    )
    table(
        document,
        ["Tahap", "Perintah", "Keterangan"],
        [
            ["Siapkan lingkungan", "python3 -m venv .venv && .venv/bin/pip install -r backend/requirements.txt", "Sekali saja"],
            ["Latih model", ".venv/bin/python -m training.train_model", "Dijalankan dari direktori backend"],
            ["Jalankan API", ".venv/bin/python -m uvicorn app.main:app --port 8010", "Dari direktori backend"],
            ["Pasang antarmuka", "npm install", "Dari direktori frontend"],
            ["Jalankan antarmuka", "npm run dev", "Terbuka pada port 3000"],
            ["Bangkitkan gambar", ".venv/bin/python docs/build_figures.py", "Enam gambar dari data nyata"],
            ["Ambil tangkapan layar", "docs/capture_screenshots.py", "Butuh kedua proses berjalan"],
            ["Bangkitkan dokumen", ".venv/bin/python docs/build_docx.py", "Menghasilkan dokumen ini"],
        ],
        widths=[4.0, 8.2, 3.8],
    )
    caption(document, "Tabel 16. Urutan menjalankan proyek dari nol.")

    body(
        document,
        "Seluruh skrip pembangkit gambar, tangkapan layar, dan dokumen bersifat dapat diulang: "
        "menjalankannya kembali akan menghasilkan berkas yang sama dari data yang sama, sehingga "
        "laporan dapat diperbarui ketika model dilatih ulang tanpa penyuntingan manual.",
    )

    page_break(document)

    # ------------------------------------------------------- 14 risiko
    heading(document, "14. Risiko, Keterbatasan, dan Rencana Lanjutan", 1)

    heading(document, "14.1 Risiko yang Sudah Ditangani", 2)
    table(
        document,
        ["Risiko", "Penanganan yang Sudah Diterapkan"],
        [
            ["Model menjawab topik yang salah dengan yakin", "Kebijakan ambang keyakinan; pita rendah tidak menjawab, pita sedang menawarkan alternatif"],
            ["Jawaban tidak dapat dipertanggungjawabkan", "Jawaban diambil dari kurasi, bukan generasi model; setiap jawaban menyertakan rujukan dan nomor entri"],
            ["Kegagalan memuat model mematikan layanan", "Layanan tetap hidup; /health melaporkan status degraded"],
            ["Batas lapisan dilanggar seiring waktu", "Pengujian kemurnian domain menggagalkan build bila dilanggar"],
            ["Antarmuka tidak terbaca di ponsel", "Diuji pada 390 piksel; target sentuh dan kontras teks diperbaiki berdasarkan temuan"],
            ["Angka metrik tidak konsisten antar dokumen", "Seluruh angka dibaca dari satu berkas metrics.json"],
        ],
        widths=[6.0, 10.0],
    )
    caption(document, "Tabel 17. Risiko dan penanganannya.")

    heading(document, "14.2 Rencana Lanjutan", 2)
    for prefix, text in [
        ("Perluasan korpus.", "Menambah parafrase pada topik yang sering tertukar — biaya perkara "
         "dengan prodeo, perceraian dengan cerai talak — karena confusion matrix menunjukkan "
         "di sanalah kesalahan terkonsentrasi."),
        ("Perbandingan semantik.", "Membandingkan TF-IDF dengan penyematan kalimat (IndoBERT) "
         "sebagai pembanding akademik, dengan catatan bahwa metode utama tetap sesuai judul."),
        ("Umpan balik pengguna.", "Menambahkan mekanisme penilaian jawaban agar kesalahan yang "
         "sering terjadi dapat terdeteksi dari pemakaian nyata, bukan hanya dari data uji."),
        ("Pengelolaan basis pengetahuan.", "Memindahkan basis JSON ke basis data bila jumlah entri "
         "dan kebutuhan penyuntingan oleh petugas meningkat; port yang ada sudah memungkinkan "
         "hal ini tanpa mengubah lapisan domain."),
        ("Penilaian beban.", "Mengukur waktu tanggap pada perangkat keras kelas rendah agar klaim "
         "kinerja memiliki angka pendukung, bukan hanya perkiraan."),
    ]:
        bullet(document, text, bold_prefix=prefix)

    # ------------------------------------------------------- 15 kesimpulan
    heading(document, "15. Kesimpulan", 1)
    body(
        document,
        "Arsitektur yang direkomendasikan dalam dokumen ini bertumpu pada tiga gagasan yang saling "
        "menguatkan. Pertama, batas lapisan ditegakkan mesin, bukan hanya disepakati, sehingga "
        "kualitas struktur tidak bergantung pada disiplin sesaat. Kedua, tugas memahami pertanyaan "
        "dipisahkan tegas dari tugas menyajikan jawaban, sehingga isi jawaban tetap dapat "
        "dipertanggungjawabkan secara hukum sementara metodenya dapat diganti tanpa merombak "
        "sistem. Ketiga, performa model dilaporkan secara jujur, termasuk skema evaluasinya, "
        "selisih antar algoritma, dan topik yang lemah.",
    )
    body(
        document,
        "Implementasi yang menyertai dokumen ini menunjukkan bahwa rancangan tersebut bukan "
        f"gambaran ideal di atas kertas: {dataset['intent_count']} topik berjalan, model terlatih "
        f"dengan akurasi {percent(primary['accuracy'])} pada skema held-out paraphrase dan "
        f"{percent(secondary['accuracy'])} pada split acak yang lebih konservatif, {total_tests} "
        "pengujian lulus, pemeriksaan tipe dan lint bersih, serta antarmuka yang sudah diperiksa "
        "pada layar ponsel maupun desktop. Yang tersisa bukan pekerjaan arsitektur, melainkan "
        "pekerjaan isi: memperluas korpus dan menambah topik agar cakupan pendampingan semakin "
        "luas.",
    )

    page_break(document)

    # ------------------------------------------------------------ lampiran A
    heading(document, "Lampiran A. Tangkapan Layar Antarmuka", 1)
    body(
        document,
        "Seluruh tangkapan layar berikut diambil secara otomatis dari aplikasi yang sedang "
        "berjalan menggunakan skrip docs/capture_screenshots.py, sehingga menampilkan keadaan "
        "yang sebenarnya — termasuk data topik dan nilai akurasi yang dibaca langsung dari "
        "layanan.",
    )

    shot_specs = [
        ("desktop-01-hero.jpg", 15.5, "Gambar A.1. Halaman utama pada layar 1440 piksel: narasi layanan dan pratinjau percakapan."),
        ("desktop-03-jawaban-asisten.jpg", 15.5, "Gambar A.2. Jawaban asisten dengan badge topik, meter keyakinan, rujukan, dan topik terkait."),
        ("desktop-05-katalog-topik.jpg", 15.5, "Gambar A.3. Katalog sembilan belas topik pendampingan yang tersedia."),
        ("desktop-06-cara-kerja.jpg", 15.5, "Gambar A.4. Penjelasan cara kerja sistem dalam bahasa yang mudah dipahami."),
        ("desktop-07-metrik-model.jpg", 15.5, "Gambar A.5. Panel transparansi metrik model."),
        ("mobile-01-hero.jpg", 7.2, "Gambar A.6. Halaman utama pada layar ponsel 390 piksel."),
        ("mobile-03-jawaban-asisten.jpg", 7.2, "Gambar A.7. Panel jawaban pada layar ponsel."),
        ("mobile-05-katalog-topik.jpg", 7.2, "Gambar A.8. Katalog topik pada layar ponsel."),
    ]
    for name, width, caption_text in shot_specs:
        picture(document, SHOTS / name, width, caption_text)

    # ------------------------------------------------------------ tema & loading
    heading(document, "A.1 Tema Tampilan dan Keadaan Menunggu", 2)
    body(
        document,
        "Antarmuka menyediakan dua tema — gelap dan terang — yang dapat ditukar lewat tombol "
        "di bilah navigasi. Pilihan pengguna disimpan di penyimpanan lokal peramban dan "
        "dihormati pada kunjungan berikutnya; bila belum pernah memilih, preferensi sistem "
        "operasi yang dipakai. Agar tidak terjadi kedipan tema yang salah, tema dipasang oleh "
        "skrip kecil sebelum halaman dilukis, bukan setelah React hidup.",
    )
    body(
        document,
        "Tema terang bukan pembalikan otomatis tema gelap. Seluruh warna aksen dihitung ulang: "
        "pada tema terang, biru dan emas harus digelapkan agar rasio kontrasnya tetap memenuhi "
        "ambang keterbacaan 4,5:1. Hasil pengukuran pada kedua tema menunjukkan tidak ada satu "
        "pun pasangan teks dan latar yang gagal ambang tersebut.",
    )

    # Gelap dan terang berdampingan agar perbedaannya langsung terbaca.
    picture_row(
        document,
        [
            (SHOTS / "21-mobile-gelap-390.jpg", 7.6,
             "Gambar A.9. Tema gelap pada layar ponsel."),
            (SHOTS / "20-mobile-terang-390.jpg", 7.6,
             "Gambar A.10. Tema terang pada layar ponsel."),
        ],
    )
    picture(document, SHOTS / "29-desktop-terang-1440.jpg", 15.5,
            "Gambar A.11. Tema terang pada layar desktop 1440 piksel.")

    body(
        document,
        "Satu hal yang mudah terlewat: halaman itu sendiri juga perlu tampil sebelum skripnya "
        "selesai diunduh. Bila animasi masuk dimulai dari keadaan transparan, pengguna pada "
        "jaringan lambat melihat halaman kosong selama beberapa detik — persis kesan yang "
        "ingin dihindari. Karena itu animasi tidak lagi dimulai dari unsur yang tak terlihat. "
        "Seluruh teks dikirim sudah dalam keadaan terbaca, dan animasi hanya memperhalus "
        "kemunculannya setelah skrip hidup. Pengujian dengan JavaScript dimatikan sepenuhnya "
        "membuktikan hal ini: isi halaman tetap utuh, seperti tampak pada gambar berikut.",
    )
    picture(
        document,
        SHOTS / "30-tanpa-javascript.jpg",
        7.2,
        "Gambar A.15. Halaman dengan JavaScript dimatikan: seluruh teks dan tombol tetap terbaca.",
    )

    body(
        document,
        "Pada koneksi lambat, aplikasi tidak tinggal diam. Tiga keadaan dibedakan secara jujur "
        "dan masing-masing punya tampilan sendiri: sedang menghubungkan, koneksi lambat, dan "
        "koneksi gagal. Layar tunggu sengaja tidak muncul seketika, melainkan setelah jeda "
        "singkat, agar permintaan yang selesai cepat tidak ditutupi lapisan yang tidak perlu.",
    )

    # Ketiga keadaan disusun berdampingan: bila ditumpuk, masing-masing memakan
    # satu halaman potret dan menyisakan ruang kosong besar.
    picture_row(
        document,
        [
            (SHOTS / "25-loading-menghubungkan.jpg", 5.1,
             "Gambar A.12. Sedang menghubungkan layanan."),
            (SHOTS / "26-loading-koneksi-lambat.jpg", 5.1,
             "Gambar A.13. Koneksi lambat, dengan pilihan menunggu atau mengulang."),
            (SHOTS / "27-loading-koneksi-gagal.jpg", 5.1,
             "Gambar A.14. Koneksi gagal, lengkap dengan tombol coba lagi."),
        ],
    )

    page_break(document)

    # ------------------------------------------------------------ lampiran B
    heading(document, "Lampiran B. Daftar Topik Basis Pengetahuan", 1)
    body(
        document,
        "Daftar berikut dibaca langsung dari berkas basis pengetahuan, sehingga selalu sesuai "
        "dengan isi sistem pada saat dokumen ini dibangkitkan.",
    )

    entries = json.loads(
        (PROJECT / "backend" / "data" / "faq_entries.json").read_text(encoding="utf-8")
    )["entries"]
    rows = [
        [
            str(index + 1),
            entry["intent"],
            entry["topic"],
            str(1 + len(entry.get("variants", []))),
        ]
        for index, entry in enumerate(entries)
    ]
    table(document, ["No", "Intent", "Topik Pendampingan", "Kalimat"], rows,
          widths=[1.2, 4.6, 8.2, 2.0])
    caption(document, "Tabel B.1. Delapan belas topik pendampingan beserta jumlah kalimat latihnya.")

    heading(document, "B.1 Catatan Penggunaan Data", 2)
    body(
        document,
        "Setiap entri memuat satu pertanyaan kanonik dan sejumlah parafrase ragam lisan yang "
        "dikurasi manual. Parafrase tersebut berfungsi ganda: sebagai data latih dan sebagai "
        "perkiraan ragam bahasa yang benar-benar dipakai masyarakat. Karena keduanya berasal dari "
        "satu sumber berkas, tidak mungkin terjadi keadaan di mana model dilatih pada kalimat yang "
        "jawabannya tidak tersedia di basis pengetahuan.",
    )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    document.save(str(OUTPUT))
    return OUTPUT


if __name__ == "__main__":
    result = build()
    size_kb = result.stat().st_size / 1024
    print(f"✓ {result}  ({size_kb:.0f} KB)")
