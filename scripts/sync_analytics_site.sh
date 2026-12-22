#!/usr/bin/env bash
# Build homepage KPIs + secondary-role dashboard JSON and push to the analytics site.
#
# Used by .github/workflows/full-parse.yml after CSV export.
#
# Requires env:
#   WSDC_ANALYTICS_DEPLOY_TOKEN — PAT with contents:write on
#     wsdc-analytics/wsdc-analytics.github.io
#
# Optional env:
#   ANALYTICS_REPO   default wsdc-analytics/wsdc-analytics.github.io
#   PIPELINE_DATA    default data  (relative to cwd = pipeline repo root)
#   SITE_YEARS       space-separated years for secondary dashboard (default: 2023..current UTC year)
#   REQUIRE_DEPLOY_TOKEN  if 1, missing WSDC_ANALYTICS_DEPLOY_TOKEN fails the job (full-parse / force-rebuild)
#   REQUIRE_YEAR_CALENDAR if 1 (default), year-calendar build failure exits non-zero
#
# Also rebuilds Time in Division spells JSON (time_in_division_spells.json),
# Event tiers by year (event_tiers_by_year.json), Event Growth Monitor
# (event_growth.json via build_year_event_calendar.py + edition enrich),
# Event Trends L2 awarded points (edition_points.json), and missing city
# boundary polygons (cities.geojson).

set -euo pipefail

ANALYTICS_REPO="${ANALYTICS_REPO:-wsdc-analytics/wsdc-analytics.github.io}"
PIPELINE_DATA="${PIPELINE_DATA:-data}"
WORKDIR="${RUNNER_TEMP:-/tmp}/wsdc-analytics-site-sync"
CURRENT_YEAR="$(date -u +%Y)"
SITE_YEARS="${SITE_YEARS:-$(seq 2023 "${CURRENT_YEAR}" | tr '\n' ' ')}"
REQUIRE_DEPLOY_TOKEN="${REQUIRE_DEPLOY_TOKEN:-0}"
REQUIRE_YEAR_CALENDAR="${REQUIRE_YEAR_CALENDAR:-1}"

if [[ -z "${WSDC_ANALYTICS_DEPLOY_TOKEN:-}" ]]; then
  if [[ "${REQUIRE_DEPLOY_TOKEN}" == "1" ]]; then
    echo "::error::WSDC_ANALYTICS_DEPLOY_TOKEN not set — cannot sync analytics site"
    exit 1
  fi
  echo "::warning::WSDC_ANALYTICS_DEPLOY_TOKEN not set — skipping analytics site sync"
  exit 0
fi

PIPELINE_DATA_ABS="$(cd "${PIPELINE_DATA}" && pwd)"
for required in \
  events_wsdc.csv \
  dancers_results_info.csv \
  dancer_role_info.csv \
  location_info.csv \
  event_editions.csv \
  event_catalog.csv
do
  if [[ ! -f "${PIPELINE_DATA_ABS}/${required}" ]]; then
    echo "::error::Missing ${PIPELINE_DATA_ABS}/${required} — run export before site sync"
    exit 1
  fi
done

rm -rf "${WORKDIR}"
git clone --depth 1 \
  "https://x-access-token:${WSDC_ANALYTICS_DEPLOY_TOKEN}@github.com/${ANALYTICS_REPO}.git" \
  "${WORKDIR}"

echo "Building homepage_kpis.json from ${PIPELINE_DATA_ABS}"
python3 "${WORKDIR}/scripts/build_homepage_kpis.py" \
  --source-dir "${PIPELINE_DATA_ABS}" \
  --output "${WORKDIR}/static/data/homepage_kpis.json"

echo "Building secondary_country_unified.json (years: ${SITE_YEARS})"
# shellcheck disable=SC2086
python3 "${WORKDIR}/scripts/update_secondary_country_unified.py" \
  --source-dir "${PIPELINE_DATA_ABS}" \
  --output "${WORKDIR}/static/data/secondary_country_unified.json" \
  --years ${SITE_YEARS}

