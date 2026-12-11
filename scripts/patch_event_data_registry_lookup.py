#!/usr/bin/env python3
"""Patch Lookup-style Event Data Registry HTML from completeness CSVs.

Keeps search / theme / year-menu chrome. Replaces only:
  - Generated timestamp
  - default-year stats (#st-events / prelims / judges / other, #ev-count)
  - <table class="events"> tbodies

    python scripts/patch_event_data_registry_lookup.py \\
      --site-html /path/to/internal/event-data-registry.html
"""

from __future__ import annotations

import argparse
import csv
import html as H
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from build_event_data_completeness_report import (  # noqa: E402
    DISPLAY,
    MONTHS,
    clean,
    resolve_event_site_url,
)

OUT = PROJECT_ROOT / "data" / "quality_reports"
DEFAULT_BY_EVENT = OUT / "event_data_completeness_by_event.csv"
DEFAULT_BY_YEAR = OUT / "event_data_completeness_by_year.csv"

SITE_LINK_SVG = (
    '<svg width="12" height="12" viewBox="0 0 24 24" fill="none" '
    'stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
    'stroke-linejoin="round" aria-hidden="true">'
    '<path d="M7 17L17 7"/><path d="M9 7h8v8"/></svg>'
)


def _chip(label: str, state: str, tip: str) -> str:
    cls = {"full": "chip-full", "partial": "chip-partial", "none": "chip-none"}.get(
        state, "chip-none"
    )
    return (
        f'<span class="tip-wrap chk-wrap">'
        f'<span class="chip {cls}" tabindex="0">{H.escape(label)}</span>'
        f'<span class="tip tip-hover" role="tooltip">{H.escape(tip)}</span>'
        f"</span>"
    )


def _side_pill(side: str) -> str:
    side = clean(side)
    if not side:
        return '<span class="muted">—</span>'
    items = [x.strip() for x in side.split(" · ") if x.strip()]
    if not items:
        return '<span class="muted">—</span>'
    tip = "Other divisions (age / fun / strictly): " + " · ".join(items)
    return (
        f'<span class="tip-wrap side-wrap">'
        f'<button type="button" class="pill pill-muted side-btn" '
        f'aria-expanded="false">Other · {len(items)}</button>'
        f'<span class="tip tip-click" role="tooltip" hidden>{H.escape(tip)}</span>'
        f"</span>"
    )


def _source_pill(row: dict) -> str:
    src = clean(row.get("sources")).lower()
    if src:
        label = DISPLAY.get(src, src)
        return (
            f'<span class="pill" title="Competition Results source">'
            f"{H.escape(label)}</span>"
        )
    soft_conf = clean(row.get("soft_conf"))
    soft_name = clean(row.get("soft_name"))
    if soft_conf == "confirmed" and soft_name:
        return (
            f'<span class="pill" title="Results Form software">'
            f"{H.escape(soft_name)}</span>"
        )
    return '<span class="pill pill-warn">Needs check</span>'


def _dc_badge(row: dict) -> str:
    flag = str(row.get("is_dc") or "").strip().lower()
    if flag not in {"true", "1", "t", "yes"}:
        return ""
    return (
        ' <span class="badge dc" title="Dance Convention may redact competitor '
        'names">DC</span>'
    )


def _site_link(row: dict) -> str:
    href = resolve_event_site_url(row.get("url"), row.get("event_id"))
    if not href:
        return ""
    name = clean(row.get("event_name")) or "event"
    return (
        f'<a class="ev-site" href="{H.escape(href)}" target="_blank" '
        f'rel="noopener noreferrer" title="Official event site" '
        f'aria-label="Official site for {H.escape(name)}">{SITE_LINK_SVG}</a>'
    )


def _date_label(row: dict) -> str:
    start = clean(row.get("start_date"))
    if len(start) >= 10 and start[4] == "-" and start[7] == "-":
        try:
            month = int(start[5:7])
            day = int(start[8:10])
            return f"{MONTHS[month]} {day}"
        except (TypeError, ValueError, IndexError):
            pass
    try:
        month = int(row.get("event_month") or 0)
    except (TypeError, ValueError):
        month = 0
    return MONTHS[month] if 1 <= month <= 12 else "—"


def _sort_key(row: dict) -> tuple:
    start = clean(row.get("start_date"))
    try:
        month = int(row.get("event_month") or 0)
    except (TypeError, ValueError):
        month = 0
    # Newest first within the year.
    return (start or f"0000-{month:02d}-00", clean(row.get("event_name")))


