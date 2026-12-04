# Trial / list event geo

## Problem

Brand-new **Trial Event** rows from the WSDC events list often have city/country
text but no `location_id` / lat-lon until points results exist — and points may
reuse a wrong shared `location_id`.

## Source of truth (priority)

1. `event_website` — venue/hotel on the event site *(future phase)*
2. `google_maps` — geocode of list city/country when `GOOGLE_MAPS_API_KEY` is set
3. `city_canonical` / `CITY_FALLBACK_COORDINATES` — provisional city-center pin (offline)
4. `points` — WSDC results location_id

Provisional city pins (`location_source=city_canonical`) are **soft**: the next list
sync with Google (or a later website scrape) may replace lat/lon and bump the
source. They are stored in `CITY_FALLBACK_COORDINATES`, not in
`CITY_CANONICAL_COORDINATES` (the latter still collapses suburb markers for
Tableau and would overwrite a venue pin).

## What this pipeline does (MVP)

| Step | Behavior |
|---|---|
| List sync (`scripts/sync_events_list.py`) | For **Trial Event** geo gaps: `ensure_location` → Google / city fallback / reuse; write `scheduled_events.location_id` + `location_source`. Soft `city_canonical` rows retry upgrade when geocode is enabled. Does **not** rewrite Registry coverage. |
| Weekly preprocess | `seed_result_locations_from_schedule`: fill empty lids; for Trial names, replace wrong lid unless `EVENT_NAME_LOCATION_OVERRIDES` applies. |
| Quality | Finding `TRIAL_SCHEDULE_GEO_GAP`; Telegram events-list message shows `geo_review`. |

## Schema

Migration `030_scheduled_events_location.sql` added the columns. Migration
`031_schedule_location_no_fk.sql` **drops the `location_id` FKs** so
`promote_core` `TRUNCATE core.locations … CASCADE` cannot wipe
`core.scheduled_events` / `core.events_list_current` (PostgreSQL `TRUNCATE
CASCADE` truncates referencing tables; `ON DELETE SET NULL` does not apply).

- `core.scheduled_events.location_id` / `location_source`
- `core.events_list_current.location_id` / `location_source`
- Export views include both columns
- Soft integrity: quality checks `events_list_current_empty`,
  `schedule_orphan_location_id`

`location_source` vocabulary: `location_info` | `city_canonical` | `google_maps` | `event_website` | `unresolved`

## Secrets

Wire `GOOGLE_MAPS_API_KEY` in:

- `.github/workflows/sync-events-list.yml`
- `.github/workflows/full-parse.yml` (preprocess seed path)

If the secret is missing, reuse/canonical still run; unresolved trials go to review.

## Safety (post-#96 review)

- New `location_id` values use `max(CSV max, DB max) + 1` (`id_floor` from `core.locations`).
- Upsert looks up `lower(btrim(event_location))` before insert; unique conflicts remap to the owner id.
- `location_info.csv` is written **after** a successful DB commit (offline `--skip-db` may write immediately).
