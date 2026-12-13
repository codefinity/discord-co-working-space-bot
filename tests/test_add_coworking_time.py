"""Feature 10: the host adds time to their co-working session, in hours and minutes."""

import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from bot.core.domain.errors import (
    InvalidAddedTime,
    NoCoworkingSession,
    NotATempChannel,
    NotTheHost,
    TryAgainLater,
)
from bot.core.domain.temp_channel import CoworkingSession
from bot.core.ports.driving.commands.host_controls import AddCoworkingTimeRequest, CoworkingTimes
from bot.core.use_cases.commands.add_coworking_time import AddCoworkingTime
from tests.fakes import CHANNEL_ID, GUEST_ID, HOST_ID, open_channel

STARTED_AT = datetime(2026, 12, 13, 14, 30, tzinfo=UTC)
TWO_HOURS = CoworkingSession(started_at=STARTED_AT, ends_at=STARTED_AT + timedelta(hours=2))


@pytest.fixture(autouse=True)
def channel(platform, repository, coworking_sessions):
    channel = open_channel(platform, repository)
    coworking_sessions.sessions[CHANNEL_ID] = TWO_HOURS
    return channel


@pytest.fixture
def add(platform, repository, coworking_sessions):
    def add(hours=0, minutes=30, *, actor_id=HOST_ID, now=STARTED_AT + timedelta(hours=1)) -> CoworkingTimes:
        use_case = AddCoworkingTime(
            platform=platform, repository=repository, sessions=coworking_sessions, clock=lambda: now
        )
        request = AddCoworkingTimeRequest(
            channel_id=CHANNEL_ID, actor_id=actor_id, hours=hours, minutes=minutes
        )
        return asyncio.run(use_case.execute(request))

    return add


def status(platform) -> str | None:
    return platform.channels[CHANNEL_ID].get("topic")


def test_moves_the_end_and_shows_the_whole_session_in_the_status(platform, add):
    times = add(hours=0, minutes=30)

    assert times == CoworkingTimes(
        status="2 Hours 30 Minutes - Started at 14:30 UTC",
        started_at=STARTED_AT,
        ends_at=STARTED_AT + timedelta(hours=2, minutes=30),
    )
    assert status(platform) == "2 Hours 30 Minutes - Started at 14:30 UTC"


def test_remembers_the_new_end_so_time_can_be_added_again(platform, coworking_sessions, add):
    add(hours=1, minutes=0)
    times = add(hours=0, minutes=15)

    assert times.ends_at == STARTED_AT + timedelta(hours=3, minutes=15)
    assert coworking_sessions.sessions[CHANNEL_ID].ends_at == times.ends_at
    assert status(platform) == "3 Hours 15 Minutes - Started at 14:30 UTC"


def test_once_the_time_is_up_the_added_time_counts_from_now(add):
    now = STARTED_AT + timedelta(hours=2, minutes=40)

    times = add(hours=1, minutes=0, now=now)

    assert times.ends_at == now + timedelta(hours=1)
    assert times.status == "3 Hours 40 Minutes - Started at 14:30 UTC"


@pytest.mark.parametrize(
    ("hours", "minutes", "shown"),
    [(1, 0, "3 Hours"), (0, 1, "2 Hours 1 Minute"), (12, 59, "14 Hours 59 Minutes")],
)
def test_accepts_1_minute_to_12_hours_59_minutes(add, hours, minutes, shown):
    assert add(hours=hours, minutes=minutes).status == f"{shown} - Started at 14:30 UTC"


@pytest.mark.parametrize(("hours", "minutes"), [(0, 0), (13, 0), (0, 60), (-1, 30), (1, -5)])
def test_refuses_no_time_or_too_much_and_changes_nothing(platform, coworking_sessions, add, hours, minutes):
    with pytest.raises(InvalidAddedTime):
        add(hours=hours, minutes=minutes)
    assert status(platform) is None
    assert coworking_sessions.sessions[CHANNEL_ID] == TWO_HOURS


def test_refuses_when_there_is_no_session(coworking_sessions, add):
    # The host has not started co-working, or the bot restarted since.
    del coworking_sessions.sessions[CHANNEL_ID]
    with pytest.raises(NoCoworkingSession):
        add()


def test_refuses_a_guest(platform, coworking_sessions, add):
    with pytest.raises(NotTheHost):
        add(actor_id=GUEST_ID)
    assert status(platform) is None
    assert coworking_sessions.sessions[CHANNEL_ID] == TWO_HOURS


def test_refuses_a_channel_that_has_ended(repository, add):
    repository.ended.append(CHANNEL_ID)
    with pytest.raises(NotATempChannel):
        add()


def test_a_refused_status_keeps_the_session_as_it_was(platform, coworking_sessions, add):
    platform.rate_limited = True
    with pytest.raises(TryAgainLater):
        add()
    assert coworking_sessions.sessions[CHANNEL_ID] == TWO_HOURS
