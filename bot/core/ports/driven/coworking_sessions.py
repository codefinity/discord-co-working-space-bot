"""Port for remembering each channel's co-working session, so the host can add time to it.

Like muted guests and the channels waiting for a name, sessions are not stored
in the database (the user's choice for such state), so implementations may
forget them when the bot restarts. The host then has to start co-working
again before adding time.
"""

from abc import ABC, abstractmethod

from bot.core.domain.temp_channel import CoworkingSession


class CoworkingSessions(ABC):
    @abstractmethod
    async def save(self, channel_id: int, session: CoworkingSession) -> None:
        """Remember the channel's session, in place of any earlier one."""

    @abstractmethod
    async def get(self, channel_id: int) -> CoworkingSession | None:
        """The channel's session, or None if the bot knows of none."""
