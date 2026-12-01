"""Bangkitkan diagram arsitektur & grafik evaluasi dari data nyata.

Jalankan:
    /Users/mvmho11/miniconda3/bin/python3 docs/build_figures.py

Keluaran (docs/figures/):
    01-arsitektur-clean.png     layered architecture (4 lapis + arah dependensi)
    02-alur-request.png         sequence request → jawaban
    03-benchmark-model.png      akurasi & macro-F1 tiap kandidat algoritma
    04-distribusi-dataset.png   jumlah kalimat per topik
    05-confusion-matrix.png     confusion matrix model terpilih
    06-pipeline-nlp.png         tahapan NLP dari teks mentah ke jawaban
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

ROOT = Path(__file__).resolve().parent
FIGURES = ROOT / "figures"
METRICS = ROOT.parent / "backend" / "artifacts" / "metrics.json"
DATA = ROOT.parent / "backend" / "data" / "faq_entries.json"

# Palet selaras dengan UI aplikasi.
INK = "#0b1024"
INK_SOFT = "#1a2246"
BRAND = "#3f5eeb"
BRAND_LIGHT = "#7c9dfb"
GOLD = "#e3b558"
MINT = "#4fd6a8"
CREAM = "#fbf7ef"
TEXT = "#c8cddc"

DPI = 220


def _figure(width: float, height: float):
    fig, ax = plt.subplots(figsize=(width, height), dpi=DPI)
    fig.patch.set_facecolor(INK)
    ax.set_facecolor(INK)
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 100)
    ax.axis("off")
    return fig, ax


def _box(ax, x, y, w, h, *, face, edge, title, subtitle="", title_color=CREAM,
         subtitle_color=TEXT, title_size=11, subtitle_size=8.2, radius=1.6):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle=f"round,pad=0.6,rounding_size={radius}",
        linewidth=1.4, facecolor=face, edgecolor=edge, zorder=2,
    )
    ax.add_patch(patch)
    if subtitle:
        ax.text(x + w / 2, y + h * 0.60, title, ha="center", va="center",
                color=title_color, fontsize=title_size, fontweight="bold", zorder=3)
        ax.text(x + w / 2, y + h * 0.28, subtitle, ha="center", va="center",
                color=subtitle_color, fontsize=subtitle_size, zorder=3, linespacing=1.5)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                color=title_color, fontsize=title_size, fontweight="bold", zorder=3)
    return patch


def _arrow(ax, start, end, *, color=BRAND_LIGHT, style="-|>", lw=1.6, dashed=False,
           label=None, label_offset=(0, 0), curve=0.0):
    arrow = FancyArrowPatch(
        start, end,
        arrowstyle=style, mutation_scale=14, linewidth=lw,
        color=color, zorder=4,
        connectionstyle=f"arc3,rad={curve}",
        linestyle="--" if dashed else "-",
    )
    ax.add_patch(arrow)
    if label:
        ax.text(
            (start[0] + end[0]) / 2 + label_offset[0],
            (start[1] + end[1]) / 2 + label_offset[1],
            label, ha="center", va="center", color=color, fontsize=7.4, style="italic",
            zorder=5,
            bbox=dict(boxstyle="round,pad=0.22", facecolor=INK, edgecolor="none"),
        )


# --------------------------------------------------------------------------- 01
def figure_architecture() -> Path:
    fig, ax = _figure(10.2, 7.4)

    ax.text(50, 96, "ARSITEKTUR BERLAPIS (CLEAN ARCHITECTURE)", ha="center", va="center",
            color=CREAM, fontsize=13, fontweight="bold")
    ax.text(50, 92, "Panah menunjukkan arah dependensi — selalu menuju ke dalam",
            ha="center", va="center", color=TEXT, fontsize=8.6, style="italic")

    layers = [
        (72, "INTERFACE  ·  app/interface", "FastAPI router · Pydantic schema · dependencies (composition root)", GOLD),
        (53, "APPLICATION  ·  app/application", "Use case: AnswerFaq, ListTopics · DTO", BRAND_LIGHT),
        (34, "DOMAIN  ·  app/domain", "Entity · Port (ABC) · TextNormalizer · ConfidencePolicy", MINT),
        (15, "INFRASTRUCTURE  ·  app/infrastructure", "RandomForest+TF-IDF · JsonFaqRepository · Settings", BRAND_LIGHT),
    ]

    for y, title, body, color in layers:
        _box(ax, 8, y, 84, 12.5, face=INK_SOFT, edge=color,
             title=title, subtitle=body, title_color=color, title_size=10.5)

    # Panah dependensi: interface -> application -> domain
    _arrow(ax, (50, 72), (50, 66.5), label="memanggil use case", label_offset=(14, 0))
    _arrow(ax, (50, 53), (50, 47.5), label="bergantung pada port (ABC)", label_offset=(23, 0))

    # Infrastructure mengimplementasikan port (panah putus-putus ke domain)
    _arrow(ax, (12, 27.5), (12, 34), color=GOLD, dashed=True, lw=1.4)
    ax.text(13.5, 30.6, "implements", color=GOLD, fontsize=7.4, style="italic", va="center")

    # Domain tidak tahu infrastruktur
    ax.text(50, 8.5, "Domain tidak mengimpor framework apa pun — diuji otomatis oleh tests/test_domain_purity.py",
            ha="center", va="center", color=TEXT, fontsize=8.2, style="italic")

    path = FIGURES / "01-arsitektur-clean.png"
    fig.savefig(path, facecolor=INK, bbox_inches="tight", pad_inches=0.35)
    plt.close(fig)
    return path


# --------------------------------------------------------------------------- 02
def figure_request_flow() -> Path:
    fig, ax = _figure(10.2, 6.2)

    ax.text(50, 95, "ALUR SATU PERMINTAAN", ha="center", va="center",
            color=CREAM, fontsize=13, fontweight="bold")
    ax.text(50, 90.5, "POST /api/v1/ask — dari ketikan pengguna sampai jawaban bertanggung jawab",
            ha="center", va="center", color=TEXT, fontsize=8.6, style="italic")

    steps = [
        (4, 62, 17, 15, "Pengguna", "menulis pertanyaan\nbahasa sehari-hari", CREAM),
        (26, 62, 17, 15, "Router", "validasi skema\nPydantic", GOLD),
        (48, 62, 17, 15, "Use Case", "orkestrasi +\nkebijakan ambang", BRAND_LIGHT),
        (70, 62, 17, 15, "Normalizer", "lowercase · sinonim\nhapus tanda baca", MINT),
        (4, 30, 17, 15, "Klasifikasi", "TF-IDF → 200 pohon\nprobabilitas/intent", BRAND_LIGHT),
        (26, 30, 17, 15, "Confidence\nPolicy", "high / medium / low", GOLD),
        (48, 30, 17, 15, "FAQ Repo", "ambil jawaban\nterkurasi", MINT),
        (70, 30, 17, 15, "Respons", "jawaban + rujukan\n+ topik alternatif", CREAM),
    ]

    for x, y, w, h, title, body, color in steps:
        _box(ax, x, y, w, h, face=INK_SOFT, edge=color, title=title, subtitle=body,
             title_color=color, title_size=9.4, subtitle_size=7.4)

    # Alur atas (kiri → kanan)
    for x_from, x_to in ((21, 26), (43, 48), (65, 70)):
        _arrow(ax, (x_from, 69.5), (x_to, 69.5))

    # Normalizer turun ke Klasifikasi lewat ruang kosong, lalu masuk dari atas
    # kotak Klasifikasi. Rute dibuat siku eksplisit agar tidak menembus kotak lain.
    ax.plot([78.5, 78.5], [62, 48.5], color=BRAND_LIGHT, lw=1.4, zorder=4)
    ax.text(80.2, 55.5, "teks bersih", color=BRAND_LIGHT, fontsize=7.4,
            style="italic", va="center", ha="left", rotation=90)
    _arrow(ax, (78.5, 48.5), (12.5, 48.5), style="-", lw=1.4, color=BRAND_LIGHT)
    _arrow(ax, (12.5, 48.5), (12.5, 45), lw=1.4, color=BRAND_LIGHT)

    # Alur bawah (kiri → kanan)
    _arrow(ax, (21, 37.5), (26, 37.5))
    _arrow(ax, (43, 37.5), (48, 37.5))
    _arrow(ax, (65, 37.5), (70, 37.5))

    # Cabang fallback
    ax.annotate(
        "", xy=(30, 15.5), xytext=(34.5, 30),
        arrowprops=dict(arrowstyle="-|>", color=GOLD, lw=1.3, linestyle="--",
                       connectionstyle="arc3,rad=0.15"),
    )
    _box(ax, 18, 5, 34, 12, face=INK_SOFT, edge=GOLD,
         title="Jalur keyakinan rendah",
         subtitle="fallback jujur + saran topik · arahkan ke Posbakum",
         title_color=GOLD, title_size=9, subtitle_size=7.4)

    path = FIGURES / "02-alur-request.png"
    fig.savefig(path, facecolor=INK, bbox_inches="tight", pad_inches=0.35)
    plt.close(fig)
    return path


# --------------------------------------------------------------------------- 03
def figure_benchmark(metrics: dict) -> Path:
    benchmark = metrics["scenario_primary"]["benchmark"]
    names = list(benchmark.keys())
    short = [name.replace("TF-IDF + ", "") for name in names]
    accuracy = [benchmark[name]["accuracy"] * 100 for name in names]
    macro_f1 = [benchmark[name]["macro_f1"] * 100 for name in names]
    cv = [benchmark[name]["cv_macro_f1_mean"] * 100 for name in names]

    fig, ax = plt.subplots(figsize=(9.4, 5.2), dpi=DPI)
    fig.patch.set_facecolor(INK)
    ax.set_facecolor(INK)

    x = range(len(names))
    width = 0.26
    bar_groups = [
        ax.bar([i - width for i in x], accuracy, width, label="Akurasi uji", color=BRAND),
        ax.bar(list(x), macro_f1, width, label="Macro-F1 uji", color=GOLD),
        ax.bar([i + width for i in x], cv, width, label="CV macro-F1 (latih)", color=MINT),
    ]

    for group in bar_groups:
        for rect in group:
            height = rect.get_height()
            ax.text(rect.get_x() + rect.get_width() / 2, height + 1.1, f"{height:.1f}",
                    ha="center", va="bottom", color=CREAM, fontsize=7.2)

    ax.set_xticks(list(x))
    ax.set_xticklabels(short, color=CREAM, fontsize=9)
    ax.set_ylim(0, 100)
    ax.set_ylabel("Persen (%)", color=TEXT, fontsize=9)
    ax.set_title("Perbandingan kandidat algoritma — skema held-out paraphrase (n=36)",
                 color=CREAM, fontsize=11.5, fontweight="bold", pad=16)
    ax.tick_params(colors=TEXT, labelsize=8)
    for spine in ax.spines.values():
        spine.set_color("#2a3358")
    ax.grid(axis="y", color="#1e2748", linewidth=0.8, alpha=0.7)
    ax.set_axisbelow(True)
    legend = ax.legend(frameon=False, fontsize=8.4, loc="upper center",
                       bbox_to_anchor=(0.5, -0.11), ncols=3)
    for text in legend.get_texts():
        text.set_color(TEXT)

    fig.tight_layout(rect=(0, 0.03, 1, 1))
    path = FIGURES / "03-benchmark-model.png"
    fig.savefig(path, facecolor=INK, bbox_inches="tight", pad_inches=0.3)
    plt.close(fig)
    return path


# --------------------------------------------------------------------------- 04
def figure_dataset(data_path: Path) -> Path:
    raw = json.loads(data_path.read_text(encoding="utf-8"))
    entries = raw["entries"]
    labels = [entry["intent"] for entry in entries]
    counts = [1 + len(entry.get("variants", [])) for entry in entries]
    order = sorted(range(len(entries)), key=lambda i: counts[i], reverse=True)

    fig, ax = plt.subplots(figsize=(8.6, 6.0), dpi=DPI)
    fig.patch.set_facecolor(INK)
    ax.set_facecolor(INK)

    sorted_labels = [labels[i] for i in order]
    sorted_counts = [counts[i] for i in order]
    colors = [GOLD if count >= 15 else BRAND for count in sorted_counts]

    bars = ax.barh(sorted_labels[::-1], sorted_counts[::-1], color=colors[::-1], height=0.66)
    for rect, count in zip(bars, sorted_counts[::-1], strict=True):
        ax.text(rect.get_width() + 0.3, rect.get_y() + rect.get_height() / 2, str(count),
                va="center", color=CREAM, fontsize=8)

    ax.axvline(sum(counts) / len(counts), color=MINT, linestyle="--", linewidth=1.2,
               label=f"Rata-rata {sum(counts) / len(counts):.1f} kalimat/topik")
    ax.set_xlabel("Jumlah kalimat latih", color=TEXT, fontsize=9)
    ax.set_title(f"Distribusi dataset — {len(entries)} topik, {sum(counts)} kalimat",
                 color=CREAM, fontsize=11.5, fontweight="bold", pad=14)
    ax.tick_params(colors=CREAM, labelsize=8.2)
    for spine in ("top", "right"):
        ax.spines[spine].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color("#2a3358")
    ax.grid(axis="x", color="#1e2748", linewidth=0.8, alpha=0.7)
    ax.set_axisbelow(True)
    legend = ax.legend(frameon=False, fontsize=8.2, loc="lower right")
    for text in legend.get_texts():
        text.set_color(TEXT)

    fig.tight_layout()
    path = FIGURES / "04-distribusi-dataset.png"
    fig.savefig(path, facecolor=INK, bbox_inches="tight", pad_inches=0.3)
    plt.close(fig)
    return path


# --------------------------------------------------------------------------- 05
def figure_confusion(metrics: dict) -> Path | None:
    """Confusion matrix dihitung ulang dari model nyata (bukan digambar tangan)."""
    import sys

    backend = ROOT.parent / "backend"
    sys.path.insert(0, str(backend))

    import joblib
    import numpy as np
    from sklearn.metrics import confusion_matrix

    from app.domain.services.text_normalizer import TextNormalizer
    from training.splits import holdout_paraphrase_split
    from training.train_model import load_rows
    from training.train_model_types import build_pipeline, candidate_estimators

    normalizer = TextNormalizer()
    rows = load_rows(normalizer, backend / "data" / "faq_entries.json")
    split = holdout_paraphrase_split(rows)

    pipeline = build_pipeline(candidate_estimators()["TF-IDF + Random Forest"])
    pipeline.fit(split.x_train, split.y_train)
    predictions = pipeline.predict(split.x_test)

    labels = sorted(set(split.y_test) | set(predictions))
    matrix = confusion_matrix(split.y_test, predictions, labels=labels)

    fig, ax = plt.subplots(figsize=(9.6, 8.4), dpi=DPI)
    fig.patch.set_facecolor(INK)
    ax.set_facecolor(INK)

    im = ax.imshow(matrix, cmap="YlGnBu", aspect="auto")
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=55, ha="right", color=CREAM, fontsize=7.8)
    ax.set_yticklabels(labels, color=CREAM, fontsize=7.8)

    threshold = matrix.max() / 2
    for i in range(len(labels)):
        for j in range(len(labels)):
            value = int(matrix[i, j])
            if value == 0:
                continue
            ax.text(j, i, value, ha="center", va="center", fontsize=8,
                    color=INK if value > threshold else CREAM,
                    fontweight="bold" if i == j else "normal")

    ax.set_xlabel("Prediksi", color=TEXT, fontsize=9)
    ax.set_ylabel("Aktual", color=TEXT, fontsize=9)
    ax.set_title("Confusion matrix — TF-IDF + Random Forest (held-out paraphrase, n=36)",
                 color=CREAM, fontsize=11.2, fontweight="bold", pad=16)
    cbar = fig.colorbar(im, ax=ax, fraction=0.038, pad=0.03)
    cbar.ax.tick_params(colors=TEXT, labelsize=8)
    cbar.outline.set_edgecolor("#2a3358")

    fig.tight_layout()
    path = FIGURES / "05-confusion-matrix.png"
    fig.savefig(path, facecolor=INK, bbox_inches="tight", pad_inches=0.3)
    plt.close(fig)
    return path


# --------------------------------------------------------------------------- 06
def figure_pipeline() -> Path:
    fig, ax = _figure(10.2, 5.0)

    ax.text(50, 94, "PIPELINE NATURAL LANGUAGE PROCESSING", ha="center", va="center",
            color=CREAM, fontsize=13, fontweight="bold")
    ax.text(50, 89.5, "Setiap tahap adalah fungsi murni yang dapat diuji terpisah",
            ha="center", va="center", color=TEXT, fontsize=8.6, style="italic")

    stages = [
        ("Teks mentah", "“gimana cara\nminta bebas biaya?”", CREAM),
        ("Normalisasi", "lowercase · sinonim\ngimana→bagaimana", BRAND_LIGHT),
        ("Tokenisasi", "filter panjang\ntoken ≥ 3 huruf", MINT),
        ("TF-IDF", "n-gram 1–3\nmin_df 2 · L2 norm", GOLD),
        ("Random Forest", "200 pohon · Gini\nsoft voting", BRAND_LIGHT),
        ("Kebijakan", "prob → high/med/low", MINT),
        ("Jawaban", "teks kurasi\n+ rujukan", CREAM),
    ]

    width = 12.0
    gap = 1.5
    total = len(stages) * width + (len(stages) - 1) * gap
    start_x = (100 - total) / 2

    for index, (title, body, color) in enumerate(stages):
        x = start_x + index * (width + gap)
        _box(ax, x, 42, width, 24, face=INK_SOFT, edge=color,
             title=title, subtitle=body, title_color=color,
             title_size=8.8, subtitle_size=6.9, radius=1.2)
        if index < len(stages) - 1:
            _arrow(ax, (x + width, 54), (x + width + gap, 54), lw=1.3)

    # Angka ilustratif dari kasus nyata
    ax.text(50, 33, "Contoh nyata: “saya tidak mampu bayar biaya sidang, apakah bisa gratis?”",
            ha="center", va="center", color=TEXT, fontsize=8.4)
    ax.text(50, 26.5, "→ intent = prodeo · keyakinan 61,5 % · band = medium",
            ha="center", va="center", color=MINT, fontsize=9.4, fontweight="bold")
    ax.text(50, 20, "→ jawaban diambil dari entri faq-003 (bukan hasil generasi model)",
            ha="center", va="center", color=TEXT, fontsize=8.2)

    path = FIGURES / "06-pipeline-nlp.png"
    fig.savefig(path, facecolor=INK, bbox_inches="tight", pad_inches=0.35)
    plt.close(fig)
    return path


def main() -> int:
    FIGURES.mkdir(parents=True, exist_ok=True)
    metrics = json.loads(METRICS.read_text(encoding="utf-8"))

    produced = [
        figure_architecture(),
        figure_request_flow(),
        figure_benchmark(metrics),
        figure_dataset(DATA),
        figure_confusion(metrics),
        figure_pipeline(),
    ]

    for path in produced:
        print(f"✓ {path.relative_to(ROOT)}  ({path.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
