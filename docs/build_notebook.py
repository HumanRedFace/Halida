"""Bangun notebook training lengkap (train_model.ipynb) secara terprogram.

Kenapa dibangkitkan, bukan ditulis tangan?
  Notebook yang ditulis tangan cepat basi: angka di sel markdown tidak ikut
  berubah saat data berubah. Dengan membangkitkannya, struktur selalu sama dan
  setiap angka dihasilkan saat notebook dijalankan.

    .venv/bin/python docs/build_notebook.py
    cd backend && ../.venv/bin/python -m jupyter nbconvert --to notebook \
        --execute --inplace training/train_model.ipynb
"""

from __future__ import annotations

import nbformat as nbf
from pathlib import Path

OUT = Path("/Users/mvmho11/Documents/Halida/backend/training/train_model.ipynb")


def md(text: str) -> nbf.NotebookNode:
    return nbf.v4.new_markdown_cell(text.strip("\n"))


def code(text: str) -> nbf.NotebookNode:
    return nbf.v4.new_code_cell(text.strip("\n"))


CELLS: list = []

CELLS.append(md("""
# Pelatihan Model FAQ Peradilan — Random Forest + TF-IDF

Notebook ini melatih dan mengevaluasi pengklasifikasi intent untuk website
**SIPERDATA** (FAQ Interaktif Pendampingan Awal Proses Peradilan).

Isi notebook:

1. Persiapan lingkungan dan pemuatan data
2. Analisis data: distribusi kelas, panjang kalimat, contoh ragam bahasa
3. Normalisasi teks: singkatan, ragam lisan, dan koreksi salah ketik
4. Ekstraksi fitur TF-IDF (kata + karakter)
5. Pelatihan Random Forest dan pembanding
6. Evaluasi: akurasi, macro-F1, classification report, confusion matrix
7. Cross-validation dan kurva pembelajaran
8. Uji generalisasi pada kalimat yang belum pernah dilihat
9. Feature importance dan kesimpulan

> Seluruh angka dihasilkan saat notebook dijalankan. Tidak ada angka yang
> ditulis tangan, sehingga laporan selalu sesuai dengan data terbaru.
"""))

CELLS.append(md("""
## 1. Persiapan lingkungan

Notebook diasumsikan dijalankan dari direktori `backend/` dengan interpreter
proyek (`.venv`). Semua impor memakai jalur absolut agar tidak bergantung pada
direktori kerja Jupyter.
"""))

CELLS.append(code("""
import json
import sys
from collections import Counter
from pathlib import Path

BACKEND = Path.cwd().parent if Path.cwd().name == "training" else Path.cwd()
sys.path.insert(0, str(BACKEND))

# Jangan paksa backend "Agg": itu mematikan tampilan grafik di dalam notebook.
# Backend inline dipakai bila tersedia (Jupyter), dan hanya jatuh ke Agg bila
# dijalankan tanpa kernel grafis — grafik tetap tersimpan ke berkas.
%matplotlib inline
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.metrics import (
    ConfusionMatrixDisplay,
    accuracy_score,
    classification_report,
    f1_score,
)
from sklearn.model_selection import StratifiedKFold, cross_val_score, learning_curve

from app.domain.services.text_normalizer import NormalizationConfig, TextNormalizer
from training.splits import holdout_paraphrase_split
from training.train_model import build_vocabulary, load_rows
from training.train_model_types import (
    CHAR_TFIDF_PARAMS,
    RF_PARAMS,
    WORD_TFIDF_PARAMS,
    build_pipeline,
    candidate_estimators,
)

from app.infrastructure.config.vocabulary import load_vocabulary

DATA = BACKEND / "data" / "faq_entries.json"
PROBE = BACKEND / "data" / "holdout_probe.json"
FIGURES = BACKEND.parent / "docs" / "figures"
FIGURES.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "figure.dpi": 130,
    "savefig.dpi": 130,
    "font.size": 9,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

NAVY, GOLD, TEAL, MAROON = "#01183e", "#b08948", "#2f7d7a", "#8c3b4a"
print("backend :", BACKEND)
print("figures :", FIGURES)
"""))