PIPELINE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
POINT_SUMMARY_CUTOFF="${POINT_SUMMARY_CUTOFF:-2026-07-28}"
POINT_SUMMARY_REPORT="${POINT_SUMMARY_REPORT:-${PIPELINE_DATA_ABS}/quality_reports/point_summary_last.json}"
echo "Building points_summaries.json (cutoff=${POINT_SUMMARY_CUTOFF})"
if python3 "${PIPELINE_ROOT}/scripts/build_points_summary.py" \
  --data-dir "${PIPELINE_DATA_ABS}" \
  --site-repo "${WORKDIR}" \
  --cutoff "${POINT_SUMMARY_CUTOFF}" \
  --update-window-days 30 \
  --report "${POINT_SUMMARY_REPORT}"
then
  echo "Point Summary build OK"
else
  echo "::warning::Point Summary build failed — continuing without updating points_summaries.json"
  mkdir -p "$(dirname "${POINT_SUMMARY_REPORT}")"
  printf '%s\n' '{"ok":false,"error":"build_points_summary.py failed","created_count":0,"updated_count":0}' \
    > "${POINT_SUMMARY_REPORT}"
fi

CHAMPION_NEWS_CUTOFF="${CHAMPION_NEWS_CUTOFF:-2026-07-25}"
CHAMPION_NEWS_REPORT="${CHAMPION_NEWS_REPORT:-${PIPELINE_DATA_ABS}/quality_reports/champion_news_last.json}"
echo "Building champion_news.json (cutoff=${CHAMPION_NEWS_CUTOFF})"
if python3 "${PIPELINE_ROOT}/scripts/build_champion_news.py" \
  --data-dir "${PIPELINE_DATA_ABS}" \
  --site-repo "${WORKDIR}" \
  --cutoff "${CHAMPION_NEWS_CUTOFF}" \
  --report "${CHAMPION_NEWS_REPORT}"
then
  echo "Champion News build OK"
else
  echo "::warning::Champion News build failed — continuing without updating champion_news.json"
  mkdir -p "$(dirname "${CHAMPION_NEWS_REPORT}")"
  printf '%s\n' '{"ok":false,"error":"build_champion_news.py failed","created_count":0,"updated_count":0}' \
    > "${CHAMPION_NEWS_REPORT}"
fi

YEAR_CAL_REPORT="${YEAR_CAL_REPORT:-${PIPELINE_DATA_ABS}/quality_reports/year_event_calendar_last.json}"
echo "Building events_year_calendar.json"
CALENDAR_OK=0
# Snapshot pre-rebuild growth (HEAD of the fresh clone) so venue pins/hotels
# can be carried forward when no mysqldump is available in CI.
PRIOR_GROWTH="${WORKDIR}/.prior_event_growth.json"
if [[ -f "${WORKDIR}/static/data/event_growth.json" ]]; then
  cp "${WORKDIR}/static/data/event_growth.json" "${PRIOR_GROWTH}"
fi
if python3 "${PIPELINE_ROOT}/scripts/build_year_event_calendar.py" \
  --data-dir "${PIPELINE_DATA_ABS}" \
  --site-repo "${WORKDIR}" \
  --report "${YEAR_CAL_REPORT}"
then
  echo "Year Event Calendar build OK"
  CALENDAR_OK=1
else
  if [[ "${REQUIRE_YEAR_CALENDAR}" == "1" ]]; then
    echo "::error::Year Event Calendar build failed — refusing to leave stale calendar on a successful sync"
    exit 1
  fi
  echo "::warning::Year Event Calendar build failed — continuing without updating events_year_calendar.json / event_growth.json"
fi

echo "Building time_in_division_spells.json"
python3 "${WORKDIR}/scripts/update_time_in_division_spells.py" \
  --source-dir "${PIPELINE_DATA_ABS}" \
  --rules "${WORKDIR}/static/data/rules_advancement_thresholds.json" \
  --output "${WORKDIR}/static/data/time_in_division_spells.json"

echo "Building event_tiers_by_year.json"
python3 "${WORKDIR}/scripts/build_event_tiers_by_year.py" \
  --source-dir "${PIPELINE_DATA_ABS}" \
  --site-repo "${WORKDIR}" \
  --output "${WORKDIR}/static/data/event_tiers_by_year.json"

