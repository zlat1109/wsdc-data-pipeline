# Committee Raw dumps (Drive)

Publish a fresh **WSDC MySQL** dump into the Data Analytics Committee
[Data Warehouse → Raw](https://drive.google.com/drive/folders/1NfcHZyeZrQA4gjZjDi5os5YHVc3svRpc)
folder after a live competitions/dates sync.

This dump is for the **shared committee warehouse**, not a local source of truth
(live RO tunnel remains the preferred read path). Local `.sql` files are deleted
after a confirmed Drive upload.

Schema docs for Denis’s Supabase DWH (export package for the shared GitHub repo later):
[`docs/_export/denis-pipeline-docs-archive/`](../_export/denis-pipeline-docs-archive/README.md).
MySQL schema for Raw already lives on Google Drive — do not duplicate it here.

---

## When

1. Past-weekend events are parsed (full-parse / weekend catch-up done).
2. You run the usual **live MySQL sync** (competitions + edition dates) — see
   [mysql-dump-reload.md](mysql-dump-reload.md).
3. **Same session:** produce a dump and upload it to Drive Raw (ideally every sync).

Naming for now: flat `wsdcMMDDYY.sql` in Raw (same as `wsdc121726.sql`). Folder
layout / retention of old files — settle with Todd later; leave existing files.

---

## Prerequisites

- Bastion tunnel up (`127.0.0.1:3307` → RDS), IP on allowlist.
- Repo `.env` with `WSDC_MYSQL_*` (see `.env.example`).
- Docker available (`mysql:8.4` image for `mysqldump`).

---

## 1) Dump (script)

From repo root (tunnel open):

```bash
./scripts/dump_wsdc_mysql_for_committee_raw.sh
```

What it does:

- `mysqldump` via Docker → `~/Downloads/wsdcMMDDYY.sql` (override with `COMMITTEE_DUMP_OUT`)
- Appends a row to the [Dump log](#dump-log) below (`status=dumped`)
- Prints the **agent upload** next steps (no Drive API in-repo)

---

## 2) Agent upload (Playwright — same as 17 Dec 2026)

Do **not** drag-and-drop unless the agent session is unavailable.

1. Open Raw folder:
   `https://drive.google.com/drive/folders/1NfcHZyeZrQA4gjZjDi5os5YHVc3svRpc`
2. Start Drive upload / file chooser.
3. Copy dump into the Playwright allowlist root, then select that path:

```bash
mkdir -p "${PLAYWRIGHT_MCP_ROOT:-$HOME/.grok/agent-host-daemon/daemon-cwd/.playwright-mcp}"
cp -f ~/Downloads/wsdcMMDDYY.sql \
  "${PLAYWRIGHT_MCP_ROOT:-$HOME/.grok/agent-host-daemon/daemon-cwd/.playwright-mcp}/wsdcMMDDYY.sql"
```

4. Confirm the file appears in the Drive Raw list.
5. Update the log row to `uploaded` (or ask the agent to append a follow-up line).

Folder ID (for agents): `1NfcHZyeZrQA4gjZjDi5os5YHVc3svRpc`.

---

## 3) Delete local copies

After Drive listing confirms the new file:

```bash
rm -f ~/Downloads/wsdcMMDDYY.sql
rm -f "${PLAYWRIGHT_MCP_ROOT:-$HOME/.grok/agent-host-daemon/daemon-cwd/.playwright-mcp}/wsdcMMDDYY.sql"
```

Do not keep committee dumps as a local SoT.

---

## Dump log

| when_utc | filename | bytes | status | notes |
|----------|----------|------:|--------|-------|
| 2026-12-17T19:21:00Z | wsdc121726.sql | 73094704 | uploaded | First live dump → committee Raw (agent/Playwright) |

<!-- DUMP_LOG_END -->

Committee Drive access is ACL-only (not public). Full MySQL dumps can include
member-capable tables — keep Raw inside the committee shared drive.
