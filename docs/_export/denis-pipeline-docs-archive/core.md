# Core schema

Normalized **current state** after each successful load. Canonical formats use full words (`Leader`, `All-Star`) matching legacy Tableau CSVs.

## core.levels

**Grain:** one WSDC competition level.

**Primary key:** `level`

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| level | text | NO | Canonical name (e.g. `All-Star`) |
| level_abbr | text | NO | Parser abbreviation (e.g. `ALS`) |
| sort_order | int | NO | Progression order for analytics |

Seeded in migration 003. Referenced by `core.dancer_points.level`.

## core.dancers

**Grain:** one registered dancer.

**Primary key:** `dancer_id`

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| dancer_id | int | NO | WSDC registry id |
| dancer_name | text | YES | Current display name |

## core.dancer_aliases

**Grain:** one alternate display string → registry id.

**Primary key:** `alias`

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| alias | text | NO | Alternate spelling or maiden name |
| dancer_id | int | NO | FK → `core.dancers` |
| source | text | YES | Provenance (e.g. knowledge map) |
| notes | text | YES | Audit note |

Seeded via `scripts/seed_dancer_aliases.py` from `transform/knowledge/dancer_aliases.py`.

## SQL helpers (migration 021–023)

| Function | Purpose |
|----------|---------|
| `core.dancer_name_at(dancer_id, as_of date)` | Display name valid on `as_of`; NULL `as_of` → current `core.dancers` |
| `core.dancer_roles_division_sig(...)` | md5 signature for competitive role/division SCD2 (excludes name) |

## core.locations

**Grain:** one place in the pipeline location registry (ids minted in preprocess; not a WSDC numeric API field).

**Primary key:** `location_id`

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| location_id | int | NO | Pipeline location id |
| event_city | text | YES | City |
| event_state | text | YES | State / region |
| event_country | text | YES | Country |
| latitude | numeric | YES | WGS84 latitude |
| longitude | numeric | YES | WGS84 longitude |
| event_location | text | YES | Display string |
| event_location_standardized | text | YES | Normalized display |
| coordinates_valid | boolean | YES | Coords verified |

**Indexes:** used by results join; geography corrections in `transform/knowledge/locations.py`.

## core.events

**Grain:** one WSDC registry event (brand).

**Primary key:** `event_id`

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| event_id | int | NO | WSDC registry number |
| name | text | NO | Official catalog title from registry |
| url | text | YES | Event website |

Do not rename for marketing rebrands — use `event_aliases` and `event_name_raw`.

## core.event_aliases

**Grain:** one known alternate title → registry id.

**Primary key:** `alias`

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| alias | text | NO | Raw or marketing event name |
| event_id | int | NO | FK → `core.events` |

Seeded from preprocess maps and merge scripts.

## core.event_instances

**Grain:** one row from WSDC events registry export (historical instance listing).

**Primary key:** `event_instance_id`

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| event_instance_id | int | NO | Instance id |
| event_id | int | YES | FK → `core.events` |
| location_id | int | YES | FK → `core.locations` |
| location_raw | text | YES | Raw location from registry |
| date_raw | text | YES | As published (`July 1991`) |
| event_date | date | YES | Parsed date |
| event_year | int | YES | Year |
| event_month | int | YES | Month |

**Deprecated** for analytics (migration 035/036): prefer `core.event_editions`.
`export.events_wsdc` is rebuilt from editions; `event_instances` is repopulated
from editions after each catalog rebuild for legacy consumers only.

## core.results

**Grain:** one competition result (dancer × event edition × dance × division × role).

**Primary key:** `result_id` (identity)

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| result_id | bigint | NO | Surrogate PK |
| dancer_id | int | NO | FK → `core.dancers` |
| event_id | int | YES | FK → `core.events` |
| location_id | int | YES | FK → `core.locations` |
| dance | text | YES | Dance code |
| division | text | YES | Level / division (`event_competition`) |
| role | text | YES | `Leader` or `Follower` |
| event_year | int | YES | Edition year |
| event_month | int | YES | Edition month |
| event_date | date | YES | Edition date |
| result_raw | text | YES | Raw placement |
| result_standardized | text | YES | Normalized placement |
| points | int | YES | Points earned |
| event_name_raw | text | YES | Original API title (migration 016) |

