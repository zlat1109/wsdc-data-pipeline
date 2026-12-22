"""Coverage checks for Event Trends L2 site datasets."""

from __future__ import annotations

import json
from pathlib import Path

from scripts.check_event_trends_site_coverage import (
    growth_city_keys,
    growth_edition_keys,
    incomplete_growth_editions,
    main as coverage_main,
)

SWISS_EDITION = {
    "event_id": 411,
    "year": 2026,
    "month": 12,
    "name": "Swiss Open WCS",
    "city": "Geneva",
    "country": "Switzerland",
}


def _write_fixture(tmp_path: Path, *, points: dict, cities: dict, growth: dict | None = None):
    growth_path = tmp_path / "event_growth.json"
    points_path = tmp_path / "edition_points.json"
    cities_path = tmp_path / "cities.geojson"
    growth_path.write_text(
        json.dumps(growth or {"editions": [SWISS_EDITION]}),
        encoding="utf-8",
    )
    points_path.write_text(json.dumps(points), encoding="utf-8")
    cities_path.write_text(json.dumps(cities), encoding="utf-8")
    return growth_path, points_path, cities_path


def _geneva_cities() -> dict:
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "properties": {"id": "Geneva|Switzerland"},
                "geometry": {"type": "Polygon", "coordinates": []},
            }
        ],
    }


def _run_coverage(monkeypatch, growth, points, cities, extra: list[str] | None = None) -> int:
    argv = [
        "check_event_trends_site_coverage.py",
        "--growth",
        str(growth),
        "--edition-points",
        str(points),
        "--cities-geojson",
        str(cities),
    ]
    if extra:
        argv.extend(extra)
    monkeypatch.setattr("sys.argv", argv)
    return coverage_main()


def test_growth_keys_include_swiss_open():
    growth = {"editions": [SWISS_EDITION]}
    assert growth_edition_keys(growth) == {"411|2026|12"}
    assert growth_city_keys(growth) == {"Geneva|Switzerland"}
    assert incomplete_growth_editions(growth) == []


def test_coverage_succeeds_when_points_and_cities_cover_growth(
    tmp_path: Path, monkeypatch, capsys
):
    growth, points, cities = _write_fixture(
        tmp_path,
        points={"editions": {"411|2026|12": {"event_id": 411}}},
        cities=_geneva_cities(),
    )
    assert _run_coverage(monkeypatch, growth, points, cities) == 0
    captured = capsys.readouterr()
    assert "coverage ok:" in captured.out
    assert "warning:" not in captured.err


def test_coverage_fails_when_awarded_points_lag(tmp_path: Path, monkeypatch):
    growth, points, cities = _write_fixture(
        tmp_path,
        points={"editions": {}},
        cities=_geneva_cities(),
    )
    assert _run_coverage(monkeypatch, growth, points, cities) == 1


def test_coverage_warns_without_ok_when_city_polygon_missing(
    tmp_path: Path, monkeypatch, capsys
):
    growth, points, cities = _write_fixture(
        tmp_path,
        points={"editions": {"411|2026|12": {"event_id": 411}}},
        cities={"type": "FeatureCollection", "features": []},
    )
    assert _run_coverage(monkeypatch, growth, points, cities) == 0
    captured = capsys.readouterr()
    assert "warning: cities.geojson missing growth cities: Geneva|Switzerland" in captured.err
    assert "coverage incomplete:" in captured.out
    assert "coverage ok:" not in captured.out


def test_coverage_require_cities_fails_when_polygon_missing(tmp_path: Path, monkeypatch):
    growth, points, cities = _write_fixture(
        tmp_path,
        points={"editions": {"411|2026|12": {"event_id": 411}}},
        cities={"type": "FeatureCollection", "features": []},
    )
    assert _run_coverage(monkeypatch, growth, points, cities, ["--require-cities"]) == 1


def test_coverage_fails_when_growth_edition_missing_keys(tmp_path: Path, monkeypatch):
    growth, points, cities = _write_fixture(
        tmp_path,
        points={"editions": {"411|2026|12": {"event_id": 411}}},
        cities=_geneva_cities(),
        growth={
            "editions": [
                SWISS_EDITION,
                {"name": "Broken Edition", "city": "Geneva", "country": "Switzerland"},
            ]
        },
    )
    assert _run_coverage(monkeypatch, growth, points, cities) == 1


def test_sync_script_rebuilds_edition_points_and_city_polygons():
    text = Path(__file__).resolve().parents[1].joinpath(
        "scripts/sync_analytics_site.sh"
    ).read_text(encoding="utf-8")
    calendar_at = text.index("Building events_year_calendar.json")
    points_at = text.index("Building edition_points.json")
    cities_at = text.index("Filling missing city boundary polygons")
    coverage_at = text.index("Checking Event Trends L2 coverage")
    assert calendar_at < points_at < cities_at < coverage_at
    assert "build_edition_points.py" in text
    assert '--growth "${GROWTH_JSON}"' in text
    assert "static/data/edition_points.json" in text
    assert "build_event_growth_city_boundaries.py" in text
    assert "--missing-only" in text
    assert "check_event_trends_site_coverage.py" in text
    assert "--require-cities" in text
    assert "edition_points.json?v=" in text
    assert "cities.geojson?v=" in text
    assert "git add static/data/edition_points.json" in text
    assert "git add static/data/geo/cities.geojson" in text