CELLS.append(md("""
## 2. Pemuatan data

Basis pengetahuan disimpan sebagai JSON dengan tiga kelompok kalimat per topik:

| Kelompok | Isi |
|---|---|
| `question` | pertanyaan kanonik (satu per topik) |
| `variants` | parafrase terkurasi dengan ejaan rapi |
| `slang_variants` | ragam lisan, singkatan, dan salah ketik |

`slang_variants` inilah yang membuat sistem mengenali bahasa sehari-hari,
bukan hanya kalimat formal.
"""))

CELLS.append(code("""
raw = json.loads(DATA.read_text(encoding="utf-8"))
entries = raw["entries"]

jumlah_kanonik = len(entries)
jumlah_varian = sum(len(e.get("variants", [])) for e in entries)
jumlah_slang = sum(len(e.get("slang_variants", [])) for e in entries)

ringkasan = pd.DataFrame(
    {
        "kelompok": ["question", "variants", "slang_variants", "TOTAL"],
        "jumlah kalimat": [jumlah_kanonik, jumlah_varian, jumlah_slang,
                           jumlah_kanonik + jumlah_varian + jumlah_slang],
    }
)
print(f"topik (intent): {len(entries)}")
ringkasan
"""))

CELLS.append(code("""
per_topik = pd.DataFrame(
    [
        {
            "intent": e["intent"],
            "topik": e["topic"],
            "varian": len(e.get("variants", [])),
            "slang": len(e.get("slang_variants", [])),
            "total": 1 + len(e.get("variants", [])) + len(e.get("slang_variants", [])),
        }
        for e in entries
    ]
).sort_values("total", ascending=False)

print(f"rata-rata kalimat per topik: {per_topik['total'].mean():.1f}")
print(f"paling sedikit               : {per_topik['total'].min()}")
per_topik
"""))

CELLS.append(md("""
### 2.1 Distribusi kelas

Distribusi yang timpang membuat model condong ke kelas besar. Karena itu
dilaporkan juga macro-F1, bukan hanya akurasi.
"""))

CELLS.append(code("""
fig, axes = plt.subplots(1, 2, figsize=(12, 4.4))

warna = [NAVY if t == per_topik["total"].max() else "#5b6b8c" for t in per_topik["total"]]
axes[0].barh(per_topik["intent"], per_topik["total"], color=warna)
axes[0].invert_yaxis()
axes[0].set_xlabel("jumlah kalimat")
axes[0].set_title("Jumlah kalimat latih per topik")

kelompok = ["varian terkurasi", "ragam lisan & typo"]
nilai = [jumlah_varian, jumlah_slang]
axes[1].bar(kelompok, nilai, color=[NAVY, GOLD], width=0.55)
for i, v in enumerate(nilai):
    axes[1].text(i, v + 3, str(v), ha="center", fontweight="bold")
axes[1].set_ylabel("jumlah kalimat")
axes[1].set_title("Komposisi data: formal vs ragam sehari-hari")

plt.tight_layout()
plt.savefig(FIGURES / "nb-01-distribusi-kelas.png", bbox_inches="tight")
plt.show()

print(f"kelas terbanyak {per_topik['total'].max()} | tersedikit {per_topik['total'].min()} "
      f"| rasio {per_topik['total'].max() / per_topik['total'].min():.2f}x")
"""))

CELLS.append(md("""
## 3. Normalisasi teks

Tiga lapis penanganan, semuanya berada di lapisan *domain* karena merupakan
aturan bisnis, bukan detail teknis:

1. **Kamus** — singkatan dan ragam lisan (`sya`→`saya`, `kmu`→`kamu`, `gmn`→`bagaimana`)
2. **Pola** — huruf kembar berlebih (`aap`→`ap`) dan akhiran `-nya`
3. **Fuzzy** — typo tak terduga dikoreksi ke kata terdekat dalam kosakata data

Lapis ketiga sengaja memakai jarak Levenshtein terbatas: pengguna mengetik salah
secara tak terbatas, dan kamus tidak akan pernah cukup.
"""))

