# Operations index

Runbooks for pipeline execution, CI, data sync, repairs, and monitoring.

| Doc | When to use |
|-----|-------------|
| [pipeline-runbook.md](pipeline-runbook.md) | Manual parse, load, export |
| [mysql-dump-reload.md](mysql-dump-reload.md) | Live RO or dump → competitions + dates → site |
| [committee-raw-dumps.md](committee-raw-dumps.md) | After live sync: mysqldump → committee Drive Raw (agent upload) |
| [competition-results.md](competition-results.md) | Competition Results parquet → `core.cr_*` enrichment + registry page |
| [event-editions.md](event-editions.md) | Todd Event Editions → attributes / status / metros / venues / officials |
| [todd-analytical-datasets.md](todd-analytical-datasets.md) | New Todd zip: CR + EE load order, gate, Registry, promote rematch |
| [data-sync.md](data-sync.md) | Multi-machine desync, merge datasets |
| [github-actions.md](github-actions.md) | CI secrets, workflows, probe logic |
| [repair-scripts.md](repair-scripts.md) | One-off DB fixes after audit |
| [quality-monitoring.md](quality-monitoring.md) | Quality reports + post-load SQL checks |
| [analytics-site-sync.md](analytics-site-sync.md) | Push KPIs / Point Summary to the analytics site |
| [point-summary.md](point-summary.md) | Point Summary entity build + cutoff rules |
| [champion-news.md](champion-news.md) | Champion News Allowed/Required cards + cutoff |
| [year-event-calendar.md](year-event-calendar.md) | Year calendar → weekend map → event card |
| [system-fragility-audit.md](system-fragility-audit.md) | Locations / automation / calendar sync gaps + P0–P2 backlog |

## Quick commands

```bash
# Full local pipeline
python scripts/run_pipeline.py --data-dir ./data --source local

# Export only (Supabase → CSV)
python scripts/run_pipeline.py --export-only

# Validate before load
python scripts/validate_pipeline_inputs.py --data-dir ./data

# Post-load checks
python scripts/monitor_data_quality.py

# Competition Results scrape layer (local parquet → core.cr_*)
python scripts/load_competition_results.py --cr-path "$CR_RESULTS_PATH" --dry-run
python scripts/load_competition_results.py --check-conflicts

# Todd Event Editions enrichment
python scripts/load_event_editions.py --ee-path "$EE_PATH" --dry-run
python scripts/load_event_editions.py --ee-path "$EE_PATH" --apply --migrate \
  --with-metros-venues --with-officials

# In-place dedupe (duplicate results / bloated locations; no full parse)
python scripts/dedupe_core_data.py --dry-run
```

## Legacy doc locations

These paths redirect here:

- `docs/MANUAL_PIPELINE.md` → [pipeline-runbook.md](pipeline-runbook.md)
- `docs/DATA_SYNC.md` → [data-sync.md](data-sync.md)
- `docs/GITHUB_ACTIONS.md` → [github-actions.md](github-actions.md)
