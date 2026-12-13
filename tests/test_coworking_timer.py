"""The co-working timer posted when the host starts co-working (feature 10)."""

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import discord
import pytest

from bot.adapters.driving.discord.client import TempVoiceClient
from bot.adapters.driving.discord.ui import host_controls
from bot.adapters.driving.discord.ui.host_controls import count_down_coworking, coworking_timer_embed
from bot.core.ports.driving.commands.host_controls import CoworkingTimes

STARTED_AT = datetime(2026, 12, 13, 14, 30, tzinfo=UTC)
GREEN, YELLOW, RED, EMPTY = "🟩", "🟨", "🟥", "⬛"
CHANNEL_ID = 500


def session(*, minutes: float) -> CoworkingTimes:
    ends_at = STARTED_AT + timedelta(minutes=minutes)
    return CoworkingTimes(status="(not shown)", started_at=STARTED_AT, ends_at=ends_at)


def draw(minutes_left: float) -> tuple[str, discord.Colour]:
    started = session(minutes=120)
    embed = coworking_timer_embed(started, started.ends_at - timedelta(minutes=minutes_left))
    [field] = embed.fields
    return field.value, embed.colour


@pytest.mark.parametrize(
    ("minutes_left", "bar", "clock", "colour"),
    [
        (120, GREEN * 10, "2 h 0 min", discord.Colour.green()),
        (105, GREEN * 9 + EMPTY, "1 h 45 min", discord.Colour.green()),
        (60, YELLOW * 5 + EMPTY * 5, "1 h 0 min", discord.Colour.gold()),
        (45, YELLOW * 4 + EMPTY * 6, "0 h 45 min", discord.Colour.gold()),
        (24, RED * 2 + EMPTY * 8, "0 h 24 min", discord.Colour.red()),
        (1, RED + EMPTY * 9, "0 h 1 min", discord.Colour.red()),
        (0, EMPTY * 10, "Time's up!", discord.Colour.red()),
    ],
)
def test_the_bar_shrinks_and_changes_colour_as_the_hours_run_out(minutes_left, bar, clock, colour):
    assert draw(minutes_left) == (f"{bar}  **{clock}**", colour)


def test_a_part_minute_left_shows_as_a_whole_minute():
    assert draw(0.5)[0].endswith("**0 h 1 min**")
    assert draw(59.5)[0].endswith("**1 h 0 min**")


def test_a_late_redraw_shows_the_time_is_up():
    assert draw(-3)[0] == f"{EMPTY * 10}  **Time's up!**"


class Message:
    """Records the bot's edits to its message, and whether it was deleted."""

    def __init__(self, message_id: int = 1, *, gone: bool = False) -> None:
        self.id = message_id
        self.redrawn: list[str] = []
        self.deleted = False
        self._gone = gone

    async def edit(self, *, embed: discord.Embed) -> None:
        if self._gone:
            raise discord.NotFound(SimpleNamespace(status=404, reason="Not Found"), "Unknown Message")
        [field] = embed.fields
        self.redrawn.append(field.value.split("**")[1])

    async def delete(self) -> None:
        self.deleted = True


@pytest.fixture
def clock(monkeypatch):
    """A clock that starts when the host started, and that asyncio.sleep moves on."""
    now = [STARTED_AT]

    async def sleep(seconds: float) -> None:
        now[0] += timedelta(seconds=seconds)

    monkeypatch.setattr(host_controls.discord.utils, "utcnow", lambda: now[0])
    monkeypatch.setattr(host_controls.asyncio, "sleep", sleep)
    return now


def test_the_timer_is_redrawn_every_minute_until_the_time_is_up(clock):
    message = Message()

    asyncio.run(count_down_coworking(message, session(minutes=3)))  # type: ignore[arg-type]

    assert message.redrawn == ["0 h 2 min", "0 h 1 min", "Time's up!"]
    assert clock[0] == STARTED_AT + timedelta(minutes=3)


def test_the_timer_stops_once_its_message_is_deleted(clock):
    asyncio.run(count_down_coworking(Message(gone=True), session(minutes=120)))  # type: ignore[arg-type]

    assert clock[0] == STARTED_AT + timedelta(minutes=1)  # one try, then it stopped


def run_with_client(scenario) -> None:
    async def run():
        client = TempVoiceClient(trigger_channel_ids=frozenset({10}))
        try:
            await scenario(client)
        finally:
            for task, _ in client._coworking_timers.values():
                task.cancel()

    asyncio.run(run())


def test_starting_again_replaces_the_previous_timer_and_deletes_its_message():
    first, second = Message(1), Message(2)

    async def scenario(client):
        await client.start_coworking_timer(CHANNEL_ID, first, session(minutes=120))
        [(first_task, _)] = client._coworking_timers.values()
        await client.start_coworking_timer(CHANNEL_ID, second, session(minutes=60))
        await asyncio.sleep(0)  # let the cancellation land

        assert first_task.cancelled()
        assert first.deleted and not second.deleted
        [(second_task, message)] = client._coworking_timers.values()
        assert message is second and not second_task.done()

    run_with_client(scenario)


def test_adding_time_keeps_the_same_message():
    message = Message()

    async def scenario(client):
        await client.start_coworking_timer(CHANNEL_ID, message, session(minutes=120))
        [(first_task, _)] = client._coworking_timers.values()
        await client.start_coworking_timer(CHANNEL_ID, message, session(minutes=150))
        await asyncio.sleep(0)

        assert first_task.cancelled()
        assert not message.deleted
        [(_, kept)] = client._coworking_timers.values()
        assert kept is message

    run_with_client(scenario)


def test_a_deleted_channel_stops_its_timer():
    message = Message()

    async def ended(channel_id):
        pass

    async def scenario(client):
        client.use_cases = SimpleNamespace(end_deleted_channel=SimpleNamespace(execute=ended))
        await client.start_coworking_timer(CHANNEL_ID, message, session(minutes=120))
        [(task, _)] = client._coworking_timers.values()

        await client.on_guild_channel_delete(SimpleNamespace(id=CHANNEL_ID))
        await asyncio.sleep(0)

        assert task.cancelled()
        assert client._coworking_timers == {}

    run_with_client(scenario)
