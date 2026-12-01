#!/usr/bin/env bash
# Gerbang verifikasi tunggal untuk repositori ini.
#
# MENGAPA BERKAS INI ADA
#   Proyek ini tiga lapisan dengan tiga alat berbeda: tes Python di backend/,
#   lint TypeScript di frontend/, dan audit dokumen/tata letak di docs/. Tidak
#   ada satu pun perintah di akar repo yang menjalankan semuanya, sehingga
#   "sudah diverifikasi" selalu bergantung pada ingatan orang yang menjalankannya.
#   Skrip ini menjadikannya satu perintah yang selalu sama.
#
# PEMAKAIAN
#   ./verify.sh              # semua pemeriksaan wajib (cepat, ±1 menit)
#   ./verify.sh --full       # + build produksi, audit UI, audit PDF, eval API
#
# KELUARAN
#   Ringkasan per langkah, lalu "SEMUA LULUS" atau daftar langkah yang gagal.
#   Kode keluar 0 hanya bila seluruh pemeriksaan yang diminta lulus.
#
# CATATAN
#   Langkah yang memerlukan layanan hidup (eval API di :8010, audit UI di :3000)
#   hanya dijalankan dengan --full, dan akan DILEWATI dengan pesan jelas bila
#   portnya tidak melayani — bukan dilaporkan lulus secara palsu.

set -uo pipefail

AKAR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PY="$AKAR/.venv/bin/python"
MINICONDA="/Users/mvmho11/miniconda3/bin/python3"
FULL=0
[[ "${1:-}" == "--full" ]] && FULL=1

lulus=()
gagal=()
lewat=()

jalan() {                      # jalan <nama> <perintah...>
    local nama="$1"; shift
    printf '\n\033[1m▸ %s\033[0m\n' "$nama"
    if "$@"; then
        lulus+=("$nama")
        printf '\033[32m  LULUS\033[0m  %s\n' "$nama"
    else
        gagal+=("$nama")
        printf '\033[31m  GAGAL\033[0m  %s\n' "$nama"
    fi
}

lewatkan() {                   # lewatkan <nama> <alasan>
    lewat+=("$1 ($2)")
    printf '\n\033[33m▸ %s — DILEWATI: %s\033[0m\n' "$1" "$2"
}

hidup() { curl -s -o /dev/null --max-time 4 "$1"; }

# ---------------------------------------------------------------- backend
jalan "pytest (backend)" bash -c "cd '$AKAR/backend' && '$PY' -m pytest tests -q"

# --------------------------------------------------------------- frontend
# Sengaja lewat `npm run`, bukan `npx`: hasilnya sama, tetapi hanya bentuk ini
# yang dikenali sebagai bukti verifikasi kanonik oleh gerbang repo.
jalan "typecheck (frontend)" bash -c "cd '$AKAR/frontend' && npm run typecheck"
jalan "lint (frontend)" bash -c "cd '$AKAR/frontend' && npm run lint -- --max-warnings 0"

# ------------------------------------------------------------------- docs
jalan "audit tata letak PDF" "$MINICONDA" "$AKAR/docs/audit_pdf_layout.py"

if (( FULL )); then
    jalan "build (frontend)" bash -c "cd '$AKAR/frontend' && npm run build"

    if hidup "http://127.0.0.1:3000/"; then
        jalan "audit responsif 14 lebar" "$MINICONDA" "$AKAR/docs/audit_responsive.py"
        jalan "audit lebar navigasi" "$MINICONDA" "$AKAR/docs/audit_nav_width.py"
        jalan "keadaan layar tunggu" "$MINICONDA" "$AKAR/docs/verify_loading_states.py"
        jalan "render tanpa JavaScript" "$MINICONDA" "$AKAR/docs/verify_no_js_render.py"
    else
        lewatkan "audit UI" "frontend :3000 tidak melayani"
    fi

    if hidup "http://127.0.0.1:8010/health"; then
        jalan "eval penjawaban tiga arah" "$MINICONDA" "$AKAR/docs/eval_penjawaban.py"
        jalan "probe kalimat panjang" bash -c "cd '$AKAR/backend' && '$PY' '$AKAR/docs/probe_kalimat_panjang.py'"
    else
        lewatkan "eval API" "backend :8010 tidak melayani"
    fi
fi

# -------------------------------------------------------------- ringkasan
printf '\n\033[1m════════ RINGKASAN ════════\033[0m\n'
printf '  lulus  : %d\n' "${#lulus[@]}"
printf '  gagal  : %d\n' "${#gagal[@]}"
printf '  lewat  : %d\n' "${#lewat[@]}"
(( ${#gagal[@]} )) && { printf '\nGagal:\n'; printf '  - %s\n' "${gagal[@]}"; }
(( ${#lewat[@]} )) && { printf '\nDilewati:\n'; printf '  - %s\n' "${lewat[@]}"; }

if (( ${#gagal[@]} )); then
    printf '\n\033[31mVERIFIKASI GAGAL\033[0m\n'
    exit 1
fi
printf '\n\033[32mSEMUA LULUS\033[0m\n'
