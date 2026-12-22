"""Upsert WSDC calendar dates into core.edition_calendar_dates."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any

_UPSERT_SQL = """
INSERT INTO core.edition_calendar_dates (
    event_id, event_year, event_month,
    planned_start_date, planned_end_date,
    calendar_status, date_source, source_fingerprint,
    calendar_title, url, match_via, scraped_at, updated_at
) VALUES (
    %(event_id)s, %(event_year)s, %(event_month)s,
    %(planned_start_date)s, %(planned_end_date)s,
    %(calendar_status)s, %(date_source)s, %(source_fingerprint)s,
    %(calendar_title)s, %(url)s, %(match_via)s, %(scraped_at)s, %(updated_at)s
)
ON CONFLICT (event_id, event_year, event_month) DO UPDATE SET
    planned_start_date = EXCLUDED.planned_start_date,
    planned_end_date = EXCLUDED.planned_end_date,
    calendar_status = EXCLUDED.calendar_status,
    date_source = EXCLUDED.date_source,
    source_fingerprint = EXCLUDED.source_fingerprint,
    calendar_title = EXCLUDED.calendar_title,
    url = EXCLUDED.url,
    match_via = EXCLUDED.match_via,
    scraped_at = EXCLUDED.scraped_at,
    updated_at = EXCLUDED.updated_at
WHERE
    -- Soft sources always yield.
    core.edition_calendar_dates.date_source = 'wsdc_events_list'
    -- Same-source refresh (calendar re-scrape, dump re-run, operator edit).
    OR core.edition_calendar_dates.date_source = EXCLUDED.date_source
    -- Curated YAML repairs (transform/knowledge/corrections) override any source.
    OR EXCLUDED.date_source = 'knowledge_correction'
    -- Dump one-shot may replace month-stub / null planned dates from any source.
    OR (
        EXCLUDED.date_source = 'wsdc_dump'
        AND (
            core.edition_calendar_dates.planned_start_date IS NULL
            OR (
                EXTRACT(DAY FROM core.edition_calendar_dates.planned_start_date) = 1
                AND core.edition_calendar_dates.planned_start_date
                    IS NOT DISTINCT FROM COALESCE(
                        core.edition_calendar_dates.planned_end_date,
                        core.edition_calendar_dates.planned_start_date
                    )
            )
        )
    )
    -- Official calendar may update, but never:
    --   * overwrite day-precision with a month stub, or
    --   * change past day-precision editions (end < today).
    OR (
        EXCLUDED.date_source = 'wsdc_calendar'
        AND NOT (
            core.edition_calendar_dates.planned_start_date IS NOT NULL
            AND EXTRACT(DAY FROM core.edition_calendar_dates.planned_start_date) > 1
            AND EXTRACT(DAY FROM EXCLUDED.planned_start_date) = 1
            AND EXCLUDED.planned_start_date IS NOT DISTINCT FROM COALESCE(
                EXCLUDED.planned_end_date, EXCLUDED.planned_start_date
            )
        )
        AND NOT (
            core.edition_calendar_dates.planned_start_date IS NOT NULL
            AND EXTRACT(DAY FROM core.edition_calendar_dates.planned_start_date) > 1
            AND COALESCE(
                core.edition_calendar_dates.planned_end_date,
                core.edition_calendar_dates.planned_start_date
            ) < CURRENT_DATE
        )
    )
