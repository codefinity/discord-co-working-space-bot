"""Commands: driving ports for the use cases that change something.

A command changes Discord, the database or the muted guests, and returns at
most what the caller needs to reply: CreateChannel returns the new channel's
ID, SetNameAndLimit and RenameChannel the name they set, and StartCoworking
the status it set and the session's start and end times.
"""
