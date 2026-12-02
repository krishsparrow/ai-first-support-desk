from datetime import UTC, datetime

from app.route import is_open, pick_queue, priority, should_page


def at(hour: int) -> datetime:
    return datetime(2026, 12, 2, hour, 0, tzinfo=UTC)


def test_business_hours_use_fixed_offsets():
    assert is_open("EMEA", at(9)) and not is_open("EMEA", at(19))
    assert is_open("NA", at(14)) and not is_open("NA", at(3))  # NA is UTC-5
    assert is_open("APAC", at(3)) and not is_open("APAC", at(12))  # APAC is UTC+8


def test_home_region_when_open():
    assert pick_queue("EMEA", at(9)) == "EMEA"


def test_follow_the_sun_order_na_apac_emea():
    assert pick_queue("NA", at(3)) == "APAC"  # NA closed, APAC open
    assert pick_queue("APAC", at(12)) == "EMEA"  # APAC closed, EMEA open
    assert pick_queue("EMEA", at(20)) == "NA"  # EMEA closed, NA open


def test_nobody_open_stays_home():
    assert pick_queue("EMEA", at(23)) == "EMEA"  # 23:00 UTC: all three closed


def test_priority_and_paging():
    assert priority("Enterprise", "critical") == 12
    assert priority("Growth", "high") == 6
    assert priority("Standard", "low") == 1
    assert should_page("Enterprise", "critical") and not should_page("Growth", "critical")