"""


def _is_month_stub_pair(start: date | None, end: date | None) -> bool:
    if start is None:
        return True
    end = end if end is not None else start
    return (
        start.day == 1
        and end.day == 1
        and start == end
    )


def should_apply_calendar_upsert(
    *,
    existing_source: str | None,
    existing_start: date | None,
    existing_end: date | None,
    excluded_source: str,
    excluded_start: date | None,
    excluded_end: date | None,
    today: date | None = None,
) -> bool:
    """Python mirror of ``_UPSERT_SQL`` ON CONFLICT WHERE (for unit tests)."""
    as_of = today or date.today()
    existing_source = (existing_source or "").strip()
    excluded_source = (excluded_source or "").strip()

    if existing_source == "wsdc_events_list":
        return True
    if existing_source == excluded_source:
        return True
    if excluded_source == "wsdc_dump":
        return existing_start is None or _is_month_stub_pair(existing_start, existing_end)
    if excluded_source == "wsdc_calendar":
        existing_day = (
            existing_start is not None and existing_start.day > 1
        )
        excluded_stub = _is_month_stub_pair(excluded_start, excluded_end)
        if existing_day and excluded_stub:
            return False
        existing_end_eff = existing_end or existing_start
        if existing_day and existing_end_eff is not None and existing_end_eff < as_of:
            return False
        return True
    return False

_ENRICH_EDITIONS_FROM_CALENDAR_SQL = """
UPDATE core.event_editions ed
SET
    start_date = d.planned_start_date,
    end_date = d.planned_end_date,
    date_source = d.date_source,
    calendar_status = d.calendar_status,
    event_occurred = CASE
        WHEN d.calendar_status IN ('hiatus', 'cancelled') THEN false
        ELSE true
    END
FROM core.edition_calendar_dates d
WHERE d.event_id = ed.event_id
  AND d.event_year = ed.event_year
  AND d.event_month = ed.event_month
"""

_FILL_MONTH_STUB_DATES_SQL = """
UPDATE core.event_editions ed
SET
    start_date = CASE
        WHEN ed.start_date IS NULL AND ed.end_date IS NULL THEN ed.edition_date
        WHEN ed.start_date IS NULL THEN COALESCE(ed.end_date, ed.edition_date)
        ELSE ed.start_date
    END,
    end_date = CASE
        WHEN ed.start_date IS NULL AND ed.end_date IS NULL THEN ed.edition_date
        WHEN ed.end_date IS NULL THEN COALESCE(ed.start_date, ed.edition_date)
        ELSE ed.end_date
    END,
    date_source = CASE
        WHEN ed.start_date IS NULL AND ed.end_date IS NULL
             AND (ed.date_source IS NULL OR ed.date_source = '')
            THEN 'edition'
        ELSE ed.date_source
    END
WHERE ed.edition_date IS NOT NULL
  AND (ed.start_date IS NULL OR ed.end_date IS NULL)
"""

_ENRICH_EDITIONS_FROM_LIST_SQL = """
UPDATE core.event_editions ed
SET
    start_date = s.start_date,
    end_date = s.end_date,
    date_source = 'wsdc_events_list',
    calendar_status = CASE
        WHEN COALESCE(s.canceled, false) THEN 'cancelled'
        WHEN COALESCE(s.on_hiatus, false) THEN 'hiatus'
        WHEN COALESCE(s.confirmed, true) IS FALSE THEN 'unconfirmed'
        ELSE 'scheduled'
    END,
    event_occurred = CASE
        WHEN COALESCE(s.canceled, false) OR COALESCE(s.on_hiatus, false) THEN false
        ELSE true
    END
FROM core.events_list_current s
WHERE s.canonical_event_id = ed.event_id
  AND s.results_year = ed.event_year
  AND s.results_month = ed.event_month
  AND s.start_date IS NOT NULL
  AND NOT COALESCE(s.canceled, false)
  AND NOT COALESCE(s.on_hiatus, false)
  AND (
        ed.start_date IS NULL
        OR (
            COALESCE(ed.date_source, '') IN ('', 'edition', 'month')
            AND EXTRACT(DAY FROM ed.start_date) = 1
            AND ed.start_date IS NOT DISTINCT FROM COALESCE(ed.end_date, ed.start_date)
        )
  )
  -- Do not replace a registry month stub with another month stub.
  AND NOT (
        EXTRACT(DAY FROM s.start_date) = 1
        AND s.start_date IS NOT DISTINCT FROM COALESCE(s.end_date, s.start_date)
  )
