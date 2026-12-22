# Analytics site sync (homepage KPIs + secondary-role + Point Summary)

After each successful `full-parse.yml` export, the pipeline rebuilds JSON for
[wsdc-analytics.github.io](https://wsdc-analytics.github.io/) and pushes it.

## What gets updated

| Site surface | File | Builder |
|---|---|---|
| Homepage counters (events / points / dancers) | `static/data/homepage_kpis.json` | analytics `scripts/build_homepage_kpis.py` |
| Secondary-role country dashboard | `static/data/secondary_country_unified.json` | analytics `scripts/update_secondary_country_unified.py` |
| Point Summary catalog | `static/data/points_summaries.json` | pipeline `scripts/build_points_summary.py` |
| Champion News chronology | `static/data/champion_news.json` | pipeline `scripts/build_champion_news.py` |
| Year Event Calendar | `static/data/events_year_calendar.json` | pipeline `scripts/build_year_event_calendar.py` |
| Time in Division dashboard | `static/data/time_in_division_spells.json` | analytics `scripts/update_time_in_division_spells.py` |
| Event tiers by year | `static/data/event_tiers_by_year.json` | analytics `scripts/build_event_tiers_by_year.py` |
| Event Growth Monitor | `static/data/event_growth.json` | pipeline `build_year_event_calendar.py` + site edition enrich + venue enrich (`--sql` or carry-forward) |
| Event Trends L2 awarded points | `static/data/edition_points.json` | analytics `scripts/build_edition_points.py` |
| Event Trends / Calendar city polygons | `static/data/geo/cities.geojson` | analytics `scripts/build_event_growth_city_boundaries.py --missing-only` |

Live:
- https://wsdc-analytics.github.io/index.html?lang=en
- https://wsdc-analytics.github.io/secondary_role_distribution_dashboard_en.html
- https://wsdc-analytics.github.io/points-summary.html
- https://wsdc-analytics.github.io/champion-news.html
- https://wsdc-analytics.github.io/events-calendar.html
- https://wsdc-analytics.github.io/time_in_division_dashboard_en.html
- https://wsdc-analytics.github.io/event_tiers_by_year_dashboard_en.html
- https://wsdc-analytics.github.io/event_growth_dashboard_en.html

See also [point-summary.md](point-summary.md), [champion-news.md](champion-news.md), and [year-event-calendar.md](year-event-calendar.md).

## Event Data Registry (manual, unlisted)

Internal registry of WSDC public results vs Competition Results coverage
(prelims / judges / partners / other divs / scoring software):

- URL: https://wsdc-analytics.github.io/internal/event-data-registry.html
- `noindex` + `robots.txt` `Disallow: /internal/` (not in nav / sitemap)
- **Published page is Lookup-style** (search / theme / year pills + Earlier menu).
  The completeness script writes a **plain** local report only and refuses to
  overwrite Lookup site HTML via `--site-repo` (see guard + refresh checklist in
  [competition-results.md](competition-results.md#event-data-registry-analytics-site)).
- Not part of `full-parse.yml` / `sync_analytics_site.sh` yet — refresh Lookup
  data regions manually after a CR reload; never flatten the year menu with a
  naive `</div>` replace.

## Secret (this repo)

| Secret | Purpose |
|---|---|
| `WSDC_ANALYTICS_DEPLOY_TOKEN` | PAT with **Contents: Read and write** on `wsdc-analytics/wsdc-analytics.github.io` |

Same token family as the bot's analytics deploy secret is fine if it can write to the site repo.

## Flow

```
full-parse.yml / sync-events-list.yml / force-rebuild-calendar-site.yml
  → export.py (data/*.csv)   [force-rebuild: export-only]
  → commit CSV (optional; list-sync may skip if no diff)
  → sync_analytics_site.sh
       clone analytics site
       build homepage_kpis.json + secondary_country_unified.json from data/
       build/merge points_summaries.json (cutoff + 30d window; warn-on-fail)
       build champion_news.json (warn-on-fail)
       build events_year_calendar.json + event_l2_cards.json
         (REQUIRE_YEAR_CALENDAR=1 → hard fail; no silent stale calendar)
       build time_in_division_spells.json (hard fail if builder errors)
       build event_tiers_by_year.json (after L2 cards; hard fail if builder errors)
       event_growth.json (calendar OK only) + edition enrich + venue enrich/SQL-or-carry-forward (hard fail)
       edition_points.json from growth + dancers_results_info.csv (hard fail)
       cities.geojson --missing-only for new Event Trends cities (hard fail if builder missing or a new city stays unresolved)
       check_event_trends_site_coverage.py --require-cities (awarded-points keys and city polygons must cover growth)
       stamp calendar / dashboard / Time in Division / Event tiers / Growth ?v= cache buster
       validate_site_data.py
       commit + push → GitHub Pages
  → Telegram #WSDC_Pipeline_Complete (+ location mismatch cards when findings exist)
```

**Force rebuild after manual DB location repair:** Actions → **Force rebuild calendar/site**
(`force-rebuild-calendar-site.yml`). Sets `REQUIRE_DEPLOY_TOKEN=1` and
`REQUIRE_YEAR_CALENDAR=1`.

**Force rebuild after MySQL dump reload** (exact L2 dancers / dump dates): follow
[mysql-dump-reload.md](mysql-dump-reload.md), then dispatch the same workflow so
export + Pages pick up `competitions_best` and calendar JSON.

Env flags for `sync_analytics_site.sh`:

| Env | Default | Meaning |
|-----|---------|---------|
| `REQUIRE_DEPLOY_TOKEN` | `0` | `1` → missing PAT fails the job (full-parse / force-rebuild) |
| `REQUIRE_YEAR_CALENDAR` | `1` | `1` → calendar build failure exits non-zero |
| `WSDC_MYSQL_DUMP` | _(optional)_ | Path to `wsdc*.sql` for Growth venue enrich; else newest `dumps/wsdc*.sql`, else carry-forward |

## Local paths

| Repo | Path |
|---|---|
| Pipeline | `~/.cursor/projects/python/wsdc-data-pipeline` |
| Analytics site | `~/.cursor/wsdc-analytics-repo` (`wsdc-analytics/wsdc-analytics.github.io`) |

Local rebuild (no CI):

```bash
PIPE=~/.cursor/projects/python/wsdc-data-pipeline/data
SITE=~/.cursor/wsdc-analytics-repo

python3 "$SITE/scripts/build_homepage_kpis.py" \
  --source-dir "$PIPE" --output "$SITE/static/data/homepage_kpis.json"

python3 "$SITE/scripts/update_secondary_country_unified.py" \
  --source-dir "$PIPE" --output "$SITE/static/data/secondary_country_unified.json"

python3 ~/.cursor/projects/python/wsdc-data-pipeline/scripts/build_points_summary.py \
  --data-dir "$PIPE" --site-repo "$SITE" --cutoff 2026-07-28

python3 ~/.cursor/projects/python/wsdc-data-pipeline/scripts/build_champion_news.py \
  --data-dir "$PIPE" --site-repo "$SITE" --cutoff 2026-07-25

# Event Growth first: calendar builder writes event_growth.json when --site-repo is set.
# Awarded points and city polygons must run after this rebuild, not against a stale growth file.
python3 ~/.cursor/projects/python/wsdc-data-pipeline/scripts/build_year_event_calendar.py \
  --data-dir "$PIPE" --site-repo "$SITE"
python3 "$SITE/scripts/enrich_event_growth_edition_numbers.py" \
  --growth "$SITE/static/data/event_growth.json" \
  --editions "$PIPE/event_editions.csv"
# Venue pins: prefer dump; else carry from a prior copy
# python3 "$SITE/scripts/enrich_event_growth_venues.py" --sql dumps/wsdcMMDDYY.sql --growth "$SITE/static/data/event_growth.json"
# python3 "$SITE/scripts/enrich_event_growth_venues.py" --growth "$SITE/static/data/event_growth.json" --prior-growth /tmp/prior_event_growth.json

python3 "$SITE/scripts/update_time_in_division_spells.py" \
  --source-dir "$PIPE" \
  --rules "$SITE/static/data/rules_advancement_thresholds.json" \
  --output "$SITE/static/data/time_in_division_spells.json"

python3 "$SITE/scripts/build_event_tiers_by_year.py" \
  --source-dir "$PIPE" \
  --site-repo "$SITE" \
  --output "$SITE/static/data/event_tiers_by_year.json"

python3 "$SITE/scripts/build_edition_points.py" \
  --source-dir "$PIPE" \
  --growth "$SITE/static/data/event_growth.json" \
  --rules "$SITE/static/data/rules_advancement_thresholds.json" \
  --output "$SITE/static/data/edition_points.json"

# CI cache is empty, so the builder seeds from published cities.geojson first.
# --missing-only fetches only cities absent from that seed; a full rebuild still
# re-queries alias cities and weak hits.
python3 "$SITE/scripts/build_event_growth_city_boundaries.py" --missing-only

python3 ~/.cursor/projects/python/wsdc-data-pipeline/scripts/check_event_trends_site_coverage.py \
  --growth "$SITE/static/data/event_growth.json" \
  --edition-points "$SITE/static/data/edition_points.json" \
  --cities-geojson "$SITE/static/data/geo/cities.geojson" \
  --require-cities

cd "$SITE" && python3 scripts/validate_site_data.py
# then commit static/data/*.json and push main → Pages
```

## Manual CI-style run

```bash
export WSDC_ANALYTICS_DEPLOY_TOKEN='ghp_...'
bash scripts/sync_analytics_site.sh
```

## Not rebuilt by full-parse

These stay manual or on a separate cadence:

- Tableau embeds (`dashboard.html`, navigator, rankings, dancer profile, city clouds) refresh from committed pipeline CSVs.
- Event Data Registry / Lookup (`internal/`) after a Competition Results reload.
- Published article HTML and article-only research JSON (`division_transition_metrics.json`, `three_year_rule_metrics.json`, `dual_metrics_by_year.json`).
- `articles.json`, `reactions.json`, `rules_advancement_thresholds.json`.

## Extending later (articles)

Article HTML under the analytics repo can get similar rebuild steps once generators
are stable; keep them behind the same script or a sibling `sync_analytics_articles.sh`.
