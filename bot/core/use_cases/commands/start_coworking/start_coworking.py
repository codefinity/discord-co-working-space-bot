"""Feature 10: the host starts co-working, and the channel's status shows for how long and since when."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from bot.core.domain.temp_channel import clean_coworking_hours, coworking_status
from bot.core.ports.driven.channel_repository import ChannelRepository
from bot.core.ports.driven.voice_platform import VoicePlatform
from bot.core.ports.driving.commands.host_controls import (
    CoworkingStarted,
    StartCoworkingRequest,
    StartCoworkingUseCase,
)
from bot.core.use_cases.host_access import require_host


def _utc_now() -> datetime:
    return datetime.now(UTC)


class StartCoworking(StartCoworkingUseCase):
    def __init__(
        self,
        *,
        platform: VoicePlatform,
        repository: ChannelRepository,
        clock: Callable[[], datetime] = _utc_now,
    ) -> None:
        self._platform = platform
        self._repository = repository
        self._clock = clock  # tests pass a fixed time

    async def execute(self, request: StartCoworkingRequest) -> CoworkingStarted:
        channel = await require_host(self._repository, request.channel_id, request.actor_id)
        hours = clean_coworking_hours(request.hours)
        started_at = self._clock().astimezone(UTC)
        status = coworking_status(hours, started_at)
        await self._platform.set_topic(channel.channel_id, status)
        return CoworkingStarted(
            hours=hours,
            status=status,
            started_at=started_at,
            ends_at=started_at + timedelta(hours=hours),
        )
