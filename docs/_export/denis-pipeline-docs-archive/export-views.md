# Export views

Read-only `export.*` views define the Tableau CSV contract. `export.py` copies each view to `data/*.csv`.

## Default export map

From `export.py` (auto-synced by `scripts/sync_docs.py`):

<!-- docs-sync:export-map -->
| View | CSV file | In default export |
|------|----------|-------------------|
| `export.dancers_points_info` | `dancers_points_info.csv` | Yes |
| `export.dancer_role_info` | `dancer_role_info.csv` | Yes |
| `export.dancers_results_info` | `dancers_results_info.csv` | Yes |
| `export.location_info` | `location_info.csv` | Yes |
| `export.events_wsdc` | `events_wsdc.csv` | Yes |
| `export.event_catalog` | `event_catalog.csv` | Yes |
| `export.event_editions` | `event_editions.csv` | Yes |
| `export.scheduled_events` | `scheduled_events.csv` | Yes |
| `export.edition_calendar_dates` | `edition_calendar_dates.csv` | Yes |
| `export.tier_rules` | `tier_rules.csv` | Yes |
| `export.edition_division_tiers` | `edition_division_tiers.csv` | Yes |
| `export.edition_division_entries` | `edition_division_entries.csv` | Yes |
| `export.competitions_best` | `competitions_best.csv` | Yes |
| `export.cr_skill_entrants` | `cr_skill_entrants.csv` | Yes |
| `export.edition_location_baseline` | `edition_location_baseline.csv` | Yes |
| `export.edition_attributes` | `edition_attributes.csv` | Yes |
| `export.edition_status_history` | `edition_status_history.csv` | Yes |
| `export.metros` | `metros.csv` | Yes |
| `export.venues` | `venues.csv` | Yes |
| `export.officials` | `officials.csv` | Yes |
| `export.edition_officials` | `edition_officials.csv` | Yes |
| `export.changed_dancer_points_info` | `changed_dancer_points_info.csv` | Yes |
| `export.changed_dancer_role_info` | `changed_dancer_role_info.csv` | Yes |
| `export.changed_dancer_name_info` | `changed_dancer_name_info.csv` | Yes |
| `export.results_by_event` | `results_by_event.csv` | No (`--include-results-by-event`) |
| `export.dancers_results_with_name` | `dancers_results_with_name.csv` | No (`--include-results-with-name`) |
| `derived.divisional_structure` | `divisional_structure.csv` | Yes (post-export) |
| `derived.divisional_structure_only_dominate_role` | `divisional_structure_only_dominate_role.csv` | Yes (post-export) |
| `derived.dancer_transitions` | `dancer_transitions.csv` | Yes (post-export) |
<!-- /docs-sync:export-map -->

Not wired in `export.py` (document manually when added):

| View | CSV file | Notes |
|------|----------|-------|
| `export.geo_events` | — | Query in Supabase or extend `export.py` |
| `export.results_by_geo_event` | — | Optional large export |
| `export.completed_event_editions` | — | Live VIEW (034); completed editions for analytics / site |
| `export.scheduled_event_editions` | — | Not in default export |
| `export.scheduled_events_legacy` | — | Deprecated; query manually if needed |
| `export.competitions` | — | Full dump competitions (prefer `competitions_best` CSV) |
| `export.cr_editions` | — | Competition Results editions (Supabase only) |
| `export.edition_attributes` | `edition_attributes.csv` | Todd Event Editions attrs |
| `export.edition_status_history` | `edition_status_history.csv` | cancelled / hiatus / no_results |
| `export.metros` | `metros.csv` | Metro dim |
| `export.venues` | `venues.csv` | Deduped venues |
| `export.officials` | `officials.csv` | Results Form people |
| `export.edition_officials` | `edition_officials.csv` | Edition × official |
| `export.cr_round_results` | — | CR competitor rows (Supabase only) |
| `export.cr_judge_marks` | — | CR judge marks long-form (Supabase only) |
| `export.cr_finals_vs_scored` | — | CR finals vs `core.results` (`unscored_finalist`) |

## export.dancers_points_info

**Source:** `core.dancer_points`

| Column | Type | Description |
|--------|------|-------------|
| dancer_id | int | Dancer id |
| role | text | Leader / Follower |
| dance | text | Dance |
| level | text | Level |
| total_points | int | Points |
| update_date | date | API update date |

## export.dancer_role_info

**Source:** `core.dancer_roles` JOIN `core.dancers`

| Column | Type | Description |
|--------|------|-------------|
| dancer_id | int | Dancer id |
| dancer_name | text | Name |
| dominate_role | text | Primary role |
| dominate_required | text | Required level |
| dominate_allowed | text | Allowed |
| non_dominate_role | text | Secondary role |
| non_dominate_required | text | Required |
| non_dominate_allowed | text | Allowed |
| non_dominate_recommended | text | Recommended |
| non_dominate_role_highest_level_points | text | Points |
| non_dominate_role_highest_level | text | Level |
| update_date | date | Snapshot date |

## export.dancers_results_info

**Source:** `core.results` LEFT JOIN `core.events`

Legacy column names preserved for old workbooks.

