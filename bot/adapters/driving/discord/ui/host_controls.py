"""Discord UI for features 3 to 11: the host's control panel, and the popups and lists it opens.

The panel is posted in the new channel's text chat. Its buttons have fixed
custom IDs, and the channel they act on is the channel the panel is in.
"""

import asyncio
import logging
import math
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, cast

import discord

from bot.adapters.driving.discord.ui.countdown import countdown_bar
from bot.adapters.driving.discord.ui.messages import (
    client_of,
    explain,
    refuse,
    reply,
    report_failure,
)
from bot.adapters.driving.discord.use_cases import UseCases
from bot.core.domain.errors import (
    DomainError,
    InvalidAddedTime,
    InvalidCoworkingHours,
    InvalidUserLimit,
)
from bot.core.domain.temp_channel import (
    ADDED_HOURS_MAX,
    COWORKING_HOURS_MAX,
    COWORKING_HOURS_MIN,
    NAME_MAX_LENGTH,
    ROOM_ICON,
    USER_LIMIT_MAX,
    USER_LIMIT_MIN,
    duration_text,
)
from bot.core.ports.driving.commands.host_controls import (
    AddCoworkingTimeRequest,
    CoworkingTimes,
    GuestActionRequest,
    HostActionRequest,
    KickGuestUseCase,
    MuteGuestUseCase,
    RenameChannelRequest,
    SetUserLimitRequest,
    StartCoworkingRequest,
    TransferOwnershipUseCase,
    UnmuteGuestUseCase,
)
from bot.core.ports.driving.queries.host_controls import (
    GetHostedChannelRequest,
    Guest,
    GuestAction,
    HostedChannel,
    ListGuestsRequest,
)

log = logging.getLogger(__name__)

# A Discord select menu can list at most 25 options.
MAX_LISTED_GUESTS = 25


def control_panel_embed(host_mention: str) -> discord.Embed:
    """The text of the control panel, naming the channel's host."""
    return discord.Embed(
        title="Channel controls",
        description=f"{host_mention} hosts this channel. Only they can use these buttons.\n"
        "They click **Start Co-Working** to say how many hours they'll work.",
        colour=discord.Colour.blurple(),
    )


async def post_control_panel(channel: discord.VoiceChannel, host: discord.abc.User) -> None:
    """Post the control panel in the channel's text chat."""
    view = HostControlsView()
    await channel.send(
        embed=control_panel_embed(host.mention),
        view=view,
        allowed_mentions=discord.AllowedMentions.none(),
    )
    # The HostControlsView registered in setup_hook handles clicks on every
    # panel, including panels posted before a restart. Stop this copy so
    # discord.py does not keep a view in memory for every panel ever posted.
    view.stop()