def render_row(row: dict) -> str:
    has_prelims = clean(row.get("status")) == "has_prelims"
    cls = "row-with" if has_prelims else "row-without"
    prelim_flag = "yes" if has_prelims else "no"
    name = clean(row.get("event_name"))
    name_key = name.lower()
    eid = clean(row.get("event_id"))
    finals = clean(row.get("scored_finalists")) or "—"
    try:
        finals_disp = f"{int(finals):,}"
    except ValueError:
        finals_disp = finals

    chips = (
        '<span class="chips-inline">'
        + _chip("Prelims", clean(row.get("chk_prelims")) or "none", clean(row.get("tip_prelims")) or "Prelims: none.")
        + _chip("Judges", clean(row.get("chk_judges")) or "none", clean(row.get("tip_judges")) or "Judge marks: none.")
        + _chip(
            "Partners",
            clean(row.get("chk_partners")) or "none",
            clean(row.get("tip_partners")) or "Final partners: none.",
        )
        + "</span>"
    )

    return (
        f'<tr class="{cls}" data-prelims="{prelim_flag}" '
        f'data-name="{H.escape(name_key)}">'
        f'<td class="nowrap muted">{H.escape(_date_label(row))}</td>'
        f"<td><span class=\"ev-name\">{H.escape(name)}</span>"
        f"{_site_link(row)}{_dc_badge(row)}"
        f'<div class="ev-sub muted">#{H.escape(eid)} · {H.escape(finals_disp)} '
        f"finalists</div></td>"
        f'<td class="src-pills">{chips}{_side_pill(row.get("side_divisions") or "")}'
        f"{_source_pill(row)}</td></tr>"
    )


def build_tbodies(by_event: list[dict], by_year: dict[str, dict], default_year: str) -> str:
    years = sorted({r["event_year"] for r in by_event}, reverse=True)
    parts: list[str] = []
    for year in years:
        rows = [r for r in by_event if r["event_year"] == year]
        rows.sort(key=_sort_key, reverse=True)
        ys = by_year.get(year, {})
        n_events = int(ys.get("public_results") or len(rows))
        pct_p = ys.get("pct_prelims") or "0.0"
        pct_j = ys.get("pct_judges") or "0.0"
        pct_o = ys.get("pct_other_divs") or "0.0"
        hidden = "" if year == default_year else " hidden"
        body = "".join(render_row(r) for r in rows)
        parts.append(
            f'<tbody data-year="{year}" data-events="{n_events}" '
            f'data-pct-prelims="{pct_p}" data-pct-judges="{pct_j}" '
            f'data-pct-other="{pct_o}"{hidden}>{body}</tbody>'
        )
    return "".join(parts)


def patch_html(html: str, table_inner: str, *, stamp: str, default_year: str, stats: dict) -> str:
    html = re.sub(
        r"(Generated )[^.<]+",
        rf"\g<1>{stamp}",
        html,
        count=1,
    )
    html = re.sub(
        r'(id="st-events">)[^<]+',
        rf'\g<1>{stats["events"]}',
        html,
        count=1,
    )
    html = re.sub(
        r'(id="st-prelims">)[^<]+',
        rf'\g<1>{stats["pct_prelims"]}%',
        html,
        count=1,
    )
    html = re.sub(
        r'(id="st-judges">)[^<]+',
        rf'\g<1>{stats["pct_judges"]}%',
        html,
        count=1,
    )
    html = re.sub(
        r'(id="st-other">)[^<]+',
        rf'\g<1>{stats["pct_other"]}%',
        html,
        count=1,
    )
    html = re.sub(
        r'(id="ev-count">)[^<]+',
        rf'\g<1>{stats["events"]}',
        html,
        count=1,
    )
    # Keep year chrome; replace event tbodies only.
    new_html, n = re.subn(
        r'(<table class="events">)\s*.*?(</table>)',
        rf"\1\n    {table_inner}\n  \2",
        html,
        count=1,
        flags=re.S,
    )
    if n != 1:
        raise SystemExit('Could not find unique <table class="events">…</table> to patch')
    if f'data-default="{default_year}"' not in new_html:
        new_html = re.sub(
            r'data-default="\d+"',
            f'data-default="{default_year}"',
            new_html,
            count=1,
        )
    return new_html


def load_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--site-html",
        action="append",
        required=True,
        help="Lookup event-data-registry.html path (repeatable)",
    )
    ap.add_argument("--by-event", type=Path, default=DEFAULT_BY_EVENT)
    ap.add_argument("--by-year", type=Path, default=DEFAULT_BY_YEAR)
    ap.add_argument("--default-year", default="2026")
    args = ap.parse_args()

    by_event = load_csv(args.by_event)
    by_year_rows = load_csv(args.by_year)
    by_year = {str(r["year"]): r for r in by_year_rows}
    default = str(args.default_year)
    ys = by_year.get(default) or {}
    stats = {
        "events": int(ys.get("public_results") or 0),
        "pct_prelims": ys.get("pct_prelims") or "0.0",
        "pct_judges": ys.get("pct_judges") or "0.0",
        "pct_other": ys.get("pct_other_divs") or "0.0",
    }
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    tbodies = build_tbodies(by_event, by_year, default)

    for raw in args.site_html:
        path = Path(raw).expanduser().resolve()
        if not path.is_file():
            raise SystemExit(f"Missing site HTML: {path}")
        original = path.read_text(encoding="utf-8")
        for marker in ("theme-toggle", "search-box", "year-more", "year-menu"):
            if marker not in original:
                raise SystemExit(f"{path} missing Lookup chrome marker: {marker}")
        patched = patch_html(
            original, tbodies, stamp=stamp, default_year=default, stats=stats
        )
        path.write_text(patched, encoding="utf-8")
        print(
            f"Patched {path}  ({default}: {stats['events']} events, "
            f"prelims {stats['pct_prelims']}%)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
