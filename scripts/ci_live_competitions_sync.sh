#!/usr/bin/env bash
# Refresh core.competitions + edition day-dates from live WSDC MySQL via SSH tunnel.
#
# Required env (GitHub Actions secrets → env):
#   WSDC_SSH_PRIVATE_KEY  — bastion private key (PEM)
#   WSDC_BASTION_HOST     — e.g. ec2-52-12-199-36.us-west-2.compute.amazonaws.com
#   WSDC_BASTION_USER     — e.g. ec2-user
#   WSDC_RDS_HOST         — e.g. wsdc-alpha....rds.amazonaws.com
#   WSDC_MYSQL_USER / WSDC_MYSQL_PASSWORD / WSDC_MYSQL_DATABASE
# Supabase DB_* must already be set (upsert target).
#
# Bastion security group must allow this runner's egress IP (GitHub-hosted
# runners change IPs — prefer a self-hosted runner on an allowlisted IP).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

if [[ -z "${WSDC_SSH_PRIVATE_KEY:-}" || -z "${WSDC_BASTION_HOST:-}" || -z "${WSDC_RDS_HOST:-}" ]]; then
  echo "::warning::Live competitions sync skipped — missing WSDC_SSH_PRIVATE_KEY / WSDC_BASTION_HOST / WSDC_RDS_HOST"
  echo "Configure repo secrets (see docs/operations/mysql-dump-reload.md) or disable sync_live_competitions."
  exit 0
fi

if [[ -z "${WSDC_MYSQL_USER:-}" || -z "${WSDC_MYSQL_PASSWORD:-}" ]]; then
  echo "::warning::Live competitions sync skipped — missing WSDC_MYSQL_USER / WSDC_MYSQL_PASSWORD"
  exit 0
fi

BASTION_USER="${WSDC_BASTION_USER:-ec2-user}"
LOCAL_PORT="${WSDC_MYSQL_TUNNEL_PORT:-3307}"
PY="${PYTHON:-python}"

KEY_FILE="$(mktemp)"
TUNNEL_PID=""
cleanup() {
  if [[ -n "${TUNNEL_PID}" ]] && kill -0 "${TUNNEL_PID}" 2>/dev/null; then
    kill "${TUNNEL_PID}" 2>/dev/null || true
    wait "${TUNNEL_PID}" 2>/dev/null || true
  fi
  rm -f "${KEY_FILE}"
}
trap cleanup EXIT

umask 077
printf '%s\n' "${WSDC_SSH_PRIVATE_KEY}" >"${KEY_FILE}"
chmod 600 "${KEY_FILE}"

echo "Opening SSH tunnel localhost:${LOCAL_PORT} → ${WSDC_RDS_HOST}:3306 via ${BASTION_USER}@${WSDC_BASTION_HOST}"
ssh -i "${KEY_FILE}" -N \
  -o BatchMode=yes \
  -o StrictHostKeyChecking=accept-new \
  -o ExitOnForwardFailure=yes \
  -o ServerAliveInterval=30 \
  -o ServerAliveCountMax=3 \
  -L "${LOCAL_PORT}:${WSDC_RDS_HOST}:3306" \
  "${BASTION_USER}@${WSDC_BASTION_HOST}" &
TUNNEL_PID=$!

for _ in $(seq 1 30); do
  if ! kill -0 "${TUNNEL_PID}" 2>/dev/null; then
    echo "::error::SSH tunnel process exited early (bastion allowlist / key / host?)"
    exit 1
  fi
  if (echo >/dev/tcp/127.0.0.1/"${LOCAL_PORT}") >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

export WSDC_MYSQL_HOST=127.0.0.1
export WSDC_MYSQL_PORT="${LOCAL_PORT}"
export WSDC_MYSQL_DATABASE="${WSDC_MYSQL_DATABASE:-wsdc}"

echo "Extract + upsert competitions (live)"
"${PY}" scripts/load_competitions_from_dump.py --source live --apply

echo "Extract + upsert edition dates (live)"
"${PY}" scripts/sync_dump_edition_dates.py --source live --apply

mkdir -p data/quality_reports
# Marker for the workflow re-export step (not committed; job workspace only).
touch data/quality_reports/.live_competitions_synced
if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
  echo "applied=true" >>"${GITHUB_OUTPUT}"
fi

echo "Live competitions sync OK"