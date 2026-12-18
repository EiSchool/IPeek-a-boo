"""Webex Teams reports: post a Ghost Trail summary (and its map) to a Webex space.

Settings come from environment variables, never from the code:
  WEBEX_TOKEN    a personal access token or bot token from developer.webex.com
  WEBEX_ROOM_ID  the ID of the space to post in

API: POST https://webexapis.com/v1/messages  (Bearer token, JSON or multipart
when a file is attached). Webex accepts one attached file per message.
"""

import os

import requests

MESSAGES_URL = "https://webexapis.com/v1/messages"
TIMEOUT = 15


class WebexFailed(Exception):
    """Raised when Webex rejects or never receives the message."""


def settings(env=None):
    """Return (token, room_id) from the environment, or None if either is missing."""
    env = os.environ if env is None else env
    token, room = env.get("WEBEX_TOKEN"), env.get("WEBEX_ROOM_ID")
    return (token, room) if token and room else None


def trail_report(target, summary):
    """Markdown summary of a Ghost Trail for the Webex space."""
    countries = ", ".join(summary["countries"]) or "n/a"
    networks = ", ".join(f"{asn} ({isp})" for asn, isp in summary["networks"]) or "n/a"
    lines = [f"**IPeek-a-Boo Ghost Trail to {target}**",
             f"- {summary['hops']} hops, {summary['answered']} answered, "
             f"{summary['located']} located on the map",
             f"- Claimed trail length: {summary['trail_km']:,} km across "
             f"{len(summary['countries'])} countries: {countries}",
             f"- Networks: {networks} - {summary['handoffs']} hand-offs"]
    if summary["impossible"]:
        lines.append(f"- **Speed-of-light check: {summary['impossible']} map lie(s)**, "
                     f"starting at hop {summary['first_lie']}. Those routers answered too "
                     "fast to be where the database says.")
    else:
        lines.append("- Speed-of-light check: every location is physically possible.")
    lines.append("The full Haunted Map is attached.")
    return "\n".join(lines)


def send(token, room_id, markdown, file_path=None, post=None):
    """Post `markdown` (plus an optional file) to the space. Returns the message ID."""
    post = post or requests.post
    headers = {"Authorization": f"Bearer {token}"}
    try:
        if file_path:
            with open(file_path, "rb") as f:
                resp = post(MESSAGES_URL, headers=headers, timeout=TIMEOUT,
                            data={"roomId": room_id, "markdown": markdown},
                            files={"files": (os.path.basename(file_path), f, "text/html")})
        else:
            resp = post(MESSAGES_URL, headers=headers, timeout=TIMEOUT,
                        json={"roomId": room_id, "markdown": markdown})
    except requests.exceptions.RequestException as err:
        raise WebexFailed(f"Could not reach Webex: {err.__class__.__name__}") from err
    if resp.status_code == 401:
        raise WebexFailed("Webex says the token is invalid or expired (they last 12 hours)")
    if resp.status_code not in (200, 201):
        raise WebexFailed(f"Webex returned HTTP {resp.status_code}")
    return resp.json().get("id")