# event_growth.json is written by build_year_event_calendar.py when --site-repo
# is set. Only enrich / require it when the calendar step succeeded — otherwise
# we would re-stamp a stale cloned file and push it as fresh.
GROWTH_JSON="${WORKDIR}/static/data/event_growth.json"
if [[ "${CALENDAR_OK}" == "1" ]]; then
  if [[ ! -f "${GROWTH_JSON}" ]]; then
    echo "::error::event_growth.json missing after calendar build"
    exit 1
  fi
  echo "Enriching event_growth.json edition numbers"
  python3 "${WORKDIR}/scripts/enrich_event_growth_edition_numbers.py" \
    --growth "${GROWTH_JSON}" \
    --editions "${PIPELINE_DATA_ABS}/event_editions.csv" \
    --aliases "${PIPELINE_ROOT}/transform/knowledge/event_aliases.py"

  # Venue pins: prefer live mysqldump; else carry forward from pre-rebuild JSON.
  WSDC_MYSQL_DUMP="${WSDC_MYSQL_DUMP:-}"
  if [[ -z "${WSDC_MYSQL_DUMP}" ]]; then
    WSDC_MYSQL_DUMP="$(ls -t "${PIPELINE_ROOT}/dumps"/wsdc*.sql 2>/dev/null | head -1 || true)"
  fi
  if [[ -n "${WSDC_MYSQL_DUMP}" && -f "${WSDC_MYSQL_DUMP}" ]]; then
    echo "Enriching event_growth.json venues from ${WSDC_MYSQL_DUMP}"
    python3 "${WORKDIR}/scripts/enrich_event_growth_venues.py" \
      --sql "${WSDC_MYSQL_DUMP}" \
      --growth "${GROWTH_JSON}"
  elif [[ -f "${PRIOR_GROWTH}" ]]; then
    echo "No mysqldump — carrying venue fields from prior event_growth.json"
    python3 "${WORKDIR}/scripts/enrich_event_growth_venues.py" \
      --growth "${GROWTH_JSON}" \
      --prior-growth "${PRIOR_GROWTH}"
  else
    echo "::warning::No mysqldump and no prior growth — venue pins stay at city centroids"
  fi

  # Advisory only: never fails the job. Flags bare NaN / missing city centroids /
  # location_info holes (Event Trends city layer vs dump venue pins).
  echo "Scanning event_growth geo warnings (warn-only)"
  python3 "${PIPELINE_ROOT}/scripts/warn_event_growth_geo.py" \
    --growth "${GROWTH_JSON}" \
    --location-info "${PIPELINE_DATA_ABS}/location_info.csv" \
    --report "${PIPELINE_ROOT}/data/quality_reports/event_growth_geo_warnings.json" \
    --telegram \
    || echo "::warning::warn_event_growth_geo.py exited non-zero — continuing"

  echo "Building edition_points.json"
  python3 "${WORKDIR}/scripts/build_edition_points.py" \
    --source-dir "${PIPELINE_DATA_ABS}" \
    --growth "${GROWTH_JSON}" \
    --rules "${WORKDIR}/static/data/rules_advancement_thresholds.json" \
    --output "${WORKDIR}/static/data/edition_points.json"

  echo "Filling missing city boundary polygons"
  python3 "${WORKDIR}/scripts/build_event_growth_city_boundaries.py" --missing-only

  echo "Checking Event Trends L2 coverage"
  python3 "${PIPELINE_ROOT}/scripts/check_event_trends_site_coverage.py" \
    --growth "${GROWTH_JSON}" \
    --edition-points "${WORKDIR}/static/data/edition_points.json" \
    --cities-geojson "${WORKDIR}/static/data/geo/cities.geojson" \
    --require-cities
fi

python3 "${WORKDIR}/scripts/validate_site_data.py" || {
  echo "::error::Site data validation failed after rebuild"
  exit 1
}

