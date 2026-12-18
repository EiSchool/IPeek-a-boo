"""Peek-a-Board: the Agile backlog and stand-up bot of Team We Don't Byte.

Modules (each has one job):
  trello     Trello REST API over HTTPS -> standard Python dicts
  backlog    pure logic: story points, statuses, sprint progress, workload, risks
  updates    Trello actions -> "what changed since the last check"
  messages   Webex markdown for the stand-up reminder, task updates and summary
  webex      Webex Teams Messages API (POST /v1/messages)
  schedule   when the next stand-up reminder is due
  state      remembers when the bot last checked the board
  seed       creates a ready-made sprint board in Trello for a new team
  display    everything the user sees in the terminal (rich)
"""

__version__ = "3.0.0"
