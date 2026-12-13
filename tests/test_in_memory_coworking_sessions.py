import asyncio
from datetime import UTC, datetime, timedelta

from bot.adapters.driven.memory.coworking_sessions import InMemoryCoworkingSessions
from bot.core.domain.temp_channel import CoworkingSession

STARTED_AT = datetime(2026, 12, 13, 14, 30, tzinfo=UTC)


def test_remembers_each_channels_latest_session():
    first = CoworkingSession(started_at=STARTED_AT, ends_at=STARTED_AT + timedelta(hours=2))
    later = CoworkingSession(started_at=STARTED_AT, ends_at=STARTED_AT + timedelta(hours=3))

    async def scenario():
        sessions = InMemoryCoworkingSessions()
        await sessions.save(600, first)
        await sessions.save(600, later)
        return await sessions.get(600), await sessions.get(601)

    assert asyncio.run(scenario()) == (later, None)