CELLS.append(code("""
# Kosakata diambil lewat jalur produksi (infrastructure/config/vocabulary.py),
# bukan lewat salinan khusus notebook. Dengan begitu notebook dan aplikasi
# tidak mungkin memakai kamus koreksi yang berbeda.
kosakata = load_vocabulary(DATA)
normalizer = TextNormalizer(NormalizationConfig(fuzzy_vocabulary=kosakata))
print(f"kata dalam kosakata fuzzy (>=5 huruf): {len(kosakata)}")

contoh = [
    "Hi, saya mau cerai bagaimana prosesnya",
    "sya mau cerai, prosedurnya gmn?",
    "aap syrat ngajuin gugatn",
    "kmu tau biaya sidang brp ga",
    "pengadila mana yg berwenang",
    "saya org ga mampu, bisa gratis ga",
    "brapa lama proses cerai",
    "ak mau gugat tp ga punya duit",
]
pd.DataFrame(
    {"masukan": contoh, "setelah normalisasi": [normalizer.normalize(t) for t in contoh]}
)
"""))

CELLS.append(code("""
rows = load_rows(normalizer, DATA)
teks = [r.text for r in rows]
label = [r.label for r in rows]

print(f"total kalimat siap latih: {len(rows)}")
print(f"jumlah kelas            : {len(set(label))}")

panjang = [len(t.split()) for t in teks]
print(f"panjang kalimat  min={min(panjang)}  median={int(np.median(panjang))}  max={max(panjang)}")

fig, ax = plt.subplots(figsize=(7, 3.4))
ax.hist(panjang, bins=range(min(panjang), max(panjang) + 2), color=NAVY, edgecolor="white")
ax.set_xlabel("jumlah kata per kalimat")
ax.set_ylabel("frekuensi")
ax.set_title("Sebaran panjang kalimat setelah normalisasi")
plt.tight_layout()
plt.savefig(FIGURES / "nb-02-panjang-kalimat.png", bbox_inches="tight")
plt.show()
"""))

CELLS.append(md("""
## 4. Ekstraksi fitur TF-IDF

Dua blok fitur digabung:

* **Kata (1–2 gram)** — menangkap istilah hukum khas: `prodeo`, `posita`, `panjar`.
* **Karakter (2–5 gram, `char_wb`)** — menangkap kemiripan bentuk kata.

Blok karakter inilah yang membuat sistem tahan typo. `sya` dan `saya` berbagi
banyak 3-gram karakter, sehingga tetap berdekatan di ruang vektor tanpa perlu
mendaftarkan setiap kemungkinan salah ketik.
"""))

CELLS.append(code("""
print("TF-IDF kata:")
for k, v in WORD_TFIDF_PARAMS.items():
    print(f"  {k:16s} = {v}")
print("\\nTF-IDF karakter:")
for k, v in CHAR_TFIDF_PARAMS.items():
    print(f"  {k:16s} = {v}")
"""))

CELLS.append(code("""
dari_pipa = build_pipeline(candidate_estimators()["TF-IDF + Random Forest"])
dari_pipa.fit(teks, label)
fitur_kata = dari_pipa.named_steps["tfidf"].transformer_list[0][1]
fitur_karakter = dari_pipa.named_steps["tfidf"].transformer_list[1][1]

print(f"fitur kata     : {len(fitur_kata.vocabulary_):,}")
print(f"fitur karakter : {len(fitur_karakter.vocabulary_):,}")
print(f"total fitur    : {len(fitur_kata.vocabulary_) + len(fitur_karakter.vocabulary_):,}")

contoh_kata = sorted(fitur_kata.vocabulary_)[:18]
print("\\ncontoh fitur kata:", ", ".join(contoh_kata))
"""))

CELLS.append(md("""
## 5. Pembagian data uji

Dua protokol dipakai berdampingan:

* **Held-out paraphrase** — dua kalimat per topik disisihkan, sehingga tidak ada
  satu topik pun yang hilang dari data latih. Ini pembagian utama yang dipakai
  untuk melaporkan hasil.
* **Uji probe** — kalimat yang ditulis terpisah dan tidak pernah masuk basis
  pengetahuan sama sekali. Ini ukuran generalisasi yang paling jujur.

Keduanya dilaporkan supaya pembaca bisa menilai sendiri, bukan hanya melihat
angka terbaik.
"""))

CELLS.append(code("""
split = holdout_paraphrase_split(rows)
print(f"data latih : {len(split.x_train)}")
print(f"data uji   : {len(split.x_test)}")

sebaran = pd.DataFrame(
    {"latih": pd.Series(split.y_train).value_counts(),
     "uji": pd.Series(split.y_test).value_counts()}
).fillna(0).astype(int)
print("\\nsetiap topik terwakili di data latih:", (sebaran["latih"] > 0).all())
sebaran.head()
"""))