class HostControlsView(discord.ui.View):
    def __init__(self) -> None:
        super().__init__(timeout=None)

    # Discord shows each button's emoji before its label.
    @discord.ui.button(
        label="Start Co-Working",
        emoji="\N{BRIEFCASE}",
        style=discord.ButtonStyle.success,
        custom_id="tempvoice:start",
        row=0,
    )
    async def start_coworking(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        # Refuse anyone but the host before the popup opens.
        if await hosted_channel(interaction) is not None:
            await interaction.response.send_modal(CoworkingHoursModal())

    @discord.ui.button(label="Rename", emoji="\u270f\ufe0f", custom_id="tempvoice:rename", row=1)  # ✏️
    async def rename(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        channel = await hosted_channel(interaction)
        if channel is not None:
            await interaction.response.send_modal(RenameModal(channel.name))

    @discord.ui.button(label="Set limit", emoji="\N{BUSTS IN SILHOUETTE}", custom_id="tempvoice:limit", row=1)
    async def set_limit(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        channel = await hosted_channel(interaction)
        if channel is not None:
            await interaction.response.send_modal(UserLimitModal(channel.user_limit))

    @discord.ui.button(label="Lock", emoji="\N{LOCK}", custom_id="tempvoice:lock", row=1)
    async def lock(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await _set_locked(interaction, locked=True)

    @discord.ui.button(label="Unlock", emoji="\N{OPEN LOCK}", custom_id="tempvoice:unlock", row=1)
    async def unlock(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await _set_locked(interaction, locked=False)

    @discord.ui.button(
        label="Kick",
        emoji="\N{WOMANS BOOTS}",
        style=discord.ButtonStyle.danger,
        custom_id="tempvoice:kick",
        row=2,
    )
    async def kick(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await _pick_guest(interaction, KICK)

    @discord.ui.button(
        label="Mute", emoji="\N{SPEAKER WITH CANCELLATION STROKE}", custom_id="tempvoice:mute", row=2
    )
    async def mute(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await _pick_guest(interaction, MUTE)

    @discord.ui.button(
        label="Unmute", emoji="\N{SPEAKER WITH THREE SOUND WAVES}", custom_id="tempvoice:unmute", row=2
    )
    async def unmute(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await _pick_guest(interaction, UNMUTE)

    @discord.ui.button(label="Transfer Ownership", emoji="\N{CROWN}", custom_id="tempvoice:transfer", row=2)
    async def transfer(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await _pick_guest(interaction, TRANSFER)

    @discord.ui.button(
        label="End Co-Working",
        emoji="\N{OCTAGONAL SIGN}",
        style=discord.ButtonStyle.danger,
        custom_id="tempvoice:endroom",
        row=2,
    )
    async def end_room(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await end_channel(interaction)

    async def on_error(
        self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item[Any], /
    ) -> None:
        await report_failure(interaction, error)


def _host_request(interaction: discord.Interaction) -> HostActionRequest:
    return HostActionRequest(channel_id=cast(int, interaction.channel_id), actor_id=interaction.user.id)


async def hosted_channel(interaction: discord.Interaction) -> HostedChannel | None:
    """Return the channel to fill in a popup, or refuse a member who is not the host."""
    request = GetHostedChannelRequest(
        channel_id=cast(int, interaction.channel_id), actor_id=interaction.user.id
    )
    try:
        return await client_of(interaction).use_cases.get_hosted_channel.execute(request)
    except DomainError as error:
        await refuse(interaction, error)
        return None


async def end_channel(interaction: discord.Interaction) -> None:
    """Delete the channel if the member is its host, for the naming prompt and the panel."""
    # Acknowledge the click without a visible reply: deleting the channel
    # deletes its text chat, the clicked message included, so the bot only
    # replies if it refuses.
    await interaction.response.defer()
    try:
        await client_of(interaction).use_cases.close_channel.execute(_host_request(interaction))
    except DomainError as error:
        await refuse(interaction, error)


# --- Feature 10: start co-working ---------------------------------------------


def coworking_announcement(host: discord.abc.User, times: CoworkingTimes) -> str:
    """Tell the channel that the host started co-working, for how long and when, in each reader's own time.

    The status can only show one time zone (UTC). Discord shows a timestamp
    tag in a message in each reader's own time zone and format. The end, which
    the host can move with Add time, is in the timer below (coworking_timer_embed).
    """
    start = discord.utils.format_dt(times.started_at, "t")
    return (
        f"{host.mention} started co-working for **{duration_text(times.duration).lower()}** at {start}."
    )


# How often the co-working timer is redrawn. Its clock shows minutes, and
# Discord limits how often a bot can edit messages.
COWORKING_TIMER_STEP = 60  # seconds


def coworking_timer_embed(times: CoworkingTimes, now: datetime) -> discord.Embed:
    """The co-working timer as it looks at a given moment: the end, a bar and the time left in hours and minutes.

    Discord shows the end in each reader's own time, and counts down the
    relative one ("in 2 hours") by itself.
    """
    left = max(times.ends_at - now, timedelta(0))
    bar, colour = countdown_bar(left / times.duration)
    end = discord.utils.format_dt(times.ends_at, "t")
    relative = discord.utils.format_dt(times.ends_at, "R")
    embed = discord.Embed(title="Co-working timer", description=f"Until {end} ({relative})", colour=colour)
    embed.add_field(name="Time left", value=f"{bar}  **{_time_left(left)}**", inline=False)
    return embed


def _time_left(left: timedelta) -> str:
    """The time left in hours and minutes, such as "1 h 45 min", "2 h 0 min" or "0 h 5 min".

    A part of a minute counts as a whole one, so the clock reaches 0 only at
    the end, when it says "Time's up!".
    """
    hours, minutes = divmod(math.ceil(left.total_seconds() / 60), 60)
    if hours == minutes == 0:
        return "Time's up!"
    return f"{hours} h {minutes} min"


async def count_down_coworking(message: discord.Message, times: CoworkingTimes) -> None:
    """Redraw the co-working timer in a message every minute, and once more when the time is up.

    The redraws fall on whole minutes before the end, so the clock shows round
    numbers. Stops early once the message is deleted, with its channel or
    because the host started again.
    """
    while True:
        left = (times.ends_at - discord.utils.utcnow()).total_seconds()
        if left <= 0:
            return
        next_redraw = (math.ceil(left / COWORKING_TIMER_STEP) - 1) * COWORKING_TIMER_STEP  # seconds left then
        await asyncio.sleep(left - next_redraw)
        try:
            # Only the embed changes, so the host is not mentioned again.
            await message.edit(embed=coworking_timer_embed(times, discord.utils.utcnow()))
        except discord.NotFound:
            return
        except (discord.HTTPException, discord.RateLimited):
            log.warning("Could not redraw the co-working timer in message %s", message.id, exc_info=True)


class CoworkingHoursModal(discord.ui.Modal, title="Start co-working"):
    """The popup that asks the host how many hours they wish to work."""

    def __init__(self) -> None:
        super().__init__()
        self.hours: discord.ui.TextInput = discord.ui.TextInput(
            placeholder="2", min_length=1, max_length=len(str(COWORKING_HOURS_MAX))
        )
        self.add_item(
            discord.ui.Label(
                text="How many hours do you wish to work?",
                description=f"A whole number from {COWORKING_HOURS_MIN} to {COWORKING_HOURS_MAX}. "
                "It's shown under the channel's name.",
                component=self.hours,
            )
        )

    async def on_submit(self, interaction: discord.Interaction) -> None:
        # StartCoworking checks the range; this only refuses text that is not a number.
        text = self.hours.value.strip()
        if not text.isdecimal():
            await refuse(interaction, InvalidCoworkingHours())
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        request = StartCoworkingRequest(
            channel_id=cast(int, interaction.channel_id),
            actor_id=interaction.user.id,
            hours=int(text),
        )
        try:
            times = await client_of(interaction).use_cases.start_coworking.execute(request)
        except DomainError as error:
            await refuse(interaction, error)
            return

        message = f"Started co-working. The channel's status now reads **{times.status}**."
        channel = interaction.client.get_channel(request.channel_id)
        try:
            if not isinstance(channel, discord.VoiceChannel):
                raise LookupError(f"Voice channel {request.channel_id} not found")
            view = CoworkingTimerView()
            # The host is shown, not pinged.
            timer = await channel.send(
                coworking_announcement(interaction.user, times),
                embed=coworking_timer_embed(times, discord.utils.utcnow()),
                view=view,
                allowed_mentions=discord.AllowedMentions.none(),
            )
            # The CoworkingTimerView registered in setup_hook handles clicks on
            # every timer, including timers posted before a restart.
            view.stop()
            await client_of(interaction).start_coworking_timer(channel.id, timer, times)
        except (discord.HTTPException, LookupError):
            log.exception("Could not post the co-working timer in channel %s", request.channel_id)
            message += " I couldn't post the timer in the chat, though."
        await reply(interaction, message)

    async def on_error(self, interaction: discord.Interaction, error: Exception, /) -> None:
        await report_failure(interaction, error)


class CoworkingTimerView(discord.ui.View):
    """The timer's Add time button. Its fixed custom ID acts on the channel the timer is in."""

    def __init__(self) -> None:
        super().__init__(timeout=None)

    @discord.ui.button(
        label="Add time",
        emoji="\N{HEAVY PLUS SIGN}",
        style=discord.ButtonStyle.primary,
        custom_id="tempvoice:addtime",
    )
    async def add_time(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        # Refuse anyone but the host before the popup opens.
        if await hosted_channel(interaction) is not None:
            await interaction.response.send_modal(AddTimeModal())


# The choices in the Add time popup. AddCoworkingTime accepts any minute; the
# popup offers steps of 5 to keep the list short.
ADDED_MINUTES_STEP = 5
DEFAULT_ADDED_HOURS = 0
DEFAULT_ADDED_MINUTES = 30


class AddTimeModal(discord.ui.Modal, title="Add co-working time"):
    """The popup that asks the host how many hours and minutes to add."""

    def __init__(self) -> None:
        super().__init__()
        self.hours = number_select(range(ADDED_HOURS_MAX + 1), chosen=DEFAULT_ADDED_HOURS)
        self.minutes = number_select(range(0, 60, ADDED_MINUTES_STEP), chosen=DEFAULT_ADDED_MINUTES)
        self.add_item(discord.ui.Label(text="Hours to add", component=self.hours))
        self.add_item(
            discord.ui.Label(
                text="Minutes to add",
                description="Both are added together, such as 1 hour and 30 minutes.",
                component=self.minutes,
            )
        )

    async def on_submit(self, interaction: discord.Interaction) -> None:
        hours, minutes = chosen_number(self.hours), chosen_number(self.minutes)
        if hours is None or minutes is None:
            await refuse(interaction, InvalidAddedTime())
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        request = AddCoworkingTimeRequest(
            channel_id=cast(int, interaction.channel_id),
            actor_id=interaction.user.id,
            hours=hours,
            minutes=minutes,
        )
        try:
            times = await client_of(interaction).use_cases.add_coworking_time.execute(request)
        except DomainError as error:
            await refuse(interaction, error)
            return

        added = duration_text(timedelta(hours=hours, minutes=minutes)).lower()
        end = discord.utils.format_dt(times.ends_at, "t")
        message = f"Added **{added}**. Co-working now runs until {end}."
        timer = interaction.message  # the timer whose button opened this popup
        try:
            if timer is None:
                raise LookupError("The timer message is unknown")
            await timer.edit(embed=coworking_timer_embed(times, discord.utils.utcnow()))
            await client_of(interaction).start_coworking_timer(request.channel_id, timer, times)
        except (discord.HTTPException, LookupError):
            log.exception("Could not redraw the co-working timer in channel %s", request.channel_id)
            message += " I couldn't update the timer in the chat, though."
        await reply(interaction, message)

    async def on_error(self, interaction: discord.Interaction, error: Exception, /) -> None:
        await report_failure(interaction, error)


# --- Features 6 and 7: lock and unlock ----------------------------------------


async def _set_locked(interaction: discord.Interaction, *, locked: bool) -> None:
    await interaction.response.defer(ephemeral=True, thinking=True)
    use_cases = client_of(interaction).use_cases
    use_case = use_cases.lock_channel if locked else use_cases.unlock_channel
    try:
        await use_case.execute(_host_request(interaction))
    except DomainError as error:
        await refuse(interaction, error)
        return
    if locked:
        await reply(interaction, "Locked. Nobody new can join except you; everyone here can stay.")
    else:
        await reply(interaction, "Unlocked. Anyone who could join before can join again.")


# --- Feature 3: rename --------------------------------------------------------


class RenameModal(discord.ui.Modal, title="Rename your channel"):
    def __init__(self, current_name: str) -> None:
        super().__init__()
        self.new_name: discord.ui.TextInput = discord.ui.TextInput(
            default=current_name[:NAME_MAX_LENGTH], min_length=1, max_length=NAME_MAX_LENGTH
        )
        self.add_item(
            discord.ui.Label(
                text="New name",
                description=f"The bot puts {ROOM_ICON} in front of it.",
                component=self.new_name,
            )
        )

    async def on_submit(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True, thinking=True)
        request = RenameChannelRequest(
            channel_id=cast(int, interaction.channel_id),
            actor_id=interaction.user.id,
            name=self.new_name.value,
        )
        try:
            name = await client_of(interaction).use_cases.rename_channel.execute(request)
        except DomainError as error:
            await refuse(interaction, error)
            return
        await reply(interaction, f"Renamed the channel to **{discord.utils.escape_markdown(name)}**.")

    async def on_error(self, interaction: discord.Interaction, error: Exception, /) -> None:
        await report_failure(interaction, error)


# --- Feature 4: user limit ----------------------------------------------------


def number_select(numbers: range, chosen: int) -> discord.ui.Select:
    """A required choice of whole numbers, with the chosen one selected to start with, if it is one of them."""
    return discord.ui.Select(
        options=[
            discord.SelectOption(label=str(number), value=str(number), default=number == chosen)
            for number in numbers
        ],
        required=True,
    )


def user_limit_select(chosen: int) -> discord.ui.Select:
    """A required choice of USER_LIMIT_MIN to USER_LIMIT_MAX people, for the naming and Set limit popups.

    The chosen limit is selected to start with. If it is not one of the
    choices, for example because an admin changed the limit in Discord,
    none is, and the host must pick one.
    """
    return number_select(range(USER_LIMIT_MIN, USER_LIMIT_MAX + 1), chosen)


def chosen_number(select: discord.ui.Select) -> int | None:
    """The number the host picked in a number_select, or None if Discord sent something that is not one number.

    The select is required, so Discord sends exactly one of its values. The
    use cases check the range themselves.
    """
    choices = select.values
    if len(choices) != 1 or not choices[0].isdecimal():
        return None
    return int(choices[0])


class UserLimitModal(discord.ui.Modal, title="Set the user limit"):
    def __init__(self, current_limit: int) -> None:
        super().__init__()
        self.user_limit = user_limit_select(chosen=current_limit)
        self.add_item(
            discord.ui.Label(
                text="Maximum number of people",
                description="How many people can be in the channel, you included.",
                component=self.user_limit,
            )
        )

    async def on_submit(self, interaction: discord.Interaction) -> None:
        user_limit = chosen_number(self.user_limit)
        if user_limit is None:
            await refuse(interaction, InvalidUserLimit())
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        request = SetUserLimitRequest(
            channel_id=cast(int, interaction.channel_id),
            actor_id=interaction.user.id,
            user_limit=user_limit,
        )
        try:
            await client_of(interaction).use_cases.set_user_limit.execute(request)
        except DomainError as error:
            await refuse(interaction, error)
            return
        await reply(interaction, f"Set the user limit to {request.user_limit}.")

    async def on_error(self, interaction: discord.Interaction, error: Exception, /) -> None:
        await report_failure(interaction, error)


# --- Features 5, 8, 9 and 11: kick, mute, unmute and transfer to a guest -----


GuestUseCase = KickGuestUseCase | MuteGuestUseCase | UnmuteGuestUseCase | TransferOwnershipUseCase

# Runs once the use case has succeeded, with the interaction, the control panel
# the host clicked (if Discord sent it) and the guest's ID.
FollowUp = Callable[[discord.Interaction, discord.Message | None, int], Awaitable[None]]


@dataclass(frozen=True)
class GuestControl:
    """A button that lists guests and acts on the one the host picks."""

    action: GuestAction  # which guests the ListGuests query returns
    verb: str
    done: str  # {guest} is replaced with a mention of the guest
    use_case: Callable[[UseCases], GuestUseCase]
    follow_up: FollowUp | None = None


async def _announce_new_host(
    interaction: discord.Interaction, panel: discord.Message | None, new_host_id: int
) -> None:
    """Show the new host on the control panel, and tell the channel, pinging the new host.

    A failure is only logged: the new host is already in charge.
    """
    new_host = f"<@{new_host_id}>"
    if panel is not None:
        try:
            await panel.edit(embed=control_panel_embed(new_host))
        except discord.HTTPException:
            log.warning("Could not show the new host on the control panel %s", panel.id, exc_info=True)
    channel = interaction.client.get_channel(cast(int, interaction.channel_id))
    if not isinstance(channel, discord.VoiceChannel):
        return
    try:
        await channel.send(
            f"{interaction.user.mention} handed this channel over to {new_host}, "
            "who can now use the controls.",
            allowed_mentions=discord.AllowedMentions(users=[discord.Object(id=new_host_id)]),
        )
    except discord.HTTPException:
        log.warning("Could not announce the new host in channel %s", channel.id, exc_info=True)


KICK = GuestControl(
    action=GuestAction.KICK,
    verb="kick",
    done="Kicked {guest}.",
    use_case=lambda use_cases: use_cases.kick_guest,
)
MUTE = GuestControl(
    action=GuestAction.MUTE,
    verb="mute",
    done="Muted {guest}. The mute is lifted when they leave this channel.",
    use_case=lambda use_cases: use_cases.mute_guest,
)
UNMUTE = GuestControl(
    action=GuestAction.UNMUTE,
    verb="unmute",
    done="Unmuted {guest}.",
    use_case=lambda use_cases: use_cases.unmute_guest,
)
TRANSFER = GuestControl(
    action=GuestAction.TRANSFER,
    verb="make the host",
    done="{guest} is now the host. Only they can use the controls.",
    use_case=lambda use_cases: use_cases.transfer_ownership,
    follow_up=_announce_new_host,
)


async def _pick_guest(interaction: discord.Interaction, control: GuestControl) -> None:
    request = ListGuestsRequest(
        channel_id=cast(int, interaction.channel_id),
        actor_id=interaction.user.id,
        action=control.action,
    )
    try:
        guests = await client_of(interaction).use_cases.list_guests.execute(request)
    except DomainError as error:
        await refuse(interaction, error)
        return
    if not guests:
        await reply(interaction, f"There's nobody in this channel you can {control.verb}.")
        return
    await interaction.response.send_message(
        f"Who do you want to {control.verb}?",
        view=GuestPicker(control, guests, panel=interaction.message),
        ephemeral=True,
    )


class GuestPicker(discord.ui.View):
    """A list of guests, shown only to the host, to choose who to kick, mute, unmute or make the host."""

    def __init__(
        self, control: GuestControl, guests: list[Guest], *, panel: discord.Message | None = None
    ) -> None:
        super().__init__(timeout=120)
        self._control = control
        self._panel = panel  # the control panel whose button opened this list
        placeholder = f"Choose who to {control.verb}"
        if len(guests) <= MAX_LISTED_GUESTS:
            self._select: discord.ui.Select | discord.ui.UserSelect = discord.ui.Select(
                placeholder=placeholder,
                options=[
                    discord.SelectOption(label=guest.display_name[:100], value=str(guest.member_id))
                    for guest in guests
                ],
            )
        else:
            # Too many to list: let the host search members instead.
            self._select = discord.ui.UserSelect(placeholder=placeholder)
        self._select.callback = self._chosen
        self.add_item(self._select)

    async def _chosen(self, interaction: discord.Interaction) -> None:
        [choice] = self._select.values
        guest_id = int(choice) if isinstance(choice, str) else choice.id
        await interaction.response.defer()
        request = GuestActionRequest(
            channel_id=cast(int, interaction.channel_id),
            actor_id=interaction.user.id,
            guest_id=guest_id,
        )
        try:
            await self._control.use_case(client_of(interaction).use_cases).execute(request)
        except DomainError as error:
            message = explain(error)
            succeeded = False
        else:
            message = self._control.done.format(guest=f"<@{guest_id}>")
            succeeded = True
        await interaction.edit_original_response(
            content=message, view=None, allowed_mentions=discord.AllowedMentions.none()
        )
        self.stop()
        if succeeded and self._control.follow_up is not None:
            await self._control.follow_up(interaction, self._panel, guest_id)

    async def on_error(
        self, interaction: discord.Interaction, error: Exception, item: discord.ui.Item[Any], /
    ) -> None:
        await report_failure(interaction, error)