**Indexes:** `results_dancer_idx`, `results_event_idx`, `results_location_idx`, `results_event_name_raw_idx`

**Join edition:** `(event_id, event_year, event_month)` → `core.event_editions`

## core.dancer_points

**Grain:** current points total for `(dancer_id, role, dance, level)`.

**Primary key:** `(dancer_id, role, dance, level)`

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| dancer_id | int | NO | FK → `core.dancers` |
| role | text | NO | `Leader` / `Follower` |
| dance | text | NO | Dance code |
| level | text | NO | FK → `core.levels` |
| total_points | int | NO | Current total |
| update_date | date | YES | API update date |

Full snapshot replaced each load.

## core.dancer_roles

**Grain:** current role-summary row per dancer.

**Primary key:** `dancer_id`

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| dancer_id | int | NO | FK → `core.dancers` |
| dominate_role | text | YES | Primary role |
| dominate_required | text | YES | Required level |
| dominate_allowed | text | YES | Allowed levels |
| non_dominate_role | text | YES | Secondary role |
| non_dominate_required | text | YES | Required level |
| non_dominate_allowed | text | YES | Allowed levels |
| non_dominate_recommended | text | YES | Recommended level |
| non_dominate_role_highest_level_points | text | YES | Points |
| non_dominate_role_highest_level | text | YES | Level name |
| update_date | date | YES | Snapshot date |

## core.event_catalog

**Grain:** one row per registry event (brand-level analytics).

**Primary key:** `event_id`

**Rebuild:** `db/build_event_catalog.py` after each load.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| event_id | int | NO | FK → `core.events` |
| canonical_name | text | NO | Display name for dashboards |
| url | text | YES | Event URL |
| registry_status | text | YES | `active`, `inactive`, `merged`, etc. |
| typical_city | text | YES | Mode city from results |
| typical_state | text | YES | Mode state |
| typical_country | text | YES | Mode country |
| typical_location | text | YES | Combined label |
| first_edition_year | int | YES | Earliest edition |
| last_edition_year | int | YES | Latest edition |
| edition_count | int | NO | Distinct editions |
| total_result_rows | bigint | NO | Result count |
| unique_dancers | int | NO | Distinct dancers |
| upcoming_start_date | date | YES | From schedule link |
| upcoming_location | text | YES | From schedule |
| updated_at | timestamptz | NO | Last rebuild time |

## core.event_editions

**Grain:** one event held in a given year and month.

**Primary key:** `edition_id` (identity)

**Unique:** `(event_id, event_year, event_month)`

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| edition_id | bigint | NO | Surrogate PK |
| event_id | int | NO | FK → `core.events` |
| event_year | int | NO | Edition year |
| event_month | int | NO | Edition month |
| edition_date | date | YES | Month sentinel (`YYYY-MM-01` from results) |
| start_date | date | YES | Inclusive first day (calendar/list); NULL if hiatus/cancelled |
| end_date | date | YES | Inclusive last day; NULL if hiatus/cancelled |
| date_source | text | YES | `wsdc_calendar` or `wsdc_events_list` |
| calendar_status | text | YES | `scheduled` / `unconfirmed` / `hiatus` / `cancelled` |
| event_occurred | boolean | YES | FALSE when hiatus/cancelled; TRUE when results exist and status ok |
| location_id | int | YES | FK → `core.locations` |
| place_city | text | YES | Edition city |
| place_state | text | YES | Edition state |
| place_country | text | YES | Edition country |
| location_raw | text | YES | Raw location string |
| result_rows | int | NO | Results in this edition |
| unique_dancers | int | NO | Distinct dancers |

## core.rules_editions / core.tier_definitions / core.tier_points

WSDC Points Registry / Event Rules reference for Chart 5 (points per Tier) and competitor-size ranges. Loaded from `transform/knowledge/tier_rules.py`. See *(link omitted — personal pipeline doc, not part of this archive)*.

| Table | Grain | Purpose |
|-------|-------|---------|
| `core.rules_editions` | `rules_version` | Validity window, `tier_basis`, provenance |
| `core.tier_definitions` | `(rules_version, tier)` | Competitor min/max, prelim rounds, finalist points |
| `core.tier_points` | `(rules_version, tier, placement)` | Points for places 1–5 |

## core.edition_division_tiers

