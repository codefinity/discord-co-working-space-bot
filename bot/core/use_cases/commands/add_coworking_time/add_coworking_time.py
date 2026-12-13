"""Feature 10: the host adds time to their co-working session, in hours and minutes."""

from collections.abc import Callable
from datetime import UTC, datetime

from bot.core.domain.errors import NoCoworkingSession
from bot.core.domain.temp_channel import clean_added_time, coworking_status
from bot.core.ports.driven.channel_repository import ChannelRepository
from bot.core.ports.driven.coworking_sessions import CoworkingSessions
from bot.core.ports.driven.voice_platform import VoicePlatform
from bot.core.ports.driving.commands.host_controls import (
    AddCoworkingTimeRequest,
    AddCoworkingTimeUseCase,
    CoworkingTimes,
)
from bot.core.use_cases.commands.start_coworking.start_coworking import utc_now
from bot.core.use_cases.host_access import require_host


class AddCoworkingTime(AddCoworkingTimeUseCase):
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

    async def execute(self, request: AddCoworkingTimeRequest) -> CoworkingTimes:
        channel = await require_host(self._repository, request.channel_id, request.actor_id)
        added = clean_added_time(request.hours, request.minutes)
        session = await self._sessions.get(channel.channel_id)
        if session is None:
            raise NoCoworkingSession
        extended = session.extended_by(added, self._clock().astimezone(UTC))
        status = coworking_status(extended.duration, extended.started_at)
        await self._platform.set_topic(channel.channel_id, status)
        await self._sessions.save(channel.channel_id, extended)
        return CoworkingTimes(status=status, started_at=extended.started_at, ends_at=extended.ends_at)
