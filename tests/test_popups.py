"""The popups: naming the channel (feature 1e), setting the limit (feature 4), and starting
co-working and adding time (feature 10); and the co-working timer's message."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import discord

from bot.adapters.driving.discord.ui.create_channel import NameAndLimitModal
from bot.adapters.driving.discord.ui.host_controls import (
    AddTimeModal,
    CoworkingHoursModal,
    CoworkingTimerView,
    HostControlsView,
    UserLimitModal,
    coworking_announcement,
    coworking_timer_embed,
)
from bot.core.ports.driving.commands.host_controls import CoworkingTimes


def build[T](make: Callable[[], T]) -> T:
    async def run() -> T:
        return make()  # discord.py needs a running event loop for this

    return asyncio.run(run())


def chosen(select: discord.ui.Select) -> list[str]:
    return [option.value for option in select.options if option.default]


def label_texts(modal: discord.ui.Modal) -> list[str]:
    return [item.text for item in modal.children if isinstance(item, discord.ui.Label)]


def test_offers_a_user_limit_from_2_to_5_with_2_chosen():
    select = build(NameAndLimitModal).user_limit

    assert [option.value for option in select.options] == ["2", "3", "4", "5"]
    assert chosen(select) == ["2"]
    assert select.required
    assert (select.min_values, select.max_values) == (1, 1)


def test_set_limit_offers_2_to_5_with_the_current_limit_chosen():
    select = build(lambda: UserLimitModal(current_limit=4)).user_limit

    assert [option.value for option in select.options] == ["2", "3", "4", "5"]
    assert chosen(select) == ["4"]
    assert select.required


def test_set_limit_chooses_nothing_when_the_current_limit_is_outside_2_to_5():
    # For example, an admin set the limit in Discord.
    assert chosen(build(lambda: UserLimitModal(current_limit=10)).user_limit) == []


def test_the_naming_popup_asks_for_the_name_then_the_user_limit_and_no_topic():
    assert label_texts(build(NameAndLimitModal)) == ["Channel name", "User limit"]


def test_the_start_popup_asks_how_many_hours():
    popup = build(CoworkingHoursModal)

    assert label_texts(popup) == ["How many hours do you wish to work?"]
    assert popup.hours.required


def test_transfer_ownership_sits_with_the_guest_buttons_before_end_co_working():
    buttons = [item for item in build(HostControlsView).children if isinstance(item, discord.ui.Button)]
    last_row = [button.label for button in buttons if button.row == buttons[-1].row]

    assert last_row == ["Kick", "Mute", "Unmute", "Transfer Ownership", "End Co-Working"]


def test_start_coworking_is_the_first_button_on_the_panel_alone_on_its_row():
    buttons = [item for item in build(HostControlsView).children if isinstance(item, discord.ui.Button)]

    assert buttons[0].label == "Start Co-Working"
    assert [button.row for button in buttons].count(buttons[0].row) == 1


STARTED_AT = datetime(2026, 12, 13, 14, 30, tzinfo=UTC)
HOST = SimpleNamespace(mention="<@100>")


def times(**duration: float) -> CoworkingTimes:
    ends_at = STARTED_AT + timedelta(**duration)
    return CoworkingTimes(status="(not shown)", started_at=STARTED_AT, ends_at=ends_at)


def announcement(**duration: float) -> str:
    return coworking_announcement(HOST, times(**duration))  # type: ignore[arg-type]


def test_the_announcement_gives_the_start_as_a_tag_discord_shows_in_each_readers_time_zone():
    start = int(STARTED_AT.timestamp())

    assert announcement(hours=2) == f"<@100> started co-working for **2 hours** at <t:{start}:t>."


def test_the_announcement_says_hour_for_one_hour():
    assert "**1 hour**" in announcement(hours=1)


def test_the_timer_gives_the_end_as_tags_discord_shows_in_each_readers_time_zone():
    end = int((STARTED_AT + timedelta(hours=2, minutes=30)).timestamp())

    embed = coworking_timer_embed(times(hours=2, minutes=30), STARTED_AT)

    assert embed.description == f"Until <t:{end}:t> (<t:{end}:R>)"


def test_the_timer_has_an_add_time_button():
    [button] = build(CoworkingTimerView).children

    assert button.label == "Add time"
    assert button.custom_id == "tempvoice:addtime"


def test_the_add_time_popup_offers_0_to_12_hours_and_minutes_in_steps_of_5():
    popup = build(AddTimeModal)

    assert label_texts(popup) == ["Hours to add", "Minutes to add"]
    assert [option.value for option in popup.hours.options] == [str(h) for h in range(13)]
    assert [option.value for option in popup.minutes.options] == [str(m) for m in range(0, 60, 5)]
    assert popup.hours.required and popup.minutes.required


def test_the_add_time_popup_starts_at_30_minutes():
    popup = build(AddTimeModal)

    assert (chosen(popup.hours), chosen(popup.minutes)) == (["0"], ["30"])