**Grain:** one contest role per edition — `(event_id, event_year, event_month, division, role, dance)`.

Inferred Tier and competitor-size range from observed placement points vs Chart 5. Rebuilt by `db/build_edition_tiers.py` after each catalog rebuild. See *(link omitted — personal pipeline doc, not part of this archive)*.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| tier | int | YES | Inferred Tier |
| status | text | NO | Match quality |
| rule_min/max_competitors | int | YES | From Chart 5 |
| est_min/max_competitors | int | YES | Tightened by scored dancers |
| range_conflict | boolean | NO | scored > rule_max |

## core.edition_location_baseline

**Grain:** one frozen `(event_id, event_year, event_month) → location_id` pair for drift detection.

**Primary key:** `(event_id, event_year, event_month)`

**FK:** `event_id` → `core.events`, `location_id` → `core.locations`

Seeded in migration 033; after each load `db/edition_location_baseline.py` reports drifts and **auto-adds** missing edition keys (`source='auto'`). Legitimate venue changes need a manual `UPDATE … source='manual'` in Supabase.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| event_id | int | NO | FK → `core.events` |
| event_year | int | NO | Edition year |
| event_month | int | NO | Edition month |
| location_id | int | NO | FK → `core.locations` (golden lid) |
| event_name | text | YES | Snapshot of catalog name at write |
| source | text | NO | `seed` / `seed_mv` / `auto` / `manual` |
| seeded_at | timestamptz | NO | First insert |
| updated_at | timestamptz | NO | Last change |

Powers `export.edition_location_baseline`. See *(link omitted — personal pipeline doc, not part of this archive)* and *(link omitted — personal pipeline doc, not part of this archive)*.

## core.edition_calendar_dates

**Grain:** planned dates for an event year/month (from WSDC calendar; list may backfill).

**Primary key:** `(event_id, event_year, event_month)`

Survives points-load `TRUNCATE` of `event_editions`. Re-applied in `rebuild_event_catalog`.

**Note:** no FK to `core.events` — `promote_core` uses `TRUNCATE … CASCADE` on events; a FK would wipe this archive on every full parse.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| event_id | int | NO | Event id (no physical FK — survives TRUNCATE CASCADE) |
| event_year | int | NO | Results year |
| event_month | int | NO | Results month |
| planned_start_date | date | YES | Inclusive start from calendar |
| planned_end_date | date | YES | Inclusive end |
| calendar_status | text | NO | `scheduled` / `unconfirmed` / `hiatus` / `cancelled` |
| date_source | text | NO | `wsdc_calendar` / `wsdc_events_list` |
| source_fingerprint | text | YES | Scrape fingerprint |
| calendar_title | text | YES | Title as on calendar |
| url | text | YES | Event URL |
| match_via | text | YES | Match method |
| scraped_at | timestamptz | YES | Last scrape |
| updated_at | timestamptz | NO | Last upsert |

## core.scheduled_events

**Grain:** one scraped edition observation (archive of all fingerprints seen on WSDC events page).

**Primary key:** `source_fingerprint`

Updated by `scripts/sync_events_list.py`. Not truncated by points load
(`promote_core` must not CASCADE into this table — no `location_id` FK, see
migration 031).

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| source_fingerprint | text | NO | Stable hash of scrape row |
| event_name | text | NO | Title on WSDC site |
| original_date | text | YES | Date string from site |
| start_date | date | YES | Parsed start |
| end_date | date | YES | Parsed end |
| results_year | int | YES | Results attribution year |
| results_month | int | YES | Results attribution month |
| location_raw | text | YES | Location on site |
| country | text | YES | Country |
| country_flag | text | YES | Flag emoji / code |
| url | text | YES | Event URL |
| status_event | text | YES | Registry / trial status |
| confirmed | boolean | YES | Confirmed flag |
| canceled | boolean | YES | Canceled |
| on_hiatus | boolean | YES | Hiatus |
| is_active | boolean | YES | Still on site |
| first_seen_at | timestamptz | NO | First scrape |
| last_seen_at | timestamptz | NO | Last scrape |
| last_run_id | int | YES | FK → `history.events_list_runs` |
| location_id | int | YES | Soft ref → `core.locations` (no FK after 031) |
| location_source | text | YES | Provenance for `location_id` |

## core.events_list_current

