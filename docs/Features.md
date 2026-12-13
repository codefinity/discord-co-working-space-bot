# Features of the BOT

This bot is a copy of the temporary room bot (discord-create-new-channel-bot), whose trigger channel is "Create Your Room". Its trigger channel is "Create Your Workspace". It works the same way, except that a new channel is called "🏠<member>'s Co-Working Space" (see 1a), its "End Room" buttons are called "End Co-Working" (see 1h and Host controls), the naming popup asks for the user limit, from 2 to 5, with 2 as the default, instead of a topic (see 1b and 1e), Set limit also allows only 2 to 5 (feature 4), the host sets the channel's status with a Start Co-Working button (feature 10), the host can hand the channel to a guest (feature 11), and everyone in a channel must use push-to-talk (see 1a).

## 1. Create new voice channel
When a member joins one of the voice channels whose ids are listed in the .env file (the trigger channels, such as "Create Your Workspace"), it should

a. Create a new voice channel in that trigger channel's category, called "🏠<member>'s Co-Working Space" for now, with the member's name in the server (for example "🏠Nikhil's Co-Working Space"). Move the member into it and make them its host.
Every room's name starts with 🏠, so members can tell these rooms from the server's own channels. The bot also puts it in front of the names the host chooses (in e and with Rename), so the host types only the rest, up to 98 characters, and the popups say so. An 🏠 the host types at the start is dropped, so a name never starts with two.
Everyone joins the channel muted but can unmute themselves (the user's request), the host included. Discord does not let a bot turn on someone's own mute, and a member cannot lift a server mute, so the channel denies the Use Voice Activity permission instead: members are heard only while they hold their push-to-talk key. The deny is set on @everyone and on every role and member the category's permissions name, so a category that allows it to someone does not change this. Discord doesn't apply it to members with the Administrator permission.
So that members know how to talk, the bot posts a card in the channel's text chat (see d) saying the channel uses push-to-talk, with a red "How do I set up push-to-talk?" button. Anyone in the channel can click it, and gets a reply only they can see (the user's choice: Discord only lets a bot reply privately to a click, not when someone joins). The reply explains how to set a push-to-talk key in the Discord app, recommends keys that type nothing (a spare mouse side button, Right Ctrl, Right Option on a Mac, Pause) and combinations of modifier keys only (Ctrl + Alt, Control + Option on a Mac, Ctrl + Shift), warns against keys that type or switch something on and off and against combinations with a letter or number (the app in front still gets them, so Ctrl + S would save), and covers phones and web browsers.
b. Set the initial number of guests allowed to 2, the default of the user limit choice in e.
c. Record when the channel started.
d. If a bug report channel is set in the .env file (BUG_REPORT_CHANNEL_ID) and is in the same server, first post "In case you find any bugs in the bots, please report it in the #channel channel." in a card of its own in the new channel's text chat, where #channel is a link to that channel. Next post the push-to-talk card (see a). Then post a message in the new channel's text chat that asks the host to choose the channel's name and user limit, with a "Change name and limit" button. Only the host can use it. (Discord only lets a bot open a popup in reply to a click or a command, not when someone joins a voice channel, so the popup needs this button.) The message shows a countdown of the 2 minutes the host has to do so (see g): a bar of 10 squares and the time left (2:00, 1:55, ...), redrawn every 5 seconds. The bar shrinks as time runs out, and turns from green to yellow (from 1:00) to red (in the last 20 seconds). The message also gives the time at which the channel will be deleted.
e. When the host clicks the button, ask for the channel name and user limit in a popup. The name starts empty and is required. The user limit is a choice of 2, 3, 4 or 5, with 2 chosen by default; it counts everyone in the channel, the host included. When they submit it, rename the channel, set its user limit, delete the message, and post the control panel (see Host controls). Discord labels the popup's button "Submit", and a bot cannot change that label. The popup has no topic: the channel's status is set when the host starts co-working (feature 10).
f. A member can host only one channel at a time. If they already host a channel that still has people in it, the bot creates no channel. It tells them so in the trigger channel's text chat, with a link to their channel, and deletes that message when they leave the trigger channel. They can get a new channel once everyone has left the old one. If their old channel has nobody in it, or no longer exists (for example, it emptied while the bot was offline), the bot closes it and creates the new one.
Discord limits how many channels a bot can create in a server in about a day (a few thousand). If the limit is reached, the bot creates no channel, and tells the member in the trigger channel's text chat when they can try again (the same message as in f, deleted when they leave).
g. If the host has not submitted the popup within 2 minutes of the channel's creation, delete the channel, which disconnects everyone in it, and record its end. Submitting it in time keeps the channel, even if Discord then refuses the rename. The bot remembers which channels are waiting for a name only in memory, so if it restarts during those 2 minutes, it keeps the channel.
h. Next to the "Change name and limit" button (see d), the message has a red "End Co-Working" button. When the host clicks it, delete the channel, which disconnects everyone in it, and record its end. Only the host can use it; anyone else who clicks gets a private refusal. The bot sends no reply when it ends the channel, because its text chat goes with it.

## 2. Delete the voice channel
When everyone leaves the voice channel, the channel should automatically get deleted, and the bot should record when it ended.
If an admin deletes the channel by hand, or the channel empties while the bot is offline, the bot records the end when it notices (see Architecture.md).

