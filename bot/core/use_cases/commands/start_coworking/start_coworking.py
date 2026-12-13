"""Feature 10: the host starts co-working, and the channel's status shows for how long and since when."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from bot.core.domain.temp_channel import CoworkingSession, clean_coworking_hours, coworking_status
from bot.core.ports.driven.channel_repository import ChannelRepository
from bot.core.ports.driven.coworking_sessions import CoworkingSessions
from bot.core.ports.driven.voice_platform import VoicePlatform
from bot.core.ports.driving.commands.host_controls import (
    CoworkingTimes,
    StartCoworkingRequest,
    StartCoworkingUseCase,
)
from bot.core.use_cases.host_access import require_host


def utc_now() -> datetime:
    return datetime.now(UTC)


class StartCoworking(StartCoworkingUseCase):
    def __init__(
        self,
        *,
        platform: VoicePlatform,
        repository: ChannelRepository,
        sessions: CoworkingSessions,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._platform = platform
        self._repository = repository
        self._sessions = sessions
        self._clock = clock  # tests pass a fixed time

    async def execute(self, request: StartCoworkingRequest) -> CoworkingTimes:
        channel = await require_host(self._repository, request.channel_id, request.actor_id)
        hours = clean_coworking_hours(request.hours)
        started_at = self._clock().astimezone(UTC)
        session = CoworkingSession(started_at=started_at, ends_at=started_at + timedelta(hours=hours))
        status = coworking_status(session.duration, started_at)
        await self._platform.set_topic(channel.channel_id, status)
        # Remembered once the status is set, so a refused status leaves the
        # previous session in place.
        await self._sessions.save(channel.channel_id, session)
        return CoworkingTimes(status=status, started_at=session.started_at, ends_at=session.ends_at)