**Grain:** one logical upcoming event (nearest edition per brand).

**Primary key:** `schedule_event_key`

`location_id` is stored without an FK to `core.locations` (migration 031) so
points `TRUNCATE … CASCADE` cannot wipe this snapshot.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| schedule_event_key | text | NO | Stable schedule key |
| source_fingerprint | text | NO | Current edition fingerprint |
| canonical_event_id | int | YES | Matched `core.events.event_id` |
| event_name | text | NO | Name on WSDC site |
| canonical_name | text | YES | Matched catalog name |
| original_date | text | YES | Date string |
| start_date | date | YES | Start date |
| end_date | date | YES | End date |
| results_year | int | YES | Results year |
| results_month | int | YES | Results month |
| location_raw | text | YES | Location |
| country | text | YES | Country |
| country_flag | text | YES | Flag |
| url | text | YES | URL |
| status_event | text | YES | Status |
| confirmed | boolean | YES | Confirmed |
| canceled | boolean | YES | Canceled |
| on_hiatus | boolean | YES | Hiatus |
| match_status | text | YES | Mapping status |
| match_method | text | YES | How match was made |
| match_confidence | double precision | YES | Match score |
| upcoming_editions | int | NO | Count of future editions |
| updated_at | timestamptz | NO | Last sync |
| last_run_id | int | YES | FK → `history.events_list_runs` |
| location_id | int | YES | Soft ref → `core.locations` (no FK after 031) |
| location_source | text | YES | Provenance for `location_id` |

Powers `export.scheduled_events`.

## core.competitions

**Grain:** one WSDC dump `competitions` row (exact Leader/Follower/finals headcounts for WCS).

**Primary key:** `competition_id`

Loaded by `scripts/load_competitions_from_dump.py` (not the weekly points load).
`edition_id` is nullable with `match_status` `matched` / `unmatched`. Prefer
`export.competitions_best` for analytics (one row per edition + level).

See *(link omitted — personal pipeline doc, not part of this archive)*.

## Competition Results enrichment (`core.cr_*`)

Parallel scrape layer from Competition Results parquet (migration 039). **Does not
duplicate** WSDC public scored placements in `core.results` — only prelims /
semis / quarters, unscored finalists, partners, judge marks, and other divisions.

| Table | Grain |
|-------|--------|
| `core.cr_loads` | One load audit (`source_file`, sha, counts) |
| `core.cr_editions` | CR edition id ↔ nullable FK `edition_id` + `match_status` |
| `core.cr_divisions` | `raw_division` + `level` / `category` / `label` |
| `core.cr_rounds` | prelim / quarter / semi / final |
| `core.cr_round_results` | Competitor per round; `dancer_id` only when known WSDC id |
| `core.cr_final_couples` | Finals couple (judge ranks the pair) |
| `core.cr_judge_marks` | Long-form marks (competitor or couple) |

Load: `scripts/load_competition_results.py` (local `--cr-path`, dry-run default).
Full runbook: *(link omitted — personal pipeline doc, not part of this archive)*.
Generated columns: [_generated/tables.md](_generated/tables.md).

## Event Editions enrichment (Todd)

Parallel attributes from Todd `event_editions.parquet` (migrations 041–043).
**Does not duplicate** occurred edition dates/cities in `core.event_editions`.
Non-WSDC Todd rows are skipped. Soft natural keys (promote-safe).

| Table | Grain |
|-------|--------|
| `core.ee_loads` | One load audit |
| `core.edition_attributes` | Occurred edition attrs on `(event_id, year, month)` |
| `core.edition_status_history` | cancelled / hiatus / no_results |
| `core.metros` | Metro dim; `core.locations.metro_id` FK |
| `core.venues` | Deduped venues (soft `location_id`) |
| `core.officials` | Results Form people dim |
| `core.edition_officials` | Edition × official bridge |

Load: `scripts/load_event_editions.py`. Runbook:
*(link omitted — personal pipeline doc, not part of this archive)*.
Blocking gate: `data/reference/event_editions_decisions.yaml`.

## Related

- [history.md](history.md) — change log
- [export-views.md](export-views.md) — Tableau views
- *(link omitted — personal pipeline doc, not part of this archive)*
- *(link omitted — personal pipeline doc, not part of this archive)*
- *(link omitted — personal pipeline doc, not part of this archive)*
