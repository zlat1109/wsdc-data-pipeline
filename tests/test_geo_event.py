"""Tests for geo-aware event identity."""

from transform.geography.geo_event import (
    classify_event_id_pair,
    geo_event_key,
    geo_key,
    geo_keys_mergeable,
    metro_cluster_for,
)


def test_geo_key_us_city_state_country():
    assert geo_key("Denver", "Colorado", "United States") == "denver|colorado|united_states"


def test_geo_key_metro_boston_framingham():
    assert metro_cluster_for("Boston", "Massachusetts", "United States") == "greater_boston_ma"
    assert metro_cluster_for("Framingham", "Massachusetts", "United States") == "greater_boston_ma"
    assert metro_cluster_for("Mansfield", "Massachusetts", "United States") == "greater_boston_ma"
    assert metro_cluster_for("Woburn", "Massachusetts", "United States") == "greater_boston_ma"
    assert metro_cluster_for("Newton", "Massachusetts", "United States") == "greater_boston_ma"
    assert metro_cluster_for("Burlington", "Massachusetts", "United States") == "greater_boston_ma"
    assert metro_cluster_for("Burlington", "Vermont", "United States") is None
    assert geo_key("Boston", "Massachusetts", "United States") == "metro:greater_boston_ma"
    assert geo_key("Framingham", "Massachusetts", "United States") == "metro:greater_boston_ma"
    assert geo_key("Mansfield", "Massachusetts", "United States") == "metro:greater_boston_ma"
    assert geo_keys_mergeable(
        geo_key("Boston", "Massachusetts", "United States"),
        geo_key("Framingham", "Massachusetts", "United States"),
    )
    assert geo_keys_mergeable(
        geo_key("Boston", "Massachusetts", "United States"),
        geo_key("Mansfield", "Massachusetts", "United States"),
    )


def test_geo_event_key_includes_name_and_geo():
    key = geo_event_key("Swingtime in the Rockies", "Denver", "Colorado", "United States")
    assert key.startswith("swingtime_in_the_rockies::")


def test_classify_worlds_ucwdc_keep_separate():
    dallas = geo_key("Dallas", "Texas", "United States")
    orlando = geo_key("Orlando", "Florida", "United States")
    assert classify_event_id_pair(75, 152, dallas, orlando) == "keep_separate"


def test_classify_swingtime_merge_candidate():
    denver = geo_key("Denver", "Colorado", "United States")
    assert classify_event_id_pair(47, 66, denver, denver) == "merge_candidate"


def test_classify_ggp_relocation_paris_toulouse_merge_candidate():
    from transform.geography.geo_event import RELOCATION_MERGE_PAIRS

    toulouse = geo_key("Toulouse", "", "France")
    paris = geo_key("Paris", "", "France")
    assert frozenset({342, 409}) in RELOCATION_MERGE_PAIRS
    assert frozenset({342, 437}) in RELOCATION_MERGE_PAIRS
    assert frozenset({342, 438}) in RELOCATION_MERGE_PAIRS
    assert classify_event_id_pair(409, 342, paris, toulouse) == "merge_candidate"
    assert classify_event_id_pair(437, 342, paris, toulouse) == "merge_candidate"
    assert classify_event_id_pair(438, 342, "", "") == "merge_candidate"
    # Without allowlist, different cities stay separate.
    assert classify_event_id_pair(75, 152, paris, toulouse) == "keep_separate"


def test_classify_russian_open_416_san_diego_shell_merges_to_170():
    from transform.geography.geo_event import RELOCATION_MERGE_PAIRS
    from transform.knowledge.event_aliases import MERGE_EVENT_ID_MAP

    moscow = geo_key("Moscow", "", "Russia")
    san_diego = geo_key("San Diego", "California", "United States")
    assert MERGE_EVENT_ID_MAP[416] == 170
    assert frozenset({170, 416}) in RELOCATION_MERGE_PAIRS
    assert classify_event_id_pair(416, 170, san_diego, moscow) == "merge_candidate"


def test_metro_cluster_case_insensitive():
    assert metro_cluster_for("boston", "Massachusetts", "United States") == "greater_boston_ma"
    assert metro_cluster_for("FRAMINGHAM", "massachusetts", "United States") == "greater_boston_ma"
