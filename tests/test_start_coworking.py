"""Feature 10: the host starts co-working, and the channel's status shows the hours and start time."""

import asyncio
from datetime import UTC, datetime, timedelta, timezone

import pytest

from bot.core.domain.errors import InvalidCoworkingHours, NotATempChannel, NotTheHost
from bot.core.ports.driving.commands.host_controls import CoworkingStarted, StartCoworkingRequest
from bot.core.use_cases.commands.start_coworking import StartCoworking
from tests.fakes import CHANNEL_ID, GUEST_ID, HOST_ID, open_channel

NOW = datetime(2026, 12, 13, 14, 30, 45, tzinfo=UTC)


@pytest.fixture(autouse=True)
def channel(platform, repository):
    return open_channel(platform, repository)


def start(platform, repository, hours=2, actor_id=HOST_ID, now=NOW) -> CoworkingStarted:
    use_case = StartCoworking(platform=platform, repository=repository, clock=lambda: now)
    request = StartCoworkingRequest(channel_id=CHANNEL_ID, actor_id=actor_id, hours=hours)
    return asyncio.run(use_case.execute(request))


def status(platform) -> str | None:
    return platform.channels[CHANNEL_ID].get("topic")


def test_sets_the_hours_and_the_start_time_in_utc_as_the_status(platform, repository):
    started = start(platform, repository, hours=2)

    assert started.status == "2 Hours - Started at 14:30 UTC"
    assert status(platform) == "2 Hours - Started at 14:30 UTC"


def test_returns_when_the_host_started_and_when_their_hours_are_up(platform, repository):
    assert start(platform, repository, hours=2) == CoworkingStarted(
        hours=2,
        status="2 Hours - Started at 14:30 UTC",
        started_at=NOW,
        ends_at=NOW + timedelta(hours=2),
    )


def test_says_hour_for_one_hour(platform, repository):
    assert start(platform, repository, hours=1).status == "1 Hour - Started at 14:30 UTC"


def test_works_in_utc_whatever_the_clocks_time_zone(platform, repository):
    india = timezone(timedelta(hours=5, minutes=30))
    started = start(platform, repository, now=NOW.astimezone(india))

    assert started.status.endswith("Started at 14:30 UTC")
    assert started.started_at == NOW and started.started_at.tzinfo == UTC


def test_starting_again_replaces_the_status(platform, repository):
    start(platform, repository, hours=2)
    start(platform, repository, hours=3, now=NOW + timedelta(hours=1))
    assert status(platform) == "3 Hours - Started at 15:30 UTC"


@pytest.mark.parametrize("hours", [1, 12])
def test_accepts_1_to_12_hours(platform, repository, hours):
    start(platform, repository, hours=hours)
    assert status(platform).startswith(f"{hours} Hour")


@pytest.mark.parametrize("hours", [-1, 0, 13, 24])
def test_refuses_hours_outside_1_to_12_and_changes_nothing(platform, repository, hours):
    with pytest.raises(InvalidCoworkingHours):
        start(platform, repository, hours=hours)
    assert status(platform) is None


def test_refuses_a_guest(platform, repository):
    with pytest.raises(NotTheHost):
        start(platform, repository, actor_id=GUEST_ID)
    assert status(platform) is None


def test_refuses_a_channel_that_has_ended(platform, repository):
    repository.ended.append(CHANNEL_ID)
    with pytest.raises(NotATempChannel):
        start(platform, repository)
