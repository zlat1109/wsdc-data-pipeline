# Pipeline overview

End-to-end flow from WSDC points API to Tableau Public CSV files.

## Data flow

```mermaid
flowchart TB
  subgraph ingest [Ingest]
    API["points.worldsdc.com API"]
    Parser["parser/ + cloud_parse.py"]
    CSV["data/*.csv parser output"]
  end
  subgraph transform [Transform]
    Validate["validate_pipeline_inputs.py"]
    Preprocess["preprocess_data.py"]
  end
  subgraph db [Supabase Postgres]
    Staging["staging.*"]
    Core["core.*"]
    History["history.*"]
    ExportViews["export.* views"]
  end
  subgraph deliver [Delivery]
    ExportPy["export.py"]
    GitData["data/*.csv committed"]
    Tableau["Tableau Public Refresh"]
  end
  API --> Parser --> CSV
  CSV --> Validate --> Preprocess --> Staging
  Staging --> History
  Staging --> Core
  History --> ExportViews
  Core --> ExportViews
  ExportViews --> ExportPy --> GitData --> Tableau
```

## Stages

### 1. Parse

| Entry point | When |
|-------------|------|
| `python -m parser.wsdc_parser` | Local full parse |
| `scripts/cloud_parse.py --full` | GitHub Actions (all dancer IDs 1..live_max) |
| Committed `data/*.csv` | Skip parse; load from repo |

**Output:** parser CSVs matching the legacy laptop format (`dancer_role_info`, `dancers_points_info`, `dancers_results_info`, `location_info`, `events_wsdc`).

### 2. Preprocess

`scripts/preprocess_data.py` runs `transform/preprocess_with_log.py`:

- Normalize roles, divisions, event names, dates, locations
- Write `data/quality_reports/latest.json` (before / applied / manual review)
- Overwrite CSVs in `--data-dir` with cleaned values

Always run preprocess before load when CSVs come from cloud parse (API dates are `"Month Year"` strings).

### 3. Load

`load.py` (or `scripts/run_pipeline.py`):

```
load_staging_from_dir
  → INSERT history.parse_runs (status=running)
  → record_weekly_points_history.sql   # SCD2 diff: staging vs current core
  → record_weekly_roles_history.sql    # divisions only (shared sig function)
  → record_weekly_names_history.sql    # display name changes
  → promote_core.sql                   # truncate + refresh core snapshots (name coalesce)
  → prepare_event_resolution           # event_aliases + result-only events
  → promote_core_results.sql
  → enrich_core_known_events
  → rebuild_event_catalog
  → rematch_events_list_current          # trial → new points id
  → ensure_edition_calendar_after_load   # rematch last calendar scrape, then enrich
  → rebuild_edition_tiers
  → sync_edition_location_baseline_after_load   # drift report + auto-add
  → ANALYZE core.results, core.event_editions, core.event_catalog
  → UPDATE parse_runs (success) + COMMIT
  → refresh_watermark                  # probe max dancer_id for check-updates
```

Staging tables are truncated and reloaded each run. History is recorded **before** core refresh (compares incoming staging to current core). Core points/roles are full snapshots; results are merged via promote SQL. Schedule / calendar / baseline tables are **not** truncated by points load.

### 4. Export

`export.py` copies `export.*` views to `data/*.csv` via Postgres `COPY`. Default export: **16** DB views + **3** derived analytics CSVs → **19** files (see [export map](../database/export-views.md)).

### 5. Optional enrichments (not in weekly points load)

| Source | Loader | Tables |
|--------|--------|--------|
| WSDC MySQL dump `competitions` | `load_competitions_from_dump.py` | `core.competitions` |
| Competition Results parquet | `load_competition_results.py` | `core.cr_*` (prelims, partners, marks, …) |

Both use nullable FKs + `match_status` and never invent dancers/events. Runbooks:
[operations/mysql-dump-reload.md](../operations/mysql-dump-reload.md),
[operations/competition-results.md](../operations/competition-results.md).

### 6. CI automation

| Workflow | Role |
|----------|------|
| `check-updates.yml` | Probe new dancer IDs; trigger full-parse when gate passes |
| `full-parse.yml` | Parse (optional) → migrations → preprocess → load → export → commit CSV → analytics site sync |
| `sync-events-list.yml` | Tuesday scrape of worldsdc.com/events/ (+ calendar); export; optional site sync |
| `force-rebuild-calendar-site.yml` | Manual: export from Supabase → rebuild year calendar / site → push Pages (after DB-only repairs) |

See [operations/github-actions.md](../operations/github-actions.md).

## Repository layout

| Path | Role |
|------|------|
| `parser/` | HTTP API client, Selenium fallback |
| `transform/` | Preprocess, geography, knowledge maps, quality audit |
| `db/migrations/` | Schema DDL (staging, core, history, export) |
| `db/sql/` | Load-time SQL (promote, weekly history) |
| `scripts/` | Pipeline orchestration, sync, repair, monitoring |
| `data/` | Committed export CSVs + quality reports |
| `export.py` | View → CSV exporter |

## Orchestration shortcut

```bash
python scripts/run_pipeline.py --data-dir ./data --source local
python scripts/run_pipeline.py --export-only
```

Flags: `--skip-migrations` to skip `db/apply.py`.

## Related docs

- [identity-model.md](identity-model.md) — How events are identified across layers
- [scd2-history.md](scd2-history.md) — Change history semantics
- [../database/index.md](../database/index.md) — Schema reference
- [../operations/pipeline-runbook.md](../operations/pipeline-runbook.md) — Manual runs