# Bust browser/CDN cache and refresh visible "as of" labels on the secondary dashboard.
AS_OF="$(date -u +%Y-%m-%d)"
CACHE_V="$(date -u +%Y%m%d)-sync"
DASHBOARD_HTML="${WORKDIR}/secondary_role_distribution_dashboard_en.html"
BUBBLE_HTML="${WORKDIR}/interactive_secondary_country_bubble.html"
CALENDAR_HTML="${WORKDIR}/events-calendar.html"
TID_HTML="${WORKDIR}/time_in_division_dashboard_en.html"
ETY_HTML="${WORKDIR}/event_tiers_by_year_dashboard_en.html"
EG_HTML="${WORKDIR}/event_growth_dashboard_en.html"
if [[ -f "${DASHBOARD_HTML}" ]]; then
  sed -i \
    -e "s|(as of [0-9]\{4\}-[0-9]\{2\}-[0-9]\{2\})|(as of ${AS_OF})|g" \
    -e "s|secondary_country_unified.json?v=[0-9]\{8\}[a-z0-9-]*|secondary_country_unified.json?v=${CACHE_V}|g" \
    -e "s|secondary-role-points.js?v=[0-9]\{8\}[a-z0-9-]*|secondary-role-points.js?v=${CACHE_V}|g" \
    "${DASHBOARD_HTML}"
fi
if [[ -f "${BUBBLE_HTML}" ]]; then
  # Legacy standalone bubble page (removed from site main in 69d88fc).
  sed -i \
    -e "s|2026 (partial, as of [0-9]\{4\}-[0-9]\{2\}-[0-9]\{2\})|2026 (partial, as of ${AS_OF})|g" \
    -e "s|secondary_country_unified.json?v=[0-9]\{8\}-[a-z0-9-]*|secondary_country_unified.json?v=${CACHE_V}|g" \
    "${BUBBLE_HTML}"
fi
if [[ -f "${CALENDAR_HTML}" ]]; then
  # Only rewrite YYYYMMDD-slug cache tokens (safe with ' or " around the URL).
  sed -i \
    -e "s|events_year_calendar.json?v=[0-9]\{8\}-[a-z0-9-]*|events_year_calendar.json?v=${CACHE_V}|g" \
    -e "s|event_l2_cards.json?v=[0-9]\{8\}-[a-z0-9-]*|event_l2_cards.json?v=${CACHE_V}|g" \
    -e "s|cities.geojson?v=[0-9]\{8\}-[a-z0-9-]*|cities.geojson?v=${CACHE_V}|g" \
    "${CALENDAR_HTML}"
fi
if [[ -f "${TID_HTML}" ]]; then
  # Bust monolith + shard/index query params (dashboard prefers shards for Updated stamp).
  sed -i \
    -e "s|?v=[0-9]\{8\}-[a-z0-9-]*|?v=${CACHE_V}|g" \
    "${TID_HTML}"
fi
if [[ -f "${ETY_HTML}" ]]; then
  # Do NOT use [^"]* — a single-quoted fetch('...json?v=...') ate the closing
  # quote and blanked Event tiers after the 2026-10-01 sync.
  sed -i \
    -e "s|event_tiers_by_year.json?v=[0-9]\{8\}-[a-z0-9-]*|event_tiers_by_year.json?v=${CACHE_V}|g" \
    "${ETY_HTML}"
fi
if [[ "${CALENDAR_OK}" == "1" && -f "${EG_HTML}" ]]; then
  # Growth uses var DATA_VER for event_growth.json + event_tiers_by_year.json.
  sed -i \
    -e "s|var DATA_VER = \"[^\"]*\"|var DATA_VER = \"${CACHE_V}\"|g" \
    -e "s|eg_dynamics.js?v=[0-9]\{8\}[a-z0-9-]*|eg_dynamics.js?v=${CACHE_V}|g" \
    -e "s|eg_dynamics_panel.js?v=[0-9]\{8\}[a-z0-9-]*|eg_dynamics_panel.js?v=${CACHE_V}|g" \
    "${EG_HTML}"
