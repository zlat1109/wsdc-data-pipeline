# Denis pipeline docs archive (snapshot)

**Disclaimer:** This folder is a **copy of Denis Balakin’s personal pipeline documentation**
(Supabase DWH schemas under `docs/database/` in
[wsdc-data-pipeline](https://github.com/zlat1109/wsdc-data-pipeline)).

- It is **not** a committee-owned contract and **may change** without notice.
- It documents Denis’s **Supabase** warehouse (`staging` / `core` / `history` / `export`),
  not the WSDC MySQL dump that lands in committee Drive `Raw/`.
- The **MySQL source schema** for Raw dumps already lives on Google Drive (committee
  Data Analytics shared drive) — do **not** treat this archive as a substitute for that.

Links to personal ops / architecture / Tableau runbooks were stripped from this snapshot
and replaced with “link omitted” notes.

## Contents

| Path | What |
|------|------|
| [index.md](index.md) | Schema overview + summary ERDs |
| [staging.md](staging.md) / [core.md](core.md) / [history.md](history.md) | Table docs |
| [export-views.md](export-views.md) | Export views |
| [migrations.md](migrations.md) | Migration list (personal pipeline) |
| [erd.md](erd.md) / [erd-columns.md](erd-columns.md) | ERD recipes / column inventory |
| [_generated/](_generated/tables.md) | Generated column lists |
| [assets/](assets/) | Interactive ERD HTML + DBML/MMD |

## Destination (later)

When `Wsdc.Data.Analytics` has Todd’s dbt skeleton, copy this folder into that repo as:

```text
denis-pipeline-docs-archive/
```

via a short-lived PR (do not seed the empty shared repo before the skeleton).
