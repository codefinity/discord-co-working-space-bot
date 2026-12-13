# Co-working space bot for Discord

This Discord bot lets members create their own small co-working voice channels when they need them. A member joins the "Create Your Workspace" voice channel, and the bot creates a channel for them, moves them into it and makes them its host. The member then picks the channel's name and user limit (2 to 5 people) in a popup, and clicks **Start Co-Working** to say how many hours they'll work. The host controls the channel with a panel of buttons, and the bot deletes the channel when the last person leaves.

It is a copy of the temporary room bot (the one behind "Create Your Room"), and works the same way, except that new channels are called "🏠<name>'s Co-Working Space", the button that ends a channel is called **End Co-Working**, the popup asks for the user limit instead of a topic, the user limit is always 2 to 5 (Set limit included), the status under the channel's name comes from **Start Co-Working**, the host can hand the channel to a guest with **Transfer Ownership**, and everyone in a channel must use push-to-talk.

## How it works

1. A member joins a **trigger channel**, such as "Create Your Workspace", one of the voice channels you choose. The bot creates a voice channel called "🏠<their name>'s Co-Working Space" in that trigger channel's category, with the category's permissions and a user limit of 2. It moves the member into the channel and makes them its host.
   Everyone in the channel, the host included, starts out silent: they are heard only while they hold their push-to-talk key. Discord switches them to push-to-talk in that channel.
2. In the new channel's text chat, the bot posts a reminder to report bugs, with a link to your bug report channel if you set one. Next it posts a card saying the channel uses push-to-talk, with a red **How do I set up push-to-talk?** button. Whoever clicks it gets the setup steps in a reply only they can see, with keys, key combinations and mouse buttons that work well for it. Then it posts a message that asks the host to name the channel, with a countdown: the host has **2 minutes**. A bar of coloured squares shrinks and turns from green to yellow to red, next to the time left, redrawn every 5 seconds.
3. The host clicks **Change name and limit**. A popup asks for the channel's name, which is required, and its user limit: 2, 3, 4 or 5 people, the host included, with 2 already chosen. The bot applies them when the host clicks **Submit**. The bot puts 🏠 in front of every room's name, including the one the host chooses. The bot then replaces the message with a control panel, where the host clicks **Start Co-Working** to begin (see Host controls).
4. Instead, the host can click **End Co-Working** on that message to delete the channel straight away.
5. If the host hasn't submitted the popup when the 2 minutes are up, the bot deletes the channel, and everyone in it is disconnected.
6. When everyone has left, the bot deletes the channel.

You can have several trigger channels, for example one per category, or one in each server the bot is in. Each one creates channels in its own category.

## Host controls

Everyone in the channel can see the control panel, but only the host can use it. Anyone else who clicks a button gets a refusal that only they can see.

| Button | What it does |
|---|---|
| Start Co-Working | Asks how many hours the host wishes to work, a whole number from 1 to 12. The bot shows it under the channel's name, as its status, with the time they started in UTC: for example "2 Hours - Started at 14:30 UTC". The bot also posts a timer in the channel's text chat, with the start and end times in each member's own time zone ("started co-working for 2 hours at 8:00 PM", "Until 10:00 PM (in 2 hours)") and a bar of coloured squares that shrinks and turns from green to yellow to red, next to the time left in hours and minutes ("1 h 45 min"). It's redrawn every minute until it shows "Time's up!". The timer's **Add time** button lets the host add hours and minutes (0 to 12 hours, and 0 to 55 minutes in steps of 5), even once the time is up; the timer and the status then show the new end, such as "2 Hours 30 Minutes - Started at 14:30 UTC". Clicking Start Co-Working again starts over with the new hours and time, and replaces the timer. Only the bot can change the status: nobody else in the channel can edit it, the host included. |
| Rename | Opens a popup with the current name filled in, without the 🏠, which the bot adds back. Discord allows only two renames every 10 minutes. After that, the bot tells the host how long to wait. |
| Set limit | Sets how many people can be in the channel: 2, 3, 4 or 5, the host included. The popup starts with the current limit chosen. |
| Lock | Stops anyone new from joining, except the host. People already in the channel can stay. |
| Unlock | Lets anyone who could join before the lock join again. |
| Kick | Disconnects a guest the host chooses. They can rejoin unless the channel is locked. |
| Mute | Server-mutes a guest the host chooses. The mute is lifted when the guest moves to a different voice channel, or the next time they join voice after disconnecting. |
| Unmute | Lifts a mute that the host applied with the panel. Only those guests are listed, so the host can't undo a mute applied by a moderator. |
| Transfer Ownership | Makes a guest the host. The host picks them from a list of the other members in the channel, bots left out. From then on only the new host can use the panel, and the bot says so in the text chat. The old host stays in the channel as a guest, and can create a channel of their own. A locked channel stays locked, but it now lets the new host in instead of the old one. The bot refuses a guest who already hosts another channel that people are in. |
| End Co-Working | Deletes the channel straight away, which disconnects everyone in it. There is no confirmation. |

## Limitations

- The bot keeps mutes in memory only, so a restart forgets them. A guest who is muted when the bot restarts stays server-muted until a moderator unmutes them.
- Discord limits how many channels a bot can create in each server in about a day, to a few thousand. If a server ever reaches it, members who join a trigger channel are told when they can try again.
- The bot also keeps the 2-minute countdowns in memory. If it restarts during a countdown, it keeps that channel, even if the host never names it.
- A member can host only one channel at a time. If they leave their channel while others stay in it, they can't create a new one until it ends, unless they first hand it to a guest with **Transfer Ownership**. If they join a trigger channel meanwhile, the bot tells them so in its text chat.
- Members with the **Administrator** permission can still edit a channel's status, and talk without push-to-talk, because Discord doesn't let a bot stop them.
- The status and the timer only say how long the host plans to work. The bot doesn't remind anyone or end the channel when those hours are up.
- The bot keeps the co-working timers and sessions in memory too. If it restarts, the timers already posted stop moving (the end time on them stays right, and Discord keeps counting down the "in 2 hours"), and the host has to click **Start Co-Working** again before they can add time.
- The host stays the host even after leaving, unless they handed the channel to a guest first. Nobody else can use the controls or claim them.
- If the bot is offline when a channel empties, it deletes the channel when it starts again.

## What the bot stores

The bot keeps a small SQLite database with one row for each channel it created. Each row holds the channel's ID, the server's ID, the host's user ID (the current host, after a transfer), the name the channel was created with (such as "🏠Nikhil's Co-Working Space"), and when the channel started and ended. Rows are kept after their channel ends. The bot does not store messages, mutes, which guests were in a channel, or who hosted it before a transfer.

## Getting started

1. [Configure](docs/Configure.md): create the bot in Discord, invite it to your server, set up the trigger channels and fill in the `.env` file.
2. [Install](docs/Install.md): install the bot on your own computer and run it there.
3. [Deploy](docs/Deploy.md): run the bot as a service on an Ubuntu 20.04.6 LTS server.

## Development

The project uses [uv](https://docs.astral.sh/uv/) and Python 3.14.

```sh
uv sync          # install Python 3.14 if needed, and the dependencies
uv run pytest    # run the tests (they don't connect to Discord)
uv run main.py   # run the bot (needs a .env file)
```

These documents describe the design:

- [Features](docs/Features.md): what the bot does, and the questions still open.
- [Architecture](docs/Architecture.md): the hexagonal design that the code follows.
- [Technology](docs/Technology.md): the libraries and tools used.
