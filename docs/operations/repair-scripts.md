# Repair scripts

One-off database maintenance scripts. **Always run `--dry-run` first.** Prefer Supabase branch snapshot before `--apply` on production.

**Policy (audit 2026-09):** new repairs go into `transform/knowledge/corrections/*.yaml` + a regression test + quality gate. Historical one-shots live in `archive/repair_scripts/`; `scripts/repair_*.py` wrappers only print a deprecation warning and run the archive copy.

## Recommended order (audit remediation)

```bash
python scripts/audit_event_splits.py --output-dir data/quality_reports

python scripts/merge_event_ids.py --dry-run
python scripts/merge_event_ids.py --apply

python scripts/repair_divisions.py --dry-run
python scripts/repair_divisions.py --apply

python scripts/repair_locations.py

python scripts/dedupe_core_data.py --dry-run    # duplicate results / bloated locations (see below)
python scripts/dedupe_core_data.py --apply

python scripts/repair_results_location.py --dry-run   # if location_id gaps remain
python scripts/repair_results_location.py --apply
# Staging CSV uses postgres-style t/f for coordinates_valid; promote_core.sql and
# repair_results_location both map t/f/true/false via db/csv_bool.py.

python scripts/cleanup_event_catalog.py --dry-run
python scripts/cleanup_event_catalog.py --apply

python scripts/reconcile_points_history.py --dry-run
python scripts/reconcile_points_history.py --apply

python scripts/reconcile_roles_history.py --dry-run
python scripts/reconcile_roles_history.py --apply

python scripts/reconcile_names_history.py --dry-run
python scripts/reconcile_names_history.py --apply

python scripts/split_legacy_role_history.py --csv path/to/changed_dancer_role_info.csv --dry-run
python scripts/split_legacy_role_history.py --csv path/to/changed_dancer_role_info.csv --apply

python scripts/seed_dancer_aliases.py --apply

python scripts/monitor_data_quality.py
python export.py --output-dir data
# export.py re-applies EVENT_NAME_LOCATION_OVERRIDES after COPY; if you
# refresh CSVs another way, run the apply script explicitly:
# python scripts/apply_event_name_location_overrides_csv.py --apply
```

Note: `repair_locations.py` has no `--dry-run`; it always applies corrections.
After any DB→CSV export, overrides must land on `dancers_results_info` /
`event_editions` / `events_wsdc` (stale Supabase otherwise undoes Champion News
fixes). `export.py` does this automatically.

## Script reference

| Script | Purpose | Mutates DB |
|--------|---------|------------|
| `audit_event_splits.py` | Classify duplicate event_name → event_id pairs | No |
| `merge_event_ids.py` | Remap `core.results.event_id` (geo gate) | Yes |
| `repair_divisions.py` | Normalize All-Stars, Champions, Masters | Yes |
| `repair_locations.py` | Apply location corrections + enrich | Yes |
| `dedupe_core_data.py` | Remove duplicate results + collapse duplicate locations | Yes |
| `repair_results_location.py` | Backfill missing `location_id` on results | Yes |
| `cleanup_event_catalog.py` | Phantom ids, inactive empty catalog rows | Yes |
| `reconcile_points_history.py` | Fix SCD2 drift vs core snapshot | Yes |
| `reconcile_roles_history.py` | Fix division history drift vs core.dancer_roles | Yes |
| `reconcile_names_history.py` | Fix name history drift vs core.dancers | Yes |
| `split_legacy_role_history.py` | Rebuild role + name history from legacy CSV | Yes |
| `seed_dancer_aliases.py` | Seed core.dancer_aliases from knowledge map | Yes |
| `backfill.py` | Initial CSV → staging → core + full history backfill | Yes |
| `close_parse_runs.py` | Close stuck `running` parse_runs | Yes |
| `apply_event_name_location_overrides_csv.py` | Remap local export CSV `location_id` from `EVENT_NAME_LOCATION_OVERRIDES` | No (CSV only) |
| `audit_event_location_mismatches.py` | Find shared wrong location_id / calendar mismatches | No |
| `repair_location_poison_aug2026.py` | One-off remap of shared-wrong `location_id` on known series (NZ, Philly, Montreal, DCSX, Nordic, BudaFest, Westie Spring, French Open, Swing in Bloom, Finnfest, Neverland, Korean Open) | Yes |
| `repair_bavarian_allstar_roles_2026.py` | Flip Bavarian Open 2026 All-Star roles that contradict `dominate_role` + move points between Leader/Follower buckets | Yes |
| `purge_bavarian_allstar_phantom_points_history.py` | Delete one-day wrong-role All-Star history so Tableau `changed_*` does not keep showing phantom follower/leader totals | Yes |
| `repair_ndr_highest_from_points.py` | Recompute `non_dominate_role_highest_*` from `core.dancer_points` (fixes Dancer Profile secondary bar) | Yes |

