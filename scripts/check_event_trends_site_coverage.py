#!/usr/bin/env python3
"""Fail if Event Trends L2 datasets lag event_growth.json.

Used by scripts/sync_analytics_site.sh after rebuilding growth, awarded
points, and city polygons.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def city_key(city: str, country: str, state: str | None) -> str:
    if country == "United States" and state:
        return f"{city}|{country}|{state}"
    return f"{city}|{country}"


def incomplete_growth_editions(growth: dict) -> list[str]:
    """Return growth rows that cannot form an L2 awarded-points key."""
    missing: list[str] = []
    for idx, edition in enumerate(growth.get("editions") or []):
        if not isinstance(edition, dict):
            missing.append(f"editions[{idx}]")
            continue
        event_id = edition.get("event_id")
        year = edition.get("year")
        month = edition.get("month")
        if event_id is None or year is None or month is None:
            label = edition.get("name") or f"editions[{idx}]"
            missing.append(str(label))
            continue
        try:
            int(event_id)
            int(year)
            int(month)
        except (TypeError, ValueError):
            label = edition.get("name") or f"editions[{idx}]"
            missing.append(str(label))
    return missing


def growth_edition_keys(growth: dict) -> set[str]:
    keys: set[str] = set()
    for edition in growth.get("editions") or []:
        if not isinstance(edition, dict):
            continue
        event_id = edition.get("event_id")
        year = edition.get("year")
        month = edition.get("month")
        if event_id is None or year is None or month is None:
            continue
        try:
            keys.add(f"{int(event_id)}|{int(year)}|{int(month)}")
        except (TypeError, ValueError):
            continue
    return keys


def growth_city_keys(growth: dict) -> set[str]:
    keys: set[str] = set()
    for edition in growth.get("editions") or []:
        if not isinstance(edition, dict):
            continue
        city = (edition.get("city") or "").strip()
        country = (edition.get("country") or "").strip()
        if not city or not country:
            continue
        state = (edition.get("state") or "").strip() or None
        if country != "United States":
            state = None
        keys.add(city_key(city, country, state))
    return keys


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--growth", type=Path, required=True)
    parser.add_argument("--edition-points", type=Path, required=True)
    parser.add_argument("--cities-geojson", type=Path, required=True)
    parser.add_argument(
        "--require-cities",
        action="store_true",
        help="Fail when a growth city has no polygon in cities.geojson",
    )
    args = parser.parse_args()

    growth = load_json(args.growth)
    points = load_json(args.edition_points)
    cities_fc = load_json(args.cities_geojson)

    incomplete = incomplete_growth_editions(growth)
    if incomplete:
        print(
            "event_growth.json editions missing event_id|year|month: "
            + ", ".join(incomplete[:20]),
            file=sys.stderr,
        )
        return 1

    edition_keys = growth_edition_keys(growth)
    point_keys = set((points.get("editions") or {}).keys())
    missing_points = sorted(edition_keys - point_keys)
    if missing_points:
        print(
            "edition_points.json missing growth editions: "
            + ", ".join(missing_points[:20]),
            file=sys.stderr,
        )
        return 1

    city_ids = {
        (feat.get("properties") or {}).get("id")
        for feat in (cities_fc.get("features") or [])
    }
    missing_cities = sorted(growth_city_keys(growth) - city_ids)
    if missing_cities:
        msg = "cities.geojson missing growth cities: " + ", ".join(missing_cities[:20])
        if args.require_cities:
            print(msg, file=sys.stderr)
            return 1
        print("warning: " + msg, file=sys.stderr)
        print(
            f"coverage incomplete: editions={len(edition_keys)} "
            f"points={len(point_keys)} cities={len(city_ids)} "
            f"missing_cities={len(missing_cities)}"
        )
        return 0

    print(
        f"coverage ok: editions={len(edition_keys)} "
        f"points={len(point_keys)} cities={len(city_ids)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
