"""Bangun dataset klasifikasi intent berskala besar dari basis FAQ terkurasi.

    cd backend && ../.venv/bin/python -m training.build_dataset
    cd backend && ../.venv/bin/python -m training.build_dataset --rows 150000

Keluaran:
    data/faq_synthetic.csv         dataset siap latih (teks, intent, grup, split)
    data/faq_synthetic_manifest.json  statistik + cara pembangkitan

Aturan yang dipegang:
  * Label hanya sah karena maksud kalimat TIDAK diubah — yang berubah hanya
    permukaan (ejaan, singkatan, partikel, tanda baca, kata yang dibuang).
  * Setiap baris membawa `group_id` = asal kalimat seed. Pemisahan latih/uji
    dilakukan PER GRUP, bukan per baris, supaya tidak ada variasi dari kalimat
    seed yang sama muncul di dua sisi. Tanpa ini akurasi akan menggelembung.
  * Teks duplikat dibuang; baris identik tidak menambah informasi tetapi
    menggandakan bobot kelas.
  * Jumlah baris per intent disamakan agar tidak ada kelas yang dominan.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

from training.augment import augment

BACKEND = Path(__file__).resolve().parent.parent
SOURCE = BACKEND / "data" / "faq_entries.json"
CSV_OUT = BACKEND / "data" / "faq_synthetic.csv"
MANIFEST_OUT = BACKEND / "data" / "faq_synthetic_manifest.json"

DEFAULT_ROWS = 120_000
RANDOM_SEED = 42

TRAIN_RATIO = 0.80
VAL_RATIO = 0.10
SPLIT_SCALE = 1000  # group_id dipetakan ke 0..999 sebelum dibagi
MAX_ATTEMPTS = 240  # percobaan per baris sebelum satu intent dianggap jenuh


def load_seeds() -> dict[str, list[dict]]:
    """Kumpulkan seluruh kalimat kurasi, dikelompokkan menurut intent."""
    raw = json.loads(SOURCE.read_text(encoding="utf-8"))
    by_intent: dict[str, list[dict]] = defaultdict(list)

    for entry in raw["entries"]:
        intent = entry["intent"]
        kelompok = (
            ("kanonik", entry["question"]),
            ("varian", None),
            ("slang", None),
        )
        by_intent[intent].append(
            {"text": entry["question"], "kind": kelompok[0][0], "faq_id": entry["id"]}
        )
        for text in entry.get("variants", []):
            by_intent[intent].append({"text": text, "kind": "varian", "faq_id": entry["id"]})
        for text in entry.get("slang_variants", []):
            by_intent[intent].append({"text": text, "kind": "slang", "faq_id": entry["id"]})

    return dict(by_intent)


def group_of(intent: str, text: str) -> str:
    """Id grup = sidik jari kalimat seed.

    Semua variasi dari satu kalimat seed mendapat grup yang sama. Ini yang
    membuat pemisahan latih/uji tidak bocor.
    """
    digest = hashlib.sha1(f"{intent}::{text}".encode()).hexdigest()
    return digest[:12]


def split_of(group_id: str) -> str:
    """Tentukan split dari id grup, bukan dari nomor baris.

    Deterministik dan stabil: membangun ulang dataset memberi split yang sama.
    """
    bucket = int(group_id[:8], 16) % SPLIT_SCALE
    if bucket < TRAIN_RATIO * SPLIT_SCALE:
        return "train"
    if bucket < (TRAIN_RATIO + VAL_RATIO) * SPLIT_SCALE:
        return "val"
    return "test"


def build(rows_target: int, seed: int) -> dict:
    rng = random.Random(seed)
    by_intent = load_seeds()
    intents = sorted(by_intent)

    quota = rows_target // len(intents)
    seen: set[str] = set()
    records: list[dict] = []
    teknik = Counter()
    per_intent = Counter()
    seed_used = Counter()

    # Kuota dibagi rata per intent, lalu diisi bergiliran. Bergiliran penting:
    # bila satu intent selesai lebih dulu, intent lain tidak ikut kekurangan.
    pending = {intent: quota for intent in intents}
    while any(value > 0 for value in pending.values()):
        for intent in intents:
            if pending[intent] <= 0:
                continue

            seeds = by_intent[intent]
            # Level 1 dipakai lebih sering: kalimat yang masih wajar lebih
            # penting daripada kalimat yang penuh typo.
            level = rng.choices((1, 2, 3), weights=(5, 3, 2), k=1)[0]
            base = rng.choice(seeds)

            # Bila kalimat seed ini sudah jenuh, coba seed lain pada intent yang
            # sama sebelum menyerah. Tanpa langkah ini, intent dengan kalimat
            # pendek berhenti lebih awal dan jumlah barisnya jadi tidak seimbang.
            text = ""
            teknik_dipakai = ""
            percobaan = 0
            while percobaan < MAX_ATTEMPTS:
                text, teknik_dipakai = augment(base["text"], rng, level)
                kunci = text.lower().strip()
                if kunci not in seen:
                    break
                percobaan += 1
                if percobaan % 2 == 0:
                    # Ganti kalimat dasar tiap dua percobaan gagal.
                    base = rng.choice(seeds)
                level = min(3, level + 1)
            else:
                pending[intent] = 0
                continue

            seen.add(kunci)
            group_id = group_of(intent, base["text"])
            records.append(
                {
                    "text": text,
                    "intent": intent,
                    "group_id": group_id,
                    "split": split_of(group_id),
                    "faq_id": base["faq_id"],
                    "seed_kind": base["kind"],
                    "augment_level": level,
                    "techniques": teknik_dipakai,
                }
            )
            pending[intent] -= 1
            per_intent[intent] += 1
            seed_used[base["text"]] += 1
            teknik[teknik_dipakai] += 1

    rng.shuffle(records)
    return {
        "records": records,
        "stats": {
            "per_intent": dict(per_intent),
            "techniques": dict(teknik.most_common(12)),
            "unique_seeds_used": len(seed_used),
        },
    }


def write_csv(records: list[dict]) -> None:
    CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
    kolom = [
        "text", "intent", "group_id", "split",
        "faq_id", "seed_kind", "augment_level", "techniques",
    ]
    with CSV_OUT.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=kolom)
        writer.writeheader()
        writer.writerows(records)


def write_manifest(records: list[dict], stats: dict, rows_target: int, seed: int) -> dict:
    split_count = Counter(r["split"] for r in records)
    # Jumlah kalimat seed dihitung dari data, bukan ditulis 378. Angka mati itu
    # sempat tertinggal saat topik dokumen ditambahkan dan membuat manifest
    # melaporkan lebih banyak seed terpakai daripada yang tersedia.
    jumlah_seed = sum(
        len([entry["question"], *entry.get("variants", []), *entry.get("slang_variants", [])])
        for entry in json.loads(SOURCE.read_text(encoding="utf-8"))["entries"]
    )
    manifest = {
        "source": str(SOURCE.relative_to(BACKEND)),
        "output": str(CSV_OUT.relative_to(BACKEND)),
        "rows_target": rows_target,
        "rows_actual": len(records),
        "random_seed": seed,
        "intents": len(stats["per_intent"]),
        "per_intent": stats["per_intent"],
        "split_counts": dict(split_count),
        "group_counts": {
            "unique_groups": len({r["group_id"] for r in records}),
            "groups_per_split": {
                split: len({r["group_id"] for r in records if r["split"] == split})
                for split in ("train", "val", "test")
            },
        },
        "unique_seeds_used": stats["unique_seeds_used"],
        "jumlah_seed": jumlah_seed,
        "top_techniques": stats["techniques"],
        "cara_pembangkitan": (
            f"Augmentasi permukaan dari {jumlah_seed} kalimat kurasi manual. Tidak ada kalimat "
            "hukum baru yang dikarang: yang diubah hanya ejaan, singkatan, partikel, "
            "tanda baca, dan pembuangan kata sambung. Karena maksud kalimat tetap, "
            "label intent tetap sahih."
        ),
        "catatan_kebocoran": (
            "Pemisahan latih/val/test memakai group_id (asal kalimat seed), bukan "
            "nomor baris. Semua variasi dari satu kalimat seed berada di split yang sama."
        ),
    }
    MANIFEST_OUT.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=DEFAULT_ROWS, help="target jumlah baris")
    parser.add_argument("--seed", type=int, default=RANDOM_SEED, help="seed acak")
    args = parser.parse_args()

    hasil = build(args.rows, args.seed)
    records = hasil["records"]
    write_csv(records)
    manifest = write_manifest(records, hasil["stats"], args.rows, args.seed)

    print(f"baris ditulis      : {manifest['rows_actual']:,}")
    print(f"intent             : {manifest['intents']}")
    print(f"grup unik (seed)   : {manifest['group_counts']['unique_groups']:,}")
    print(f"split              : {manifest['split_counts']}")
    print(f"grup per split     : {manifest['group_counts']['groups_per_split']}")
    print(f"kalimat seed dipakai: {manifest['unique_seeds_used']}/{manifest['jumlah_seed']}")
    print(f"\nkeluaran: {CSV_OUT}")
    print(f"manifest: {MANIFEST_OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
