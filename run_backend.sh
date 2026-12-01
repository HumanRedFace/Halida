#!/usr/bin/env bash
# Menyalakan ulang backend Halida tanpa memicu notifikasi SIGTERM.
#
# KENAPA SKRIP INI ADA
#   Sebelumnya backend dinyalakan dengan pelacakan notifikasi penyelesaian.
#   Server uvicorn tidak pernah "selesai", jadi setiap kali dihentikan untuk
#   restart, pelacak melaporkannya sebagai exit -15 (SIGTERM) — padahal itu
#   penghentian yang disengaja. Lima notifikasi palsu muncul dari kebiasaan itu.
#
#   Aturan yang benar: proses panjang umur dijalankan diam, dan statusnya
#   dibuktikan lewat PID di berkas + health check, bukan lewat notifikasi.
#
# PEMAKAIAN
#   ./run_backend.sh            # hentikan yang lama, nyalakan yang baru, tunggu siap
#   ./run_backend.sh --status   # laporkan PID aktif dan kesehatan tanpa restart
#   ./run_backend.sh --stop     # hentikan saja

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$ROOT/backend"
PIDFILE="$ROOT/.backend.pid"
LOGFILE="$ROOT/.backend.log"
PORT=8010
HEALTH="http://127.0.0.1:$PORT/health"

py() { "$ROOT/.venv/bin/python" "$@"; }

pid_aktif() {
  # PID yang benar-benar memegang port. Berkas PID bisa basi setelah crash,
  # jadi port adalah sumber kebenaran — bukan isi berkas.
  lsof -iTCP:"$PORT" -sTCP:LISTEN -t 2>/dev/null | head -1
}

sehat() {
  [ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "$HEALTH" 2>/dev/null)" = "200" ]
}

lapor() {
  local pid; pid="$(pid_aktif)"
  if [ -z "$pid" ]; then
    echo "backend : MATI (tidak ada yang memegang :$PORT)"
    return 1
  fi
  echo "backend : PID $pid di :$PORT"
  if sehat; then
    curl -s --max-time 8 "$HEALTH"; echo
    return 0
  fi
  echo "backend : port dipegang tetapi /health tidak menjawab"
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
  # Masih hidup setelah 10 detik: hentikan paksa, karena port tersandera.
  pid="$(pid_aktif)"
  [ -n "$pid" ] && kill -KILL "$pid" 2>/dev/null
  rm -f "$PIDFILE"
  return 0
}

mulai() {
  hentikan
  cd "$BACKEND" || exit 1
  # nohup + & : proses lepas dari sesi ini sehingga tidak ada pelacak yang
  # menunggu "selesai" dan tidak ada notifikasi saat nanti dihentikan.
  nohup ../.venv/bin/python -m uvicorn app.main:app \
    --host 127.0.0.1 --port "$PORT" >"$LOGFILE" 2>&1 &
  echo $! >"$PIDFILE"

  for _ in $(seq 1 60); do
    sehat && break
    sleep 1
  done

  if sehat; then
    lapor
    return 0
  fi
  echo "backend : GAGAL SIAP — 60 detik tanpa /health 200"
  echo "--- 25 baris terakhir log ---"
  tail -25 "$LOGFILE"
  return 1
}

case "${1:-}" in
  --status) lapor ;;
  --stop)   hentikan && echo "backend : dihentikan" ;;
  "")       mulai ;;
  *)        echo "pemakaian: $0 [--status|--stop]" >&2; exit 2 ;;
esac