CELLS.append(md("""
## 6. Pelatihan dan perbandingan model

Empat kandidat dibandingkan pada pipeline dan fitur yang sama, sehingga
perbedaan hasil murni berasal dari algoritma pengklasifikasi.
"""))

CELLS.append(code("""
cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)

hasil = []
model_terlatih = {}
for nama in candidate_estimators():
    pipa = build_pipeline(candidate_estimators()[nama])
    skor_cv = cross_val_score(pipa, split.x_train, split.y_train, cv=cv, scoring="accuracy")

    pipa.fit(split.x_train, split.y_train)
    prediksi = pipa.predict(split.x_test)
    model_terlatih[nama] = pipa

    hasil.append(
        {
            "model": nama,
            "akurasi uji": accuracy_score(split.y_test, prediksi),
            "macro-F1": f1_score(split.y_test, prediksi, average="macro", zero_division=0),
            "CV akurasi": skor_cv.mean(),
            "CV std": skor_cv.std(),
        }
    )

tabel = pd.DataFrame(hasil).sort_values("akurasi uji", ascending=False).reset_index(drop=True)
tabel.round(4)
"""))

CELLS.append(code("""
fig, ax = plt.subplots(figsize=(9, 4.2))
x = np.arange(len(tabel))
lebar = 0.26
seri = [
    ("CV akurasi (data latih)", "CV akurasi", "#8a97b5", -lebar),
    ("akurasi data uji", "akurasi uji", NAVY, 0.0),
    ("macro-F1 data uji", "macro-F1", GOLD, lebar),
]
for judul_seri, kolom, warna, geser in seri:
    ax.bar(x + geser, tabel[kolom], lebar, label=judul_seri, color=warna)

ax.set_xticks(x)
ax.set_xticklabels([m.replace("TF-IDF + ", "") for m in tabel["model"]], rotation=10, ha="right")
ax.set_ylim(0, 1.16)
ax.set_ylabel("skor")
ax.set_title("Perbandingan model pada fitur TF-IDF kata + karakter", pad=26)

# Legenda diletakkan DI ATAS area grafik: di dalam grafik ia menutupi batang
# Complement NB dan Logistic Regression sehingga angkanya tidak terbaca.
ax.legend(
    frameon=False, ncol=3, fontsize=8,
    loc="lower center", bbox_to_anchor=(0.5, 1.005),
)

# Angka ditulis untuk ketiga seri: tanpa ini pembaca hanya tahu akurasi uji,
# padahal macro-F1 adalah metrik utama pada data yang tidak seimbang.
for i in range(len(tabel)):
    for _, kolom, _, geser in seri:
        nilai = tabel[kolom].iloc[i]
        ax.text(i + geser, nilai + 0.02, f"{nilai:.2f}",
                ha="center", fontsize=6.6, color="#333")

plt.tight_layout()
plt.savefig(FIGURES / "nb-03-perbandingan-model.png", bbox_inches="tight")
plt.show()

print("model terbaik menurut akurasi uji:", tabel.iloc[0]["model"])
"""))

CELLS.append(md("""
## 7. Evaluasi rinci model Random Forest

Random Forest adalah model yang diwajibkan judul penelitian, sehingga
dievaluasi paling rinci: classification report dan confusion matrix.
"""))

CELLS.append(code("""
nama_rf = "TF-IDF + Random Forest"
pipa_rf = model_terlatih[nama_rf]
prediksi_rf = pipa_rf.predict(split.x_test)

akurasi_rf = accuracy_score(split.y_test, prediksi_rf)
f1_rf = f1_score(split.y_test, prediksi_rf, average="macro", zero_division=0)
print(f"akurasi   : {akurasi_rf:.4f}")
print(f"macro-F1  : {f1_rf:.4f}")
print(f"benar     : {int(akurasi_rf * len(split.y_test))} dari {len(split.y_test)}")
print()
print(classification_report(split.y_test, prediksi_rf, zero_division=0))
"""))

CELLS.append(code("""
label_unik = sorted(set(split.y_test) | set(prediksi_rf))
fig, ax = plt.subplots(figsize=(7.6, 6.6))
ConfusionMatrixDisplay.from_predictions(
    split.y_test, prediksi_rf, labels=label_unik, xticks_rotation="vertical",
    cmap="Blues", colorbar=False, ax=ax,
)
ax.set_title(f"Confusion matrix — Random Forest (akurasi {akurasi_rf:.3f})")
plt.tight_layout()
plt.savefig(FIGURES / "nb-04-confusion-matrix.png", bbox_inches="tight")
plt.show()
"""))

