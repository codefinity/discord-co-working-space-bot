"""The countdown bar drawn in the naming prompt (feature 1g) and in the co-working timer (feature 10)."""

import math

import discord

COUNTDOWN_BAR_LENGTH = 10  # squares


def countdown_bar(share_left: float) -> tuple[str, discord.Colour]:
    """A bar of squares for the share of the time left (1.0 at the start, 0.0 at the end), and its colour.

    The bar shrinks as the time runs out, and is green, then yellow from half
    the time left, then red below a fifth. The colour is the embed's.
    """
    share_left = max(share_left, 0.0)
    filled = min(math.ceil(share_left * COUNTDOWN_BAR_LENGTH), COUNTDOWN_BAR_LENGTH)
    if share_left > 0.5:
        square, colour = "\N{LARGE GREEN SQUARE}", discord.Colour.green()
    elif share_left > 0.2:
        square, colour = "\N{LARGE YELLOW SQUARE}", discord.Colour.gold()
    else:
        square, colour = "\N{LARGE RED SQUARE}", discord.Colour.red()
    bar = square * filled + "\N{BLACK LARGE SQUARE}" * (COUNTDOWN_BAR_LENGTH - filled)
    return bar, colour
