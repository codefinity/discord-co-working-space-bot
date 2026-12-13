"""Remembers co-working sessions in memory only (driven adapter for the CoworkingSessions port).

The cost: if the bot restarts, it forgets every session, and a host who wants
to add time has to start co-working again. A session is a few bytes, and the
ID of a deleted channel is never used again, so sessions are not forgotten
when their channel ends.
"""

from bot.core.domain.temp_channel import CoworkingSession
from bot.core.ports.driven.coworking_sessions import CoworkingSessions


class InMemoryCoworkingSessions(CoworkingSessions):
    def __init__(self) -> None:
        self._sessions: dict[int, CoworkingSession] = {}

    async def save(self, channel_id: int, session: CoworkingSession) -> None:
        self._sessions[channel_id] = session

    async def get(self, channel_id: int) -> CoworkingSession | None:
        return self._sessions.get(channel_id)
