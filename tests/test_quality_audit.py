"""Tests for data quality audit checks."""

import math

import pandas as pd

from transform.quality_audit import (
    check_event_name_location_id_collision,
    check_event_name_variants,
    check_event_name_year_suffix,
    check_location_format,
    strip_event_year,
)


def test_strip_event_year():
    assert strip_event_year("Scandinavian Open WCS 2022") == "Scandinavian Open WCS"


def test_event_name_year_suffix():
    df = pd.DataFrame(
        {"event_name": ["Baltic Swing", "Scandinavian Open 2024", "Boogie By The Bay"]}
    )
    finding = check_event_name_year_suffix(df)
    assert finding is not None
    assert finding.code == "EVENT_NAME_YEAR_SUFFIX"
    assert finding.count == 1


def test_event_name_variants():
    df = pd.DataFrame(
        {
            "event_name": [
                "BALTIC SWING",
                "Baltic Swing",
                "Boogie By The Bay",
            ]
        }
    )
    finding = check_event_name_variants(df)
    assert finding is not None
    assert finding.code == "EVENT_NAME_VARIANTS"


def test_location_city_equals_country():
    df = pd.DataFrame(
        {
            "location_id": ["1"],
            "event_city": ["Albany"],
            "event_country": ["Albany"],
            "event_location": ["Albany"],
        }
    )
    findings = check_location_format(df)
    codes = {f.code for f in findings}
    assert "LOCATION_CITY_EQUALS_COUNTRY" in codes


def test_singapore_city_state_not_flagged_as_city_equals_country():
    """Singapore is a city-state: city=country is valid; event_state stays empty."""
    df = pd.DataFrame(
        {
            "location_id": ["159"],
            "event_city": ["Singapore"],
            "event_state": [""],
            "event_country": ["Singapore"],
            "event_location": ["Singapore, Singapore"],
        }
    )
    findings = check_location_format(df)
    codes = {f.code for f in findings}
    assert "LOCATION_CITY_EQUALS_COUNTRY" not in codes


def test_event_name_location_id_collision_handles_float_nan_ids():
    """Parser CSVs infer float location_id; NaN must not crash preprocess audit."""
    results = pd.DataFrame(
        {
            "event_name": ["Go West SwingFest", "Go West SwingFest", "Go West SwingFest"],
            "location_id": [253.0, 240.0, math.nan],
        }
    )
    location_info = pd.DataFrame(
        {
            "location_id": [253.0, 240.0],
            "event_country": ["Australia", "Australia"],
        }
    )
    finding = check_event_name_location_id_collision(results, location_info)
    assert finding is not None
    assert finding.code == "EVENT_NAME_LOCATION_ID_COLLISION"
    assert finding.examples[0]["location_ids"] == ["240", "253"]


def test_event_name_location_id_collision_skips_year_override_relocations():
    """Intentional city moves covered by YEAR_LOCATION_OVERRIDES are not collisions."""
    location_info = pd.DataFrame(
        [
            {
                "location_id": "240",
                "event_city": "Fremantle",
                "event_state": "",
                "event_country": "Australia",
                "event_location": "Fremantle, Australia",
            },
            {
                "location_id": "253",
                "event_city": "Perth",
                "event_state": "",
                "event_country": "Australia",
                "event_location": "Perth, Australia",
            },
            {
                "location_id": "10",
                "event_city": "San Diego",
                "event_state": "California",
                "event_country": "United States",
                "event_location": "San Diego, CA, United States",
            },
            {
                "location_id": "113",
                "event_city": "Moscow",
                "event_state": "",
                "event_country": "Russia",
                "event_location": "Moscow, Russia",
            },
        ]
    )
    results = pd.DataFrame(
        [
            {
                "event_name": "Go West SwingFest",
                "location_id": "240",
                "event_year": "2019",
            },
            {
                "event_name": "Go West SwingFest",
                "location_id": "253",
                "event_year": "2024",
            },
            # Still a real poison collision — flat override wants Moscow.
            {
                "event_name": "Russian Open WCS Championships",
                "location_id": "10",
                "event_year": "2019",
            },
            {
                "event_name": "Russian Open WCS Championships",
                "location_id": "113",
                "event_year": "2018",
            },
        ]
    )
    finding = check_event_name_location_id_collision(results, location_info)
    assert finding is not None
    names = {e["event_name"] for e in finding.examples}
    assert "Go West SwingFest" not in names
    assert "Russian Open WCS Championships" in names
