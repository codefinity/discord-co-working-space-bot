"""The temporary voice channel, and the rules for its settings."""

from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta

from bot.core.domain.errors import (
    InvalidAddedTime,
    InvalidChannelName,
    InvalidCoworkingHours,
    InvalidUserLimit,
)

# The user limits the host can choose (the user's choice), from 2 to 5, both
# when naming the channel and with Set limit. Discord's user limit counts
# everyone in the channel, the host included.
USER_LIMIT_MIN = 2
USER_LIMIT_MAX = 5

# Features.md: the naming popup offers 2 by default. The channel is created
# with the same limit, so it already holds while the host names the channel.
STARTING_USER_LIMIT = USER_LIMIT_MIN

# How long the host has, once the channel is created, to choose its name and
# user limit. A channel they have not named by then is deleted.
NAMING_TIME_LIMIT = timedelta(minutes=2)

# Every channel's name starts with this icon (the user's choice), such as
# "🏠Nikhil's Co-Working Space", so members can tell these rooms from the server's own channels.
ROOM_ICON = "\N{HOUSE BUILDING}"

# Discord allows channel names of 1 to 100 characters. The host chooses the
# part after the icon. The icon is 1 character to Python but 2 in UTF-16,
# which is how JavaScript counts, so 2 are kept for it in case Discord does too.
CHANNEL_NAME_MAX_LENGTH = 100
NAME_MAX_LENGTH = CHANNEL_NAME_MAX_LENGTH - len(ROOM_ICON.encode("utf-16-le")) // 2

# The whole number of hours the host can say they will work when they start
# co-working. The channel's status then shows it, such as
# "2 Hours - Started at 14:30 UTC".
COWORKING_HOURS_MIN = 1
COWORKING_HOURS_MAX = 12

# How much time the host can add to a co-working session at once (the user's
# request): from 1 minute to ADDED_HOURS_MAX hours and 59 minutes.
ADDED_HOURS_MAX = 12


@dataclass(frozen=True)
class CoworkingSession:
    """When the host started co-working in a channel, and when they plan to stop."""

    started_at: datetime
    ends_at: datetime

    @property
    def duration(self) -> timedelta:
        return self.ends_at - self.started_at

    def extended_by(self, added: timedelta, now: datetime) -> "CoworkingSession":
        """The session with more time.

        Once the time is up, the added time counts from now, so the host gets
        all of it. The start stays the same.
        """
        return replace(self, ends_at=max(self.ends_at, now) + added)


@dataclass(frozen=True)
class TempChannel:
    """A voice channel the bot created, and the member who hosts it."""

    channel_id: int
    guild_id: int
    host_id: int
    name: str
    topic: str | None


def temporary_name(host_name: str) -> str:
    """The name a new channel has until its host chooses one, such as "🏠Nikhil's Co-Working Space"."""
    space = "Co-Working Space"
    suffix = f"'s {space}"
    host_name = host_name.strip()[: NAME_MAX_LENGTH - len(suffix)]
    return ROOM_ICON + (f"{host_name}{suffix}" if host_name else space)


def room_name(raw: str) -> str:
    """Return the channel's name for the name the host typed, or raise InvalidChannelName.

    The name is trimmed and the icon put in front of it. An icon the host typed
    is dropped, so a name never starts with two.
    """
    name = raw.strip().removeprefix(ROOM_ICON).strip()
    if not 1 <= len(name) <= NAME_MAX_LENGTH:
        raise InvalidChannelName
    return ROOM_ICON + name


def without_icon(channel_name: str) -> str:
    """The part of a channel's name that the host chose, to fill in the Rename popup."""
    return channel_name.removeprefix(ROOM_ICON)


def clean_coworking_hours(raw: int) -> int:
    """Return the hours the host will work, or raise InvalidCoworkingHours."""
    if not COWORKING_HOURS_MIN <= raw <= COWORKING_HOURS_MAX:
        raise InvalidCoworkingHours
    return raw


def clean_added_time(hours: int, minutes: int) -> timedelta:
    """Return the time the host wants to add to their session, or raise InvalidAddedTime."""
    if not (0 <= hours <= ADDED_HOURS_MAX and 0 <= minutes <= 59) or hours == minutes == 0:
        raise InvalidAddedTime
    return timedelta(hours=hours, minutes=minutes)


def duration_text(duration: timedelta) -> str:
    """A duration to the nearest minute, such as "2 Hours", "1 Hour 30 Minutes" or "45 Minutes"."""
    hours, minutes = divmod(round(duration.total_seconds() / 60), 60)
    parts = [f"{hours} {'Hour' if hours == 1 else 'Hours'}"] if hours else []
    if minutes or not hours:
        parts.append(f"{minutes} {'Minute' if minutes == 1 else 'Minutes'}")
    return " ".join(parts)


def coworking_status(duration: timedelta, started_at: datetime) -> str:
    """The channel's status while the host co-works, such as "2 Hours - Started at 14:30 UTC".

    Once the host adds time, it shows the whole session, such as
    "2 Hours 30 Minutes - Started at 14:30 UTC".
    """
    return f"{duration_text(duration)} - Started at {started_at.astimezone(UTC):%H:%M} UTC"


def clean_user_limit(raw: int) -> int:
    """Return the user limit the host chose, or raise InvalidUserLimit.

    The naming and Set limit popups only offer USER_LIMIT_MIN to
    USER_LIMIT_MAX, but the rule lives here, so a forged request cannot get
    around it.
    """
    if not USER_LIMIT_MIN <= raw <= USER_LIMIT_MAX:
        raise InvalidUserLimit
    return raw