## repair_bavarian_allstar_roles_2026.py

WSDC published Bavarian Open 2026 All-Star with leader/follower roles swapped for
most rows. This script flips mismatched `core.results.role` values and transfers
the same points in `core.dancer_points`. The same rule is also applied in
`preprocess_with_log` so the next full parse does not resurrect the bug — remove
both once WSDC republishes correct roles.

```bash
python scripts/repair_bavarian_allstar_roles_2026.py --dry-run
python scripts/repair_bavarian_allstar_roles_2026.py --apply
python scripts/reconcile_points_history.py --apply
python scripts/purge_bavarian_allstar_phantom_points_history.py --apply
python scripts/repair_ndr_highest_from_points.py --apply
python scripts/reconcile_roles_history.py --apply
python export.py --output-dir data
```

After the role repair, also purge the one-day wrong-role SCD2 intervals so
`changed_dancer_points_info.csv` does not leave Tableau showing e.g. Joshua
Schubert Follower All-Star = 8. Newer `reconcile_points_history` writes a 0
tombstone when a core bucket disappears.

The Dancer Profile secondary bar reads **`dancer_role_info.non_dominate_role_highest_*`**,
not `dancers_points_info` — recompute those fields from points after the swap.

## repair_location_poison_aug2026.py

Remaps poisoned `location_id` values on `core.results`, `core.event_editions`, and
`core.edition_location_baseline` for series where WSDC reused a foreign city's id.
Also refreshes `core.event_catalog.typical_*` for affected `event_id`s.

```bash
python scripts/repair_location_poison_aug2026.py --dry-run
python scripts/repair_location_poison_aug2026.py --apply
python export.py --output-dir data
```

After `--apply`, run **Force rebuild calendar/site** (or wait for the next export
sync) so analytics Pages reflect the repaired locations.


