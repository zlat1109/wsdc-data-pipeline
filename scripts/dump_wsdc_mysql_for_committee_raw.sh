#!/usr/bin/env bash
# Dump live WSDC MySQL (RO tunnel) for committee Drive Raw upload.
#
# Produces ~/Downloads/wsdcMMDDYY.sql (or COMMITTEE_DUMP_OUT), appends a row to
# docs/operations/committee-raw-dumps.md, and prints agent upload next steps.
# Does NOT upload to Google Drive (agent/Playwright — see the ops doc).
#
# Prerequisites: SSH tunnel on WSDC_MYSQL_PORT (default 3307), .env WSDC_MYSQL_*,
# Docker with mysql:8.4 image.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -f "$ROOT/.env" ]]; then
  set -a
  # shellcheck disable=SC1091
  source "$ROOT/.env"
  set +a
fi

: "${WSDC_MYSQL_HOST:=127.0.0.1}"
: "${WSDC_MYSQL_PORT:=3307}"
: "${WSDC_MYSQL_USER:?Set WSDC_MYSQL_USER in .env}"
: "${WSDC_MYSQL_PASSWORD:?Set WSDC_MYSQL_PASSWORD in .env}"
: "${WSDC_MYSQL_DATABASE:=wsdc}"

STAMP="$(date +%m%d%y)"
FILENAME="wsdc${STAMP}.sql"
OUT="${COMMITTEE_DUMP_OUT:-$HOME/Downloads/${FILENAME}}"
LOG_MD="$ROOT/docs/operations/committee-raw-dumps.md"
MYSQL_IMAGE="${COMMITTEE_MYSQL_DUMP_IMAGE:-mysql:8.4}"
WHEN_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

mkdir -p "$(dirname "$OUT")"

# Docker Desktop: container reaches the Mac tunnel via host.docker.internal.
# WSDC_MYSQL_HOST is for local clients (pymysql); mysqldump inside Docker ignores it.
DOCKER_MYSQL_HOST="${COMMITTEE_MYSQL_DOCKER_HOST:-host.docker.internal}"
echo "Dumping live ${WSDC_MYSQL_DATABASE} @ ${DOCKER_MYSQL_HOST}:${WSDC_MYSQL_PORT} (tunnel host env=${WSDC_MYSQL_HOST}) → ${OUT}"

ERR_FILE="$(mktemp)"
set +e
# Password via env (not argv) so it does not show up in `ps`.
docker run --rm \
  -e "MYSQL_PWD=${WSDC_MYSQL_PASSWORD}" \
  "$MYSQL_IMAGE" mysqldump \
  -h "$DOCKER_MYSQL_HOST" -P "$WSDC_MYSQL_PORT" \
  -u "$WSDC_MYSQL_USER" \
  --single-transaction --quick --routines --triggers \
  --set-gtid-purged=OFF --column-statistics=0 \
  --default-character-set=utf8mb4 \
  "$WSDC_MYSQL_DATABASE" >"$OUT" 2>"$ERR_FILE"
EC=$?
set -e

if [[ "$EC" -ne 0 ]]; then
  echo "mysqldump failed (exit ${EC}):" >&2
  cat "$ERR_FILE" >&2
  rm -f "$ERR_FILE" "$OUT"
  exit "$EC"
fi

# RO users often lack PROCESS; tablespace warnings are OK if Dump completed.
if ! grep -q "Dump completed" "$OUT"; then
  echo "Dump file missing 'Dump completed' footer — check tunnel / credentials:" >&2
  cat "$ERR_FILE" >&2
  rm -f "$ERR_FILE" "$OUT"
  exit 1
fi
if [[ -s "$ERR_FILE" ]]; then
  echo "mysqldump stderr (non-fatal if dump completed):"
  cat "$ERR_FILE"
fi
rm -f "$ERR_FILE"

BYTES="$(wc -c <"$OUT" | tr -d ' ')"
echo "OK: ${OUT} (${BYTES} bytes)"

if [[ -f "$LOG_MD" ]] && grep -q '<!-- DUMP_LOG_END -->' "$LOG_MD"; then
  ROW="| ${WHEN_UTC} | ${FILENAME} | ${BYTES} | dumped | path=\`${OUT}\` |"
  # Insert row above the end marker (portable: rewrite via temp file).
  TMP="$(mktemp)"
  awk -v row="$ROW" '
    /<!-- DUMP_LOG_END -->/ { print row }
    { print }
  ' "$LOG_MD" >"$TMP"
  mv "$TMP" "$LOG_MD"
  echo "Logged → ${LOG_MD} (status=dumped)"
else
  echo "Warning: could not append dump log (missing ${LOG_MD} or DUMP_LOG_END marker)" >&2
fi

PLAY_ROOT="${PLAYWRIGHT_MCP_ROOT:-$HOME/.grok/agent-host-daemon/daemon-cwd/.playwright-mcp}"
RAW_URL="https://drive.google.com/drive/folders/1NfcHZyeZrQA4gjZjDi5os5YHVc3svRpc"

cat <<EOF

Next (agent / Playwright — do not skip):
  1. Open ${RAW_URL}
  2. Copy into Playwright allowlist, then file_upload:
       mkdir -p "${PLAY_ROOT}"
       cp -f "${OUT}" "${PLAY_ROOT}/${FILENAME}"
  3. Confirm file in Drive Raw list
  4. Delete local copies:
       rm -f "${OUT}" "${PLAY_ROOT}/${FILENAME}"
  5. Update dump log status to uploaded (or re-run append manually)

See docs/operations/committee-raw-dumps.md
EOF