"""


def calendar_status_from_flags(flags: list[str] | None) -> str:
    flags = flags or []
    if "cancelled" in flags:
        return "cancelled"
    if "hiatus" in flags:
        return "hiatus"
    if "unconfirmed" in flags:
        return "unconfirmed"
    return "scheduled"


def rows_for_upsert(
    matched_rows: list[dict[str, Any]],
    *,
    scraped_at: datetime | None = None,
) -> list[dict[str, Any]]:
    """Build upsert payloads from match_calendar_to_editions output."""
    now = scraped_at or datetime.now(timezone.utc)
    out: list[dict[str, Any]] = []
    seen: set[tuple[int, int, int]] = set()

    for row in matched_rows:
        eid_raw = row.get("matched_event_id") or ""
        if not eid_raw:
            continue
        try:
            event_id = int(float(str(eid_raw)))
        except (TypeError, ValueError):
            continue

        status = calendar_status_from_flags(row.get("flags"))
        start = row.get("start_date") or None
        end = row.get("end_date") or None
        if not start:
            continue
        if not end:
            end = None

        # Prefer the edition ym when matched; else primary results ym.
        if row.get("match_status") == "matched" and row.get("matched_edition_id"):
            # Recover ym from candidates that exist on the row via results_year
            # when edition columns are not present — match stores edition id only.
            year = int(row.get("matched_event_year") or row.get("results_year"))
            month = int(row.get("matched_event_month") or row.get("results_month"))
        else:
            year = int(row["results_year"])
            month = int(row["results_month"])

        key = (event_id, year, month)
        if key in seen:
            continue
        seen.add(key)

        out.append(
            {
                "event_id": event_id,
                "event_year": year,
                "event_month": month,
                "planned_start_date": start,
                "planned_end_date": end,
                "calendar_status": status,
                "date_source": row.get("date_source") or "wsdc_calendar",
                "source_fingerprint": row.get("source_fingerprint"),
                "calendar_title": row.get("calendar_title") or row.get("event_name"),
                "url": row.get("url") or None,
                "match_via": row.get("match_via") or None,
                "scraped_at": now,
                "updated_at": now,
            }
        )
    return out


def upsert_edition_calendar_dates(conn: Any, rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0
    with conn.cursor() as cur:
        for row in rows:
            cur.execute(_UPSERT_SQL, row)
        return len(rows)


def remap_stale_calendar_event_ids(conn: Any) -> int:
    """Move durable calendar rows onto current edition event_ids when titles match.

    Also collapses MERGE_EVENT_ID_MAP ghosts (e.g. Paris Swing 307/543 → 272) and
    deletes URL-matched rows whose listing title is a different brand
    (Soul Flow hiatus stuck on Global Grand Prix via shared URL).

    Returns number of source rows remapped or dropped after merge/purge.
    """
    import pandas as pd

    from transform.events_calendar_remap import (
        plan_calendar_event_id_remaps,
        plan_merge_map_calendar_remaps,
        plan_mismatched_title_calendar_deletes,
    )

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                d.event_id::text,
                d.event_year::text,
                d.event_month::text,
                d.calendar_title,
                d.match_via,
                coalesce(c.canonical_name, e.name, '') AS event_name
            FROM core.edition_calendar_dates d
            LEFT JOIN core.event_catalog c ON c.event_id = d.event_id
            LEFT JOIN core.events e ON e.event_id = d.event_id
            """
        )
        calendar = pd.DataFrame(
            cur.fetchall(),
            columns=[
                "event_id",
                "event_year",
                "event_month",
                "calendar_title",
                "match_via",
                "event_name",
            ],
        )
        cur.execute(
            """
            SELECT
                ed.event_id::text,
                c.canonical_name AS event_name,
                ed.event_year::text,
                ed.event_month::text
            FROM core.event_editions ed
            JOIN core.event_catalog c ON c.event_id = ed.event_id
            """
        )
        editions = pd.DataFrame(
            cur.fetchall(),
            columns=["event_id", "event_name", "event_year", "event_month"],
        )

    remaps_by_key: dict[tuple[str, int, int], dict[str, Any]] = {}
    for remap in plan_calendar_event_id_remaps(calendar, editions):
        key = (
            str(remap["old_event_id"]),
            int(remap["event_year"]),
            int(remap["event_month"]),
        )
        remaps_by_key[key] = remap
    for remap in plan_merge_map_calendar_remaps(calendar):
        key = (
            str(remap["old_event_id"]),
            int(remap["event_year"]),
            int(remap["event_month"]),
        )
        # Title-based remaps win when both fire for the same row.
        remaps_by_key.setdefault(key, remap)

    remaps = list(remaps_by_key.values())
    deletes = plan_mismatched_title_calendar_deletes(calendar)
    # Skip deletes that a remap already handles (row moves away).
    remap_keys = {
        (
            str(r["old_event_id"]),
            int(r["event_year"]),
            int(r["event_month"]),
        )
        for r in remaps
    }
    deletes = [
        d
        for d in deletes
        if (str(d["event_id"]), int(d["event_year"]), int(d["event_month"]))
        not in remap_keys
    ]

    if not remaps and not deletes:
        return 0

    moved = 0
    with conn.cursor() as cur:
        for remap in remaps:
            old_id = int(remap["old_event_id"])
            new_id = int(remap["new_event_id"])
            year = int(remap["event_year"])
            month = int(remap["event_month"])
            cur.execute(
                """
                SELECT 1
                FROM core.edition_calendar_dates
                WHERE event_id = %s AND event_year = %s AND event_month = %s
                """,
                (new_id, year, month),
            )
            target_exists = cur.fetchone() is not None
            if target_exists:
                cur.execute(
                    """
                    DELETE FROM core.edition_calendar_dates
                    WHERE event_id = %s AND event_year = %s AND event_month = %s
                    """,
                    (old_id, year, month),
                )
            else:
                cur.execute(
                    """
                    UPDATE core.edition_calendar_dates
                    SET
                        event_id = %s,
                        match_via = CASE
                            WHEN match_via IS NULL OR match_via = '' THEN 'remap_stale_event_id'
                            WHEN match_via LIKE '%%remap_stale_event_id%%' THEN match_via
                            ELSE match_via || '+remap_stale_event_id'
                        END,
                        updated_at = now()
                    WHERE event_id = %s AND event_year = %s AND event_month = %s
                    """,
                    (new_id, old_id, year, month),
                )
            moved += cur.rowcount

        for doomed in deletes:
            cur.execute(
                """
                DELETE FROM core.edition_calendar_dates
                WHERE event_id = %s AND event_year = %s AND event_month = %s
                """,
                (
                    int(doomed["event_id"]),
                    int(doomed["event_year"]),
                    int(doomed["event_month"]),
                ),
            )
            moved += cur.rowcount
    return moved


