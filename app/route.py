"""Follow-the-sun routing and priority. Fixed UTC offsets (no DST) keep this easy to reason about."""

from datetime import datetime, timedelta

UTC_OFFSET = {"NA": -5, "EMEA": 0, "APAC": 8}
FOLLOW_THE_SUN = ["NA", "APAC", "EMEA"]  # NA -> APAC -> EMEA -> NA
TIER_WEIGHT = {"Enterprise": 3, "Growth": 2, "Standard": 1}
URGENCY_WEIGHT = {"critical": 4, "high": 3, "normal": 2, "low": 1}


def is_open(region: str, now_utc: datetime) -> bool:
    local = now_utc + timedelta(hours=UTC_OFFSET[region])
    return 8 <= local.hour < 18


def pick_queue(home_region: str, now_utc: datetime) -> str:
    """Home region if it's in business hours, else the next open region in follow-the-sun order.
    If nobody is open (the 23:00-24:00 UTC gap), stay with home region's on-call."""
    start = FOLLOW_THE_SUN.index(home_region)
    for i in range(len(FOLLOW_THE_SUN)):
        region = FOLLOW_THE_SUN[(start + i) % len(FOLLOW_THE_SUN)]
        if is_open(region, now_utc):
            return region
    return home_region


def priority(tier: str, urgency: str) -> int:
    return TIER_WEIGHT.get(tier, 1) * URGENCY_WEIGHT.get(urgency, 2)


def should_page(tier: str, urgency: str) -> bool:
    return tier == "Enterprise" and urgency == "critical"