In-place cleanup for **already loaded** Supabase data — same rules as preprocess (`dedupe_result_rows` + `dedupe_location_info` from PR #14). Does **not** re-fetch dancers from WSDC.

### When to use

| Situation | Use this script? |
|-----------|------------------|
| `core.results` has exact duplicate rows (export row count > unique competitive keys; e.g. +77 rows) | **Yes** |
| `core.locations` is inflated (many `location_id` for the same city: Phoenix USA variants, London UK variants) | **Yes** |
| Fix needed **without** waiting for a full parse / full reload | **Yes** |
| After **full parse on `main` with PR #14+** (preprocess dedupes before load) | **No** — preventive only |
| Missing / NULL `location_id` on results | **No** — use `repair_results_location.py` |
| Singapore ids 244/350 only | **No** — use `merge_location_ids.py` (this script also handles broader city dedupe) |
| Wrong `event_id` / event name splits | **No** — use `merge_event_ids.py` |

### What it does

1. Deletes duplicate `core.results` rows (keeps lowest `result_id` per business key: dancer, event, division, role, date, result, points, location).
2. Remaps `location_id` on `core.results`, `core.event_instances`, `core.event_editions` to canonical ids.
3. Deletes redundant `core.locations` rows.
4. Rebuilds event catalog + `ANALYZE`.

```bash
python scripts/dedupe_core_data.py --dry-run
python scripts/dedupe_core_data.py --apply
python scripts/validate_supabase_quality.py
python export.py --output-dir data   # optional: refresh CSVs (+ re-applies location overrides)
```

## merge_location_ids.py

Remaps `LOCATION_ID_MERGE_MAP` in `transform/knowledge/locations.py` (duplicate cities, venue labels, country typos). Also applies `LOCATION_ID_CORRECTIONS` (field patches) and clears `event_state` for non-US countries.

```bash
python scripts/merge_location_ids.py --dry-run
python scripts/merge_location_ids.py --apply
```

Updates `core.results`, `core.event_instances`, `core.event_editions`, deletes merged rows, rebuilds event catalog. Use for known duplicate pairs (Amsterdam 373→191, Anaheim 291→23, Boston Club 334→Düsseldorf 127, etc.) — see merge map in `locations.py`.

## sync_dump_edition_dates.py

One-shot backfill of `start_date` / `end_date` from WSDC
`competitionevents` (not part of every parse).

- Input: `dumps/competitionevents_dates.tsv` (gitignored; series `event_id`, not
  `competitionevents.id`), or extract with `--source live|docker`
- Match: series id → `MERGE_EVENT_ID_MAP` → existing `event_editions` only
- Auto-write: our month stubs (`NULL` or same-month `01`…`01`) when dump has
  day-precision → `edition_calendar_dates` (`date_source=wsdc_dump`) + enrich
- Conflicts (day≠day): report only → manual review
- Upsert guard in `db/edition_calendar.py`: month-stub calendar scrape cannot
  clobber day-precision; past day-precision locked against calendar overwrite

```bash
# Live RO (SSH tunnel + WSDC_MYSQL_*):
python scripts/sync_dump_edition_dates.py --source live --dry-run
python scripts/sync_dump_edition_dates.py --source live --apply --export --build-year-calendar

# Existing TSV / Docker extract:
python scripts/sync_dump_edition_dates.py --dry-run
python scripts/sync_dump_edition_dates.py --apply --export --build-year-calendar
```

**After `--apply` (required dependents):**

```bash
python export.py --output-dir data
python scripts/build_year_event_calendar.py --data-dir data
# or use --export --build-year-calendar on the apply command above
```

Commit refreshed `data/event_editions.csv` + `data/edition_calendar_dates.csv` (and year-calendar JSON if shipping the site) so Tableau / analytics stay in sync with Supabase.

Report: `data/quality_reports/dump_edition_dates_report.json` (+ `.csv`).

## load_competition_results.py

Load Competition Results parquet into `core.cr_*` (scrape layer parallel to
`core.results`). Full runbook: [competition-results.md](competition-results.md).

```bash
python scripts/load_competition_results.py --cr-path "$CR_RESULTS_PATH" --dry-run
python scripts/load_competition_results.py --cr-path "$CR_RESULTS_PATH" --apply --migrate
python scripts/load_competition_results.py --check-conflicts
```

## load_competitions_from_dump.py

One-shot load of exact WCS headcounts from MySQL `competitions` into
`core.competitions` (parallel to estimated `edition_division_tiers`).

- Input: `--source live` (tunnel + `WSDC_MYSQL_*`) or `--source docker`
  (`wsdc-clone`) → `dumps/competitions_wcs.tsv` (gitignored); or `--skip-extract`
- Match: same `competitionevents` → `event_editions` logic as dump dates
- Keeps unmatched rows (`edition_id NULL`) for investigation
- Skips Lindy / non-WCS; maps dump division ids onto `core.levels.level_id`

```bash
python scripts/load_competitions_from_dump.py --source live --dry-run
python scripts/load_competitions_from_dump.py --source live --apply
# fallback Docker clone:
python scripts/load_competitions_from_dump.py --dry-run
python scripts/load_competitions_from_dump.py --apply
```

Report: `data/quality_reports/competitions_load.json` (match rates + tier range crosscheck).

Analytics: use **`export.competitions_best`** (one row per `edition_id`+`level`).
`core.competitions` keeps full dump lineage — multiple `competitionevents` can
share a calendar month and must not be summed raw.

**Upsert precedence** (`db/edition_calendar.py`):

| Existing | Incoming | Result |
|----------|----------|--------|
| `wsdc_events_list` | any | overwrite |
| same `date_source` | same | overwrite |
| any month-stub / null | `wsdc_dump` day-range | overwrite |
| day-precision | `wsdc_dump` | keep existing |
| day-precision | `wsdc_calendar` month stub | keep existing |
| past day-precision | `wsdc_calendar` | keep existing |
| future day-precision | `wsdc_calendar` day-range | overwrite |

## merge_event_ids.py

Requires geo match per [../policies/event-geo-dedup.md](../policies/event-geo-dedup.md).

- Updates `core.results.event_id`
- Inserts `core.event_aliases`
- Marks source catalog `registry_status = merged`
- Calls `rebuild_event_catalog`

## reconcile_points_history.py

Closes stale open intervals; inserts missing open rows from `core.dancer_points`.

Target: `points_history_drift = 0` in monitor.

## cleanup_event_catalog.py

- Phantom title ghosts (MADjam, Midnight Madness, UK WCS, USA Grand Nationals, Kazan) → `registry_status = merged` + alias to live canonical ids (see `db/catalog_registry.py`)
- Remaining empty catalog rows → `registry_status = inactive`

## close_parse_runs.py

Close `history.parse_runs` stuck in `status='running'` longer than
`--min-age-minutes` (default **90** for manual; probe auto-close uses **240**
via `AUTO_CLOSE_STUCK_PARSE_MIN_AGE_MINUTES` so a live full-parse is not killed).

```bash
python scripts/close_parse_runs.py --dry-run
python scripts/close_parse_runs.py --apply
python scripts/close_parse_runs.py --apply --min-age-minutes 0   # all running
```

`check-updates` auto-closes when `AUTO_CLOSE_STUCK_PARSE_RUNS=1` (default) at the
**240m** threshold and reports it on the probe Telegram message.

Valid statuses: `running`, `success`, `failed`, `skipped`.

## Related

- [quality-monitoring.md](quality-monitoring.md)
- [../database/migrations.md](../database/migrations.md)
