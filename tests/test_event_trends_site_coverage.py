"""Coverage checks for Event Trends L2 site datasets."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.check_event_trends_site_coverage import (
    growth_city_keys,
    growth_edition_keys,
    main as coverage_main,
)


def test_growth_keys_include_swiss_open():
    growth = {
        "editions": [
            {
                "event_id": 411,
                "year": 2026,
                "month": 12,
                "city": "Geneva",
                "country": "Switzerland",
            }
        ]
    }
    assert growth_edition_keys(growth) == {"411|2026|12"}
    assert growth_city_keys(growth) == {"Geneva|Switzerland"}


def test_coverage_fails_when_awarded_points_lag(tmp_path: Path, monkeypatch):
    growth = tmp_path / "event_growth.json"
    points = tmp_path / "edition_points.json"
    cities = tmp_path / "cities.geojson"
    growth.write_text(
        json.dumps(
            {
                "editions": [
                    {
                        "event_id": 411,
                        "year": 2026,
                        "month": 12,
                        "city": "Geneva",
                        "country": "Switzerland",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    points.write_text(json.dumps({"editions": {}}), encoding="utf-8")
    cities.write_text(
        json.dumps(
            {
                "type": "FeatureCollection",
                "features": [
                    {
                        "type": "Feature",
                        "properties": {"id": "Geneva|Switzerland"},
                        "geometry": {"type": "Polygon", "coordinates": []},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "sys.argv",
        [
            "check_event_trends_site_coverage.py",
            "--growth",
            str(growth),
            "--edition-points",
            str(points),
            "--cities-geojson",
            str(cities),
        ],
    )
    assert coverage_main() == 1


def test_sync_script_rebuilds_edition_points_and_city_polygons():
    text = Path(__file__).resolve().parents[1].joinpath(
        "scripts/sync_analytics_site.sh"
    ).read_text(encoding="utf-8")
    assert "build_edition_points.py" in text
    assert "static/data/edition_points.json" in text
    assert "build_event_growth_city_boundaries.py" in text
    assert "--missing-only" in text
    assert "check_event_trends_site_coverage.py" in text
    assert "edition_points.json?v=" in text