fi
DYN_PANEL_JS="${WORKDIR}/static/js/eg_dynamics_panel.js"
if [[ "${CALENDAR_OK}" == "1" && -f "${DYN_PANEL_JS}" ]]; then
  sed -i \
    -e "s|edition_points.json?v=[0-9]\{8\}[a-z0-9-]*|edition_points.json?v=${CACHE_V}|g" \
    "${DYN_PANEL_JS}"
fi
echo "Stamped secondary dashboard + calendar + time-in-division + event-tiers + growth as_of=${AS_OF} cache_v=${CACHE_V} calendar_ok=${CALENDAR_OK}"

cd "${WORKDIR}"
git config user.name "github-actions[bot]"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"

git add \
  static/data/homepage_kpis.json \
  static/data/secondary_country_unified.json \
  secondary_role_distribution_dashboard_en.html

# Standalone bubble page was deleted from the analytics site (restyle into the
# Secondary Role Points dashboard). Only stage it if the clone still has it.
if [[ -f interactive_secondary_country_bubble.html ]]; then
  git add interactive_secondary_country_bubble.html
fi

# Only stage Point Summary when the file exists (build may have failed warn-only).
if [[ -f static/data/points_summaries.json ]]; then
  git add static/data/points_summaries.json
fi
if [[ -f static/data/champion_news.json ]]; then
  git add static/data/champion_news.json
fi
if [[ -f static/data/events_year_calendar.json ]]; then
  git add static/data/events_year_calendar.json
fi
if [[ -f static/data/event_l2_cards.json ]]; then
  git add static/data/event_l2_cards.json
fi
if [[ -f static/data/time_in_division_spells.json ]]; then
  git add static/data/time_in_division_spells.json
fi
if [[ -d static/data/time_in_division ]]; then
  git add static/data/time_in_division/
fi
if [[ -f static/data/event_tiers_by_year.json ]]; then
  git add static/data/event_tiers_by_year.json
fi
if [[ -f events-calendar.html ]]; then
  git add events-calendar.html
fi
if [[ -f time_in_division_dashboard_en.html ]]; then
  git add time_in_division_dashboard_en.html
fi
if [[ -f event_tiers_by_year_dashboard_en.html ]]; then
  git add event_tiers_by_year_dashboard_en.html
fi
if [[ "${CALENDAR_OK}" == "1" && -f static/data/event_growth.json ]]; then
  git add static/data/event_growth.json
fi
if [[ "${CALENDAR_OK}" == "1" && -f static/data/edition_points.json ]]; then
  git add static/data/edition_points.json
fi
if [[ "${CALENDAR_OK}" == "1" && -f static/data/geo/cities.geojson ]]; then
  git add static/data/geo/cities.geojson
fi
if [[ "${CALENDAR_OK}" == "1" && -f event_growth_dashboard_en.html ]]; then
  git add event_growth_dashboard_en.html
fi
if [[ "${CALENDAR_OK}" == "1" && -f static/js/eg_dynamics_panel.js ]]; then
  git add static/js/eg_dynamics_panel.js
fi

if git diff --staged --quiet; then
  echo "No analytics site changes to push"
  exit 0
fi

git commit -m "$(cat <<EOF
chore(data): refresh homepage KPIs, secondary-role, Point Summary, Champion News, Calendar, Time in Division, Event tiers, Event Growth, awarded points

Automated push from wsdc-data-pipeline after full-parse / export.
EOF
)"

# Retry push with rebase — bot and pipeline can race on site main.
push_ok=0
for attempt in 1 2 3; do
  if git push origin HEAD; then
    push_ok=1
    break
  fi
  echo "::warning::git push failed (attempt ${attempt}/3); rebasing onto origin/main…"
  git rebase --abort >/dev/null 2>&1 || true
  # Regenerated JSON always conflicts with a racing writer; keep our fresh copy
  # (during rebase, "theirs" is the commit being replayed).
  git fetch origin main && git rebase -X theirs origin/main || true
  sleep $((attempt * 2))
done
if [[ "${push_ok}" -ne 1 ]]; then
  echo "::error::Failed to push analytics site after 3 attempts"
  exit 1
fi
echo "✅ Synced analytics site JSON to ${ANALYTICS_REPO}"