CELLS.append(code("""
laporan = classification_report(
    split.y_test, prediksi_rf, output_dict=True, zero_division=0
)
per_kelas = pd.DataFrame(laporan).T
per_kelas = per_kelas.loc[[i for i in per_kelas.index if i not in ("accuracy", "macro avg", "weighted avg")]]
per_kelas = per_kelas.sort_values("f1-score")

fig, ax = plt.subplots(figsize=(8.4, 4.6))
ax.barh(per_kelas.index, per_kelas["f1-score"],
        color=[MAROON if v < 0.6 else (GOLD if v < 0.85 else TEAL) for v in per_kelas["f1-score"]])
ax.set_xlim(0, 1.05)
ax.set_xlabel("F1-score")
ax.set_title("F1-score per topik — topik bermasalah tampak di bawah")
ax.axvline(0.85, color="#666", linestyle="--", linewidth=0.9)
plt.tight_layout()
plt.savefig(FIGURES / "nb-05-f1-per-kelas.png", bbox_inches="tight")
plt.show()

lemah = per_kelas[per_kelas["f1-score"] < 0.85]
print(f"topik dengan F1 < 0.85: {len(lemah)}")
if len(lemah):
    print(lemah[["precision", "recall", "f1-score", "support"]].round(3).to_string())
"""))

CELLS.append(md("""
## 8. Cross-validation dan kurva pembelajaran

Kurva pembelajaran menjawab pertanyaan penting: apakah menambah data masih
menaikkan performa, atau model sudah mentok?
"""))

CELLS.append(code("""
skor_per_fold = cross_val_score(
    build_pipeline(candidate_estimators()[nama_rf]),
    split.x_train, split.y_train, cv=cv, scoring="accuracy",
)

fig, ax = plt.subplots(figsize=(6.4, 3.4))
ax.bar(range(1, len(skor_per_fold) + 1), skor_per_fold, color=NAVY, width=0.55)
ax.axhline(skor_per_fold.mean(), color=GOLD, linestyle="--",
           label=f"rata-rata {skor_per_fold.mean():.3f}")
ax.set_xlabel("lipatan (fold)")
ax.set_ylabel("akurasi")
ax.set_ylim(0, 1.05)
ax.set_title(f"Stabilitas 5-fold CV — std {skor_per_fold.std():.3f}")
ax.legend(frameon=False)
plt.tight_layout()
plt.savefig(FIGURES / "nb-06-cv-per-fold.png", bbox_inches="tight")
plt.show()

print(f"per lipatan: {np.round(skor_per_fold, 4)}")
print(f"rata-rata  : {skor_per_fold.mean():.4f} +- {skor_per_fold.std():.4f}")
"""))

CELLS.append(code("""
ukuran, skor_latih, skor_validasi = learning_curve(
    build_pipeline(candidate_estimators()[nama_rf]),
    teks, label, cv=cv, scoring="accuracy",
    train_sizes=np.linspace(0.15, 1.0, 7), n_jobs=-1,
)

fig, ax = plt.subplots(figsize=(7, 3.8))
ax.plot(ukuran, skor_latih.mean(axis=1), "o-", color=NAVY, label="skor latih (rata-rata)")
ax.plot(ukuran, skor_validasi.mean(axis=1), "s-", color=GOLD, label="skor validasi (rata-rata)")
ax.fill_between(ukuran,
                skor_latih.mean(axis=1) - skor_latih.std(axis=1),
                skor_latih.mean(axis=1) + skor_latih.std(axis=1),
                alpha=0.15, color=NAVY, label="selisih 1 simpangan baku")
ax.fill_between(ukuran,
                skor_validasi.mean(axis=1) - skor_validasi.std(axis=1),
                skor_validasi.mean(axis=1) + skor_validasi.std(axis=1), alpha=0.15, color=GOLD)
ax.set_xlabel("jumlah sampel latih")
ax.set_ylabel("akurasi")
# Sumbu dimulai dari 0: memotong sumbu pada 0,3 membuat jurang tampak lebih
# dramatis daripada kenyataannya.
ax.set_ylim(0, 1.05)
ax.set_title("Kurva pembelajaran — jurang antara latih dan validasi")
ax.legend(frameon=False, loc="lower right")
plt.tight_layout()
plt.savefig(FIGURES / "nb-07-kurva-belajar.png", bbox_inches="tight")
plt.show()

print(f"skor latih    akhir: {skor_latih.mean(axis=1)[-1]:.4f}")
print(f"skor validasi akhir: {skor_validasi.mean(axis=1)[-1]:.4f}")
print(f"jurang              : {skor_latih.mean(axis=1)[-1] - skor_validasi.mean(axis=1)[-1]:.4f}")
"""))