def enrich_event_editions_dates(conn: Any) -> tuple[int, int]:
    """Copy durable calendar (+ list backfill) onto event_editions. Returns (cal, list)."""
    remap_stale_calendar_event_ids(conn)
    with conn.cursor() as cur:
        cur.execute(_ENRICH_EDITIONS_FROM_CALENDAR_SQL)
        from_cal = cur.rowcount
        cur.execute(_ENRICH_EDITIONS_FROM_LIST_SQL)
        from_list = cur.rowcount
        cur.execute(_FILL_MONTH_STUB_DATES_SQL)
    return from_cal, from_list


def fill_edition_month_stub_dates(conn: Any) -> int:
    """Backfill NULL start/end from edition_date (month sentinel). Returns rows touched."""
    with conn.cursor() as cur:
        cur.execute(_FILL_MONTH_STUB_DATES_SQL)
        return cur.rowcount


def durable_date_count(conn: Any) -> int:
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM core.edition_calendar_dates")
        return int(cur.fetchone()[0])


def _calendar_artifact_path(artifact_path: Any | None = None) -> Any:
    from pathlib import Path

    if artifact_path:
        return Path(artifact_path)
    root = Path(__file__).resolve().parents[1]
    return root / "data" / "events_calendar" / "current.json"


def _load_calendar_match_frames(conn: Any) -> tuple[Any, Any]:
    import pandas as pd

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                ed.edition_id::text, ed.event_id::text, c.canonical_name,
                ed.event_year::text, ed.event_month::text
            FROM core.event_editions ed
            JOIN core.event_catalog c ON c.event_id = ed.event_id
            """
        )
        editions = pd.DataFrame(
            cur.fetchall(),
            columns=["edition_id", "event_id", "event_name", "event_year", "event_month"],
        )
        cur.execute(
            "SELECT event_id::text, canonical_name, url FROM core.event_catalog"
        )
        catalog = pd.DataFrame(
            cur.fetchall(), columns=["event_id", "canonical_name", "url"]
        )
    return editions, catalog


def rematch_calendar_from_artifact(
    conn: Any,
    *,
    artifact_path: Any | None = None,
) -> dict[str, Any]:
    """Re-attach last calendar scrape to current editions/catalog.

    Full parse rebuilds the catalog after the weekly scrape. Trial events that
    were unmatched then (no points id yet) must be rematched here so day dates
    land on the new edition instead of the registry month stub.
    """
    import json
    from datetime import datetime, timezone

    from transform.events_calendar_match import match_calendar_to_editions

    path = _calendar_artifact_path(artifact_path)
    report: dict[str, Any] = {"artifact": str(path), "matched": 0, "upserted": 0}
    if not path.exists():
        report["action"] = "missing_artifact"
        return report

    doc = json.loads(path.read_text(encoding="utf-8"))
    events = doc.get("events") or []
    editions, catalog = _load_calendar_match_frames(conn)
    if editions.empty:
        report["action"] = "failed_no_editions"
        return report

    matched, summary = match_calendar_to_editions(events, editions, catalog)
    rows = rows_for_upsert(
        [r for r in matched if r.get("matched_event_id")],
        scraped_at=datetime.now(timezone.utc),
    )
    report["matched"] = int(summary.get("matched") or 0)
    report["upserted"] = upsert_edition_calendar_dates(conn, rows)
    report["action"] = "rematch_artifact"
    return report


def ensure_edition_calendar_after_load(
    conn: Any,
    *,
    artifact_path: Any | None = None,
) -> dict[str, Any]:
    """If durable calendar archive is empty, rebuild from scrape or artifact.

    promote_core used to CASCADE-wipe this table via FK to core.events; even after
    dropping the FK, recover if the archive is empty so export still has day dates.

    When the archive is already populated, rematch the last scrape artifact
    against the rebuilt catalog, then copy day dates onto editions.
    """
    from datetime import datetime, timezone

    from parser.events_calendar_scraper import scrape_events_calendar
    from transform.events_calendar_match import match_calendar_to_editions
    from transform.events_calendar_normalize import normalize_calendar_events

    report: dict[str, Any] = {"durable_before": durable_date_count(conn), "action": "noop"}
    if report["durable_before"] > 0:
        try:
            report["rematch"] = rematch_calendar_from_artifact(
                conn, artifact_path=artifact_path
            )
            report["action"] = "rematch_enrich"
        except Exception as rematch_exc:
            report["rematch_error"] = str(rematch_exc)
            report["action"] = "enrich_only"
        enrich_event_editions_dates(conn)
        report["durable_after"] = durable_date_count(conn)
        return report

    def _upsert_from_events(events: list[dict[str, Any]], action: str) -> dict[str, Any]:
        editions, catalog = _load_calendar_match_frames(conn)
        if editions.empty:
            report["action"] = "failed_no_editions"
            report["durable_after"] = 0
            return report
        matched, _summary = match_calendar_to_editions(events, editions, catalog)
        rows = rows_for_upsert(
            [r for r in matched if r.get("matched_event_id")],
            scraped_at=datetime.now(timezone.utc),
        )
        upserted = upsert_edition_calendar_dates(conn, rows)
        enrich_event_editions_dates(conn)
        report["action"] = action
        report["upserted"] = upserted
        report["durable_after"] = durable_date_count(conn)
        return report

    try:
        raw = scrape_events_calendar()
        events = normalize_calendar_events(raw, min_start=date(2025, 1, 1))
        return _upsert_from_events(events, "scrape_upsert")
    except Exception as scrape_exc:
        report["scrape_error"] = str(scrape_exc)

    path = _calendar_artifact_path(artifact_path)
    if not path.exists():
        report["action"] = "failed_empty"
        report["durable_after"] = 0
        return report

    import json

    doc = json.loads(path.read_text(encoding="utf-8"))
    events = doc.get("events") or []
    report["artifact"] = str(path)
    return _upsert_from_events(events, "artifact_upsert")
