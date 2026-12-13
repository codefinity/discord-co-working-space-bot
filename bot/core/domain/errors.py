"""Errors for requests the bot refuses because they break a business rule.

The Discord adapter turns each of these into a message for the member.
"""


class DomainError(Exception):
    """Base class for requests the bot refuses."""


class InvalidChannelName(DomainError):
    """The channel name is blank or too long."""


class InvalidCoworkingHours(DomainError):
    """The hours the host will work are not a whole number from 1 to 12."""


class InvalidAddedTime(DomainError):
    """The time the host wants to add is none, or more than 12 hours and 59 minutes."""


class NoCoworkingSession(DomainError):
    """The host wants to add time, but the bot knows of no co-working session in the channel.

    Either the host has not started co-working, or the bot restarted since:
    it keeps sessions in memory only.
    """


class InvalidUserLimit(DomainError):
    """The user limit is not one the host can choose (2 to 5)."""


class NotInTriggerChannel(DomainError):
    """The member is not, or no longer, in the trigger channel they asked from."""


class AlreadyHostsChannel(DomainError):
    """The member already hosts a channel, and a member hosts only one at a time."""

    def __init__(self, channel_id: int) -> None:
        super().__init__(channel_id)
        self.channel_id = channel_id


class NotATempChannel(DomainError):
    """The channel is not an open channel created by the bot."""


class NotTheHost(DomainError):
    """Only the channel's host may do this."""


class CannotTargetHost(DomainError):
    """The host tried to kick, mute or unmute themselves."""


class GuestNotInChannel(DomainError):
    """The guest is not, or no longer, in the channel."""


class CannotTransferToBot(DomainError):
    """The host tried to hand the channel to a bot, which cannot use the controls."""


class GuestHostsAnotherChannel(DomainError):
    """The member the host chose already hosts a channel with people in it, and a member hosts one at a time."""

    def __init__(self, channel_id: int) -> None:
        super().__init__(channel_id)
        self.channel_id = channel_id


class NotMutedByHost(DomainError):
    """The guest was not muted with the host controls, or the bot has restarted since."""


class TryAgainLater(DomainError):
    """Discord is limiting how often this can be done. Driven adapters raise it."""

    def __init__(self, retry_after: float) -> None:
        super().__init__(retry_after)
        self.retry_after = retry_after
