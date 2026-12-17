# Handoff: copy archive into `Wsdc.Data.Analytics`

**Blocked until** Todd lands a dbt skeleton on
https://github.com/wsdc-submissions/Wsdc.Data.Analytics (repo is empty as of this
snapshot — do not seed `main` before that).

## Steps

1. Confirm skeleton exists (`README` / `dbt_project.yml` / agreed layout).
2. From a clone of `Wsdc.Data.Analytics`, create a short-lived branch.
3. Copy this folder (contents of `docs/_export/denis-pipeline-docs-archive/` from
   `wsdc-data-pipeline`) to:

   ```text
   denis-pipeline-docs-archive/
   ```

   Keep `README.md` disclaimer at the archive root.
4. Open a PR into the shared repo’s default branch.
5. Ping Todd on Discord that the docs archive is ready for review.

Do **not** include personal ops (committee Raw dump runbook, Todd ingest, etc.)
in that PR — only this schema docs snapshot.