| Column | Type | Description |
|--------|------|-------------|
| dancer_id | int | Dancer |
| event_dance | text | `results.dance` |
| event_competition | text | `results.division` |
| event_role | text | Lowercase role |
| event_result | text | `result_raw` |
| event_points | int | Points |
| event_name | text | `events.name` or `event_name_raw` |
| location_id | int | Location FK |
| event_year | int | Year |
| event_month | int | Month |
| event_year_and_month | date | Edition date |
| event_result_standardized | text | `result_standardized` (migration 020) |

Note: no `event_id` in export — join via `event_name` + year/month or use `results_by_event.csv`.

## export.location_info

**Source:** `core.locations`

| Column | Type | Description |
|--------|------|-------------|
| location_id | int | Id |
| event_city | text | City |
| event_state | text | State |
| event_country | text | Country |
| latitude | numeric | Lat |
| longitude | numeric | Lon |
| event_location | text | Label |
| event_location_standardized | text | Normalized label |
| coordinates_valid | boolean | Coords verified |

## export.events_wsdc

**Source:** `core.event_editions` JOIN `core.events` LEFT JOIN `core.locations`
(migration `026_locations_unique_and_events_wsdc.sql`). Prefer `locations.event_location`,
fallback `editions.location_raw`. Do not use `core.event_instances` — that table is
legacy and may carry wrong `location_raw` for shared-ID collisions.

| Column | Type | Description |
|--------|------|-------------|
| id | int | `event_id` |
| name | text | Registry name |
| location | text | Canonical location label |
| url | text | URL |
| date | text | Month YYYY label from edition year/month |
| parsed_date | date | `edition_date` |
| event_year | int | Year |
| event_month | int | Month |
| event_year_month | text | `YYYY-MM` when derivable |

## export.event_catalog

**Source:** `core.event_catalog` — see [core.md](core.md).

## export.event_editions

**Source:** `core.event_editions` JOIN `core.event_catalog`

Adds `event_name`, `url`, `typical_location`, `registry_status` from catalog.

## export.scheduled_events

**Source:** `core.events_list_current` — one row per logical upcoming event.

See *(link omitted — personal pipeline doc, not part of this archive)*.

## export.scheduled_event_editions

**Source:** `core.scheduled_events` WHERE `is_active`

All active edition rows on WSDC site (multi-year listings).

## export.scheduled_events_legacy

**Source:** `core.scheduled_events` WHERE `is_active` — deprecated edition-level shape.

## export.changed_dancer_points_info

**Source:** `history.dancer_points_history`

`update_date` = `valid_from`. See *(link omitted — personal pipeline doc, not part of this archive)*.

## export.changed_dancer_role_info

**Source:** `history.dancer_roles_history` (division changes only; `dancer_name` is display-only)

Column order matches legacy `changed_dancer_role_info.csv`.

## export.changed_dancer_name_info

**Source:** `history.dancer_names_history`

Columns: `dancer_id`, `dancer_name`, `update_date` (`valid_from`).

## export.dancers_results_with_name

**Source:** `core.results` + `core.dancer_name_at(dancer_id, as_of_date)`

Optional; enable with `python export.py --include-results-with-name`.

`as_of_date` = `event_date`, or `make_date(event_year, event_month, 1)` when `event_date` is null. When both are null, `dancer_name_at` returns the current name from `core.dancers`.

## export.results_by_event

**Source:** Denormalized join of results + catalog + editions (~47 MB).

Optional; enable with `python export.py --include-results-by-event`.

## Derived analytics CSVs (post-export)

Not Supabase views. Built by `transform/divisional_exports.py` after view export from `changed_dancer_role_info.csv` (fallback: `dancer_role_info.csv`).

| CSV | Builder | Merge policy |
|-----|---------|--------------|
| `divisional_structure.csv` | melt + aggregate all roles | append dates newer than baseline max |
| `divisional_structure_only_dominate_role.csv` | dominate role only | same |
| `dancer_transitions.csv` | current vs previous **full** parse; only division **A→B** (both sides set) | append new dates; never re-emit same transition identity |

Skip with `python export.py --skip-derived-exports`. Column contract: *(link omitted — personal pipeline doc, not part of this archive)*.

## export.completed_event_editions (migration 034)

**Source:** `core.event_editions` + catalog + locations + calendar dates (and baseline when present).

Live **VIEW** (replaced the materialized view from 032). One row per completed edition with resolved city/country and effective start date. Not in the default `export.py` map — query in Supabase or consume from analytics builders.

## export.geo_events (migration 019)

**Source:** `core.event_catalog` with computed `geo_key`, `geo_event_key`, `metro_label`.

Not exported to CSV by default. Query in Supabase or add to `export.py` when Tableau workbooks need geo dimension file.

## export.results_by_geo_event (migration 019)

**Source:** `core.results` + `export.geo_events` + `core.event_editions`

Includes `event_name_raw`. Optional large export.

## Drift risks

| Risk | Mitigation |
|------|------------|
| View changed, CSV stale | Re-run `export.py` after migrations |
| Column rename breaks Tableau | Preserve legacy view column aliases in migrations |
| `event_editions` empty | Preprocess dates before load |

## Related

- *(link omitted — personal pipeline doc, not part of this archive)* — analyst-facing column reference
- [migrations.md](migrations.md) — which migration defines each view
