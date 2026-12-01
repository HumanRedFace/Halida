#!/usr/bin/env bash
# Menyalakan frontend Halida dengan pola yang sama seperti run_backend.sh.
#
# KENAPA SKRIP INI ADA
#   Backend punya run_backend.sh yang memverifikasi port + endpoint /health dan
#   tidak pernah percaya berkas PID. Frontend hanya dijalankan dengan
#   `npm run dev` polos, sehingga masalah yang menimpa backend — PID basi di
#   berkas, proses mati tetapi berkas masih ada, port dipegang proses lain —
#   pasti terulang di sini tanpa ada yang menyadarinya.
#
#   Pelajaran dari run_backend.sh: berkas PID BUKAN sumber kebenaran. Port yang
#   sedang LISTEN-lah sumber kebenaran.
#
# PEMAKAIAN
#   ./run_frontend.sh            # hentikan yang lama, nyalakan, tunggu HTTP 200
#   ./run_frontend.sh --status   # laporkan PID aktif dan kesehatan
#   ./run_frontend.sh --stop     # hentikan saja

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRONTEND="$ROOT/frontend"
PIDFILE="$ROOT/.frontend.pid"
LOGFILE="$ROOT/.frontend.log"
PORT="${FRONTEND_PORT:-3000}"
URL="http://localhost:$PORT/"

pid_aktif() {
  lsof -iTCP:"$PORT" -sTCP:LISTEN -t 2>/dev/null | head -1
}

siap() {
  [ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "$URL" 2>/dev/null)" = "200" ]
}

lapor() {
  local pid; pid="$(pid_aktif)"
  if [ -z "$pid" ]; then
    echo "frontend : MATI (tidak ada yang memegang :$PORT)"
    return 1
  fi
  echo "frontend : PID $pid di :$PORT"
  if siap; then
    echo "frontend : HTTP 200 di $URL"
    return 0
  fi
  echo "frontend : port dipegang tetapi halaman tidak menjawab 200"
  return 1
}

hentikan() {
  local pid; pid="$(pid_aktif)"
  [ -z "$pid" ] && { rm -f "$PIDFILE"; return 0; }
  kill -TERM "$pid" 2>/dev/null
  for _ in $(seq 1 20); do
    [ -z "$(pid_aktif)" ] && break
    sleep 0.5
  done
  pid="$(pid_aktif)"
  [ -n "$pid" ] && kill -KILL "$pid" 2>/dev/null
  rm -f "$PIDFILE"
  return 0
}

mulai() {
  hentikan
  cd "$FRONTEND" || exit 1

  if [ ! -d node_modules ]; then
    echo "frontend : node_modules belum ada — menjalankan npm install..."
    npm install >>"$LOGFILE" 2>&1 || {
      echo "frontend : npm install GAGAL, lihat $LOGFILE"
      return 1
    }
  fi

  # `npm run dev` menjalankan Next.js; ia sendiri menurunkan proses anak, jadi
  # PID yang dicatat adalah PID npm. Penghentian memakai port, bukan PID ini —
  # itulah sebabnya pid_aktif() menanyakan lsof, bukan membaca berkas.
  nohup npm run dev >"$LOGFILE" 2>&1 &
  echo $! >"$PIDFILE"

  # Next.js butuh waktu kompilasi halaman pertama; 90 detik cukup untuk mesin
  # ini dan masih jauh lebih lama daripada yang dibutuhkan pada percobaan kedua.
  for _ in $(seq 1 90); do
    siap && break
    sleep 1
  done

  if siap; then
    lapor
    return 0
  fi
  echo "frontend : GAGAL SIAP — 90 detik tanpa HTTP 200"
  echo "--- 25 baris terakhir log ---"
  tail -25 "$LOGFILE"
  return 1
}

case "${1:-}" in
  --status) lapor ;;
  --stop)   hentikan && echo "frontend : dihentikan" ;;
  "")       mulai ;;
  *)        echo "pemakaian: $0 [--status|--stop]" >&2; exit 2 ;;
esac
