"""Command ports for features 3 to 11: what the host can do with their channel.

Every command here checks that the member who acted (the actor) hosts the
channel, and raises NotATempChannel or NotTheHost if not.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta


@dataclass(frozen=True)
class HostActionRequest:
    channel_id: int
    actor_id: int


@dataclass(frozen=True)
class RenameChannelRequest(HostActionRequest):
    name: str


@dataclass(frozen=True)
class SetUserLimitRequest(HostActionRequest):
    user_limit: int


@dataclass(frozen=True)
class GuestActionRequest(HostActionRequest):
    guest_id: int


@dataclass(frozen=True)
class StartCoworkingRequest(HostActionRequest):
    hours: int
    """How many hours the host wishes to work: 1 to 12."""


@dataclass(frozen=True)
class AddCoworkingTimeRequest(HostActionRequest):
    hours: int
    """0 to 12."""
    minutes: int
    """0 to 59. Together with hours, at least 1 minute."""


@dataclass(frozen=True)
class CoworkingTimes:
    """What StartCoworking or AddCoworkingTime did, for the bot to tell the channel."""

    status: str
    """The channel's new status, such as "2 Hours - Started at 14:30 UTC"."""
    started_at: datetime
    """When the host started, in UTC."""
    ends_at: datetime
    """When the time the host gave is up, in UTC."""

    @property
    def duration(self) -> timedelta:
        return self.ends_at - self.started_at


class RenameChannelUseCase(ABC):
    @abstractmethod
    async def execute(self, request: RenameChannelRequest) -> str:
        """Rename the channel and return the new name.

        Raises InvalidChannelName, or TryAgainLater because Discord only allows
        a channel to be renamed twice every 10 minutes.
        """


class SetUserLimitUseCase(ABC):
    @abstractmethod
    async def execute(self, request: SetUserLimitRequest) -> None:
        """Set how many members can be in the channel, the host included.

        Raises InvalidUserLimit unless the limit is 2 to 5.
        """


class LockChannelUseCase(ABC):
    @abstractmethod
    async def execute(self, request: HostActionRequest) -> None:
        """Stop anyone except the host from joining. Members already in the channel stay."""


class UnlockChannelUseCase(ABC):
    @abstractmethod
    async def execute(self, request: HostActionRequest) -> None:
        """Let members join the channel again."""


class KickGuestUseCase(ABC):
    @abstractmethod
    async def execute(self, request: GuestActionRequest) -> None:
        """Disconnect a guest from the channel.

        Raises CannotTargetHost or GuestNotInChannel.
        """


class MuteGuestUseCase(ABC):
    @abstractmethod
    async def execute(self, request: GuestActionRequest) -> None:
        """Server-mute a guest until they leave the channel or the host unmutes them.

        Raises CannotTargetHost or GuestNotInChannel.
        """


class UnmuteGuestUseCase(ABC):
    @abstractmethod
    async def execute(self, request: GuestActionRequest) -> None:
        """Lift a mute the host applied in this channel.

        Raises CannotTargetHost, GuestNotInChannel or NotMutedByHost.
        """


class StartCoworkingUseCase(ABC):
    @abstractmethod
    async def execute(self, request: StartCoworkingRequest) -> CoworkingTimes:
        """Show how long the host will work, and since when, as the channel's status.

        The status reads like "2 Hours - Started at 14:30 UTC", with the time
        the host started. Starting again replaces it. Returns the status and
        the start and end times, so the bot can also show them in each
        member's own time zone. Raises InvalidCoworkingHours unless the hours
        are a whole number from 1 to 12.
        """


class AddCoworkingTimeUseCase(ABC):
    @abstractmethod
    async def execute(self, request: AddCoworkingTimeRequest) -> CoworkingTimes:
        """Add time to the host's co-working session, and show the new length in the status.

        The status then shows the whole session, such as "2 Hours 30 Minutes -
        Started at 14:30 UTC". Once the time is up, the added time counts from
        now. Returns the status and the start and the new end. Raises
        InvalidAddedTime unless the time is 1 minute to 12 hours 59 minutes,
        and NoCoworkingSession if the bot knows of no session in the channel.
        """


class TransferOwnershipUseCase(ABC):
    @abstractmethod
    async def execute(self, request: GuestActionRequest) -> None:
        """Make a guest in the channel its host. The old host can no longer use the controls.

        If the channel is locked, the new host can rejoin it, and the old host
        no longer can. A mute the bot put on the new host in this channel is
        lifted, because a host cannot unmute themselves. The old host may then
        create a channel of their own.

        Raises CannotTargetHost, GuestNotInChannel, CannotTransferToBot, and
        GuestHostsAnotherChannel if the guest hosts another channel that
        still has people in it (one that is empty or gone is closed instead).
        Raises TryAgainLater if Discord refuses to change the lock; nothing
        has changed then.
        """