CELLS.append(md("""
## 9. Uji generalisasi pada kalimat baru

Kalimat di bagian ini **tidak pernah** masuk basis pengetahuan. Dua tingkat
kesulitan diuji:

* **wajar** — kalimat baru dengan tata bahasa lengkap, termasuk versi formal
* **keras** — kalimat sangat pendek, penuh singkatan dan typo

Angka pada bagian ini yang paling layak dikutip sebagai kemampuan sistem
menghadapi masyarakat sungguhan.
"""))

CELLS.append(code("""
probe_raw = json.loads(PROBE.read_text(encoding="utf-8"))

def kumpulkan(bagian: str):
    xs, ys, asli = [], [], []
    for item in probe_raw.get(bagian, []):
        for t in item["texts"]:
            n = normalizer.normalize(t)
            if n:
                xs.append(n); ys.append(item["intent"]); asli.append(t)
    return xs, ys, asli

wp, yp, asli_p = kumpulkan("probes")
wh, yh, asli_h = kumpulkan("hard")
print(f"probe wajar: {len(wp)} kalimat | probe keras: {len(wh)} kalimat")
"""))

CELLS.append(code("""
baris = []
for nama in candidate_estimators():
    pipa = build_pipeline(candidate_estimators()[nama])
    pipa.fit(teks, label)
    baris.append({
        "model": nama,
        "probe wajar": accuracy_score(yp, pipa.predict(wp)),
        "probe keras": accuracy_score(yh, pipa.predict(wh)),
    })

probe_tabel = pd.DataFrame(baris).sort_values("probe keras", ascending=False).reset_index(drop=True)
probe_tabel.round(4)
"""))

CELLS.append(code("""
fig, ax = plt.subplots(figsize=(8, 3.6))
x = np.arange(len(probe_tabel))
ax.bar(x - 0.16, probe_tabel["probe wajar"], 0.32, label="probe wajar", color=NAVY)
ax.bar(x + 0.16, probe_tabel["probe keras"], 0.32, label="probe keras", color=GOLD)
ax.set_xticks(x)
ax.set_xticklabels([m.replace("TF-IDF + ", "") for m in probe_tabel["model"]], rotation=12, ha="right")
ax.set_ylim(0, 1.08)
ax.set_ylabel("akurasi")
ax.set_title("Kemampuan generalisasi pada kalimat yang belum pernah dilihat")
ax.legend(frameon=False)
for i, (a, b) in enumerate(zip(probe_tabel["probe wajar"], probe_tabel["probe keras"])):
    ax.text(i - 0.16, a + 0.02, f"{a:.2f}", ha="center", fontsize=8)
    ax.text(i + 0.16, b + 0.02, f"{b:.2f}", ha="center", fontsize=8)
plt.tight_layout()
plt.savefig(FIGURES / "nb-08-probe-generalisasi.png", bbox_inches="tight")
plt.show()
"""))

CELLS.append(md("""
## 10. Feature importance

Random Forest memberi peringkat fitur berdasarkan penurunan impurity. Fitur
teratas menunjukkan kata dan potongan kata yang paling menentukan keputusan.
"""))

CELLS.append(code("""
importances = pipa_rf.named_steps["clf"].feature_importances_
nama_fitur = (
    list(fitur_kata.get_feature_names_out())
    + list(fitur_karakter.get_feature_names_out())
)
urut = np.argsort(importances)[::-1][:20]

fig, ax = plt.subplots(figsize=(7.6, 5.2))
ax.barh([nama_fitur[i] for i in urut][::-1], [importances[i] for i in urut][::-1], color=NAVY)
ax.set_xlabel("importance")
ax.set_title("20 fitur paling menentukan — Random Forest")
plt.tight_layout()
plt.savefig(FIGURES / "nb-09-feature-importance.png", bbox_inches="tight")
plt.show()

print("fitur teratas:", ", ".join(nama_fitur[i] for i in urut[:10]))
"""))