## Host controls (features 3 to 11)
Once the host has named the channel (feature 1e), the bot posts a control panel in its text chat with these buttons: Start Co-Working, Rename, Set limit, Lock, Unlock, Kick, Mute, Unmute, Transfer Ownership and End Co-Working. Everyone in the channel can see the panel, but only the host can use it; anyone else who clicks gets a private refusal.
End Co-Working works like the button of the same name in feature 1h: it deletes the channel, which disconnects everyone in it, and records its end, with no reply.

## 3. Rename the channel
The host can rename the channel
Rename opens a popup with the current name filled in, without the 🏠, which the bot adds back. Discord allows a channel to be renamed only twice every 10 minutes; past that, the bot tells the host how long to wait.

## 4. Set Number of users
The host can set the number of guests allowed in the channel
Set limit opens a popup with a choice of 2, 3, 4 or 5, the same as the naming popup (feature 1e), with the channel's current limit chosen. The limit counts everyone in the channel, the host included. If the current limit is something else, for example because an admin changed it in Discord, nothing is chosen and the host picks one.

## 5. Kick users
The host can kick guests
Kick shows the host a list of the other members in the channel, and disconnects the one they choose. A kicked guest can join again unless the channel is locked.

## 6. Lock channnel
The host can lock channel
After Lock, nobody new can join except the host; members already in the channel stay.

## 7. Unlock channel
The host can unlock channel
After Unlock, anyone who could join before the lock can join again.

## 8. Mute guest
The host can mute guest
Mute shows the guests who are not muted, and server-mutes the one the host chooses. The mute is lifted as soon as the guest is in voice outside this channel. A guest who disconnects is unmuted the next time they join a voice channel; if the bot restarts in between, a moderator has to unmute them. Muted guests are not recorded in the database.

## 9. UnMute guest
The host can UnMute guest
Unmute lists only the guests the host muted with the panel in this channel since the bot last started, so a guest muted by a moderator is not offered and the host cannot undo a moderator's mute.

## 10. Start co-working
The host can say how long they will work
Start Co-Working opens a popup that asks "How many hours do you wish to work?", a whole number from 1 to 12. The bot then sets the channel's status, which Discord shows under the channel's name, to "<x> Hours - Started at <time in UTC>", such as "2 Hours - Started at 14:30 UTC" ("1 Hour" for one hour). Clicking it again replaces the status with the new hours and time. Discord voice channels have no topic, so the status takes its place.
The status shows one time zone, UTC, because everyone sees the same status, and Discord does not tell a bot anyone's time zone. So the bot also posts a message in the channel's text chat, such as "@Nikhil started co-working for 2 hours at 8:00 PM.", with a timer below it that starts "Until 10:00 PM (in 2 hours)". The times in it are Discord timestamps, which Discord shows in each member's own time zone and format, and the last one counts down by itself. The host is named but not pinged.
The message also shows a visual countdown of the hours (the user's request), like the naming countdown (see 1d): a bar of 10 squares, green, then yellow from half the time left, then red in the last fifth, next to the time left in hours and minutes ("1 h 45 min", "2 h 0 min", "0 h 5 min"). It is redrawn every minute, on whole minutes before the end, because Discord limits how often a bot can edit a message. When the time is up it shows an empty bar and "Time's up!", and stops; nothing else happens (see Open questions). Clicking Start Co-Working again deletes the previous message and posts a new one with its own countdown. The bot keeps the countdowns in memory, so after a restart the messages already posted stop being redrawn.
The timer has an "Add time" button (the user's request), which only the host can use. It opens a popup with two choices, "Hours to add" (0 to 12, 0 to start with) and "Minutes to add" (0 to 55 in steps of 5, 30 to start with), which are added together; at least 1 minute must be added. The timer then shows the new end and counts down to it, in the same message, and the status shows the whole session, such as "2 Hours 30 Minutes - Started at 14:30 UTC". The host can add time again, also once the time is up: the added time then counts from the moment they add it. The bot keeps each channel's session in memory, like muted guests; after a restart it has forgotten it, and the host has to click Start Co-Working again before adding time.
Only the bot can set the status. Each new channel denies the Set Voice Channel Status permission to everyone else, the host included, whatever its category allows. Discord doesn't apply this to members with the Administrator permission.

## 11. Transfer ownership
The host can hand the channel to a guest
Transfer Ownership shows the host a list of the other members in the channel, except bots, and makes the one they choose the host. From then on only the new host can use the panel. The old host becomes a guest: they can stay in the channel, and they can create a channel of their own. The bot edits the panel to name the new host, and posts a message in the text chat that pings them.
- A member can host only one channel at a time, so the bot refuses a guest who hosts another channel that people are still in. If their other channel is empty or gone, the bot closes it and goes ahead.
- A bot cannot be the host, because it cannot use the panel.
- If the channel is locked, it stays locked, but it now lets the new host join and no longer the old one, as if the new host had locked it. Members already in the channel stay. If Discord refuses the change for now (it limits how often a channel can be edited), nothing is transferred and the host is told when to try again.
- If the host muted the new host with the panel, the bot lifts that mute, because the new host cannot unmute themselves. A mute applied by a moderator stays.
- The name, user limit and status stay as they are. The database records the new host in the channel's row, and does not keep who hosted it before.

## Open questions
- When the hours the host gave are up, should the bot do anything, such as remind them or end the channel? For now it does nothing.
- If the host leaves without handing the channel over (feature 11) while guests stay, nobody can control the channel, and the host cannot create a new channel until that one ends. Should control pass to another member by itself, or should a member be able to claim it?