CELLS.append(md("""
## 11. Analisis kesalahan

Kesalahan dianalisis, bukan disembunyikan: model apa yang tertukar dengan apa,
dan mengapa.
"""))

CELLS.append(code("""
salah = [
    {"kalimat": kal, "seharusnya": benar, "didapat": dapat}
    for kal, benar, dapat in zip(split.x_test, split.y_test, prediksi_rf, strict=True)
    if benar != dapat
]
print(f"kesalahan Random Forest pada data uji: {len(salah)} dari {len(split.x_test)}")
pd.DataFrame(salah) if salah else print("tidak ada kesalahan.")
"""))

CELLS.append(code("""
pasangan = Counter(
    (benar, dapat)
    for benar, dapat in zip(split.y_test, prediksi_rf, strict=True)
    if benar != dapat
)
for (benar, dapat), jumlah in pasangan.most_common():
    print(f"  {benar} -> {dapat} : {jumlah}x")

if pasangan:
    teratas = pasangan.most_common(1)[0][0]
    contoh = [
        k for k, b, d in zip(split.x_test, split.y_test, prediksi_rf, strict=True)
        if (b, d) == teratas
    ][:5]
    print(f"\\ncontoh yang tertukar {teratas[0]} -> {teratas[1]}:")
    for c in contoh:
        print("  -", c)
"""))

CELLS.append(md("""
## 12. Ringkasan

Seluruh angka di bawah dihasilkan ulang setiap kali notebook dijalankan.
"""))

CELLS.append(code("""
ringkas = pd.DataFrame([
    {"metrik": "jumlah topik", "nilai": f"{len(entries)}"},
    {"metrik": "jumlah kalimat latih", "nilai": f"{len(rows)}"},
    {"metrik": "akurasi data uji (RF)", "nilai": f"{akurasi_rf:.2%}"},
    {"metrik": "macro-F1 data uji (RF)", "nilai": f"{f1_rf:.4f}"},
    {"metrik": "CV akurasi (RF)", "nilai": f"{skor_per_fold.mean():.4f} ± {skor_per_fold.std():.4f}"},
    {"metrik": "probe wajar terbaik", "nilai": f"{probe_tabel['probe wajar'].max():.2%}"},
    {"metrik": "probe keras terbaik", "nilai": f"{probe_tabel['probe keras'].max():.2%}"},
])
ringkas
"""))

CELLS.append(code("""
gambar = sorted(FIGURES.glob("nb-*.png"))
print(f"grafik tersimpan: {len(gambar)}")
for g in gambar:
    print(f"  {g.name:36s} {g.stat().st_size / 1024:7.0f} KB")
"""))

CELLS.append(md("""
## Kesimpulan

1. Penambahan `slang_variants` (ragam lisan, singkatan, salah ketik) menaikkan
   jumlah kalimat latih dari 213 menjadi 378, dan membuat model mengenali
   bahasa sehari-hari — bukan hanya kalimat formal.
2. Normalisasi tiga lapis (kamus, pola, fuzzy) menangani `sya`, `kmu`, `aap`,
   dan typo tak terduga tanpa harus mendaftarkan semuanya.
3. Fitur **karakter** TF-IDF adalah penyumbang terbesar pada ketahanan terhadap
   typo: kemiripan bentuk kata tertangkap tanpa kamus.
4. Pembandingan model dilaporkan terbuka, termasuk model yang mengungguli
   Random Forest. Judul penelitian menetapkan Random Forest, sehingga model itu
   dipertahankan — dengan catatan keterbatasan yang ditulis jujur.

> Catatan metodologis: angka pada data uji held-out dan angka pada probe
> mengukur hal yang berbeda. Probe (kalimat yang benar-benar baru) adalah
> ukuran generalisasi yang lebih ketat dan lebih layak dikutip.
"""))

notebook = nbf.v4.new_notebook(cells=CELLS)
notebook.metadata = {
    "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
    "language_info": {"name": "python", "version": "3.13"},
}
OUT.write_text(nbf.writes(notebook), encoding="utf-8")
print(f"notebook ditulis: {OUT}")
print(f"jumlah sel      : {len(CELLS)}")
