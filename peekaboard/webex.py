"""Webex Teams: post the bot's messages to the team's space.

Settings come from environment variables, never from the code:
  WEBEX_TOKEN    a personal access token or bot token from developer.webex.com
  WEBEX_ROOM_ID  the ID of the space to post in (see rooms() to find it)

API: POST https://webexapis.com/v1/messages  (Bearer token, JSON body)
     GET  https://webexapis.com/v1/rooms     (lists the spaces the token can see)
"""

import os

import requests

API = "https://webexapis.com/v1"
MESSAGES_URL = API + "/messages"
ROOMS_URL = API + "/rooms"
TIMEOUT = 15


class WebexFailed(Exception):
    """Raised when Webex rejects or never receives the message."""


def settings(env=None):
    """Return (token, room_id) from the environment, or None if either is missing."""
    env = os.environ if env is None else env
    token, room = env.get("WEBEX_TOKEN"), env.get("WEBEX_ROOM_ID")
    return (token, room) if token and room else None


def _check(resp):
    if resp.status_code == 401:
        raise WebexFailed("Webex says the token is invalid or expired (they last 12 hours)")
    if resp.status_code == 404:
        raise WebexFailed("Webex cannot find that space: check WEBEX_ROOM_ID and that "
                          "your account is a member of the space")
    if resp.status_code not in (200, 201):
        raise WebexFailed(f"Webex returned HTTP {resp.status_code}")
    return resp.json()


def send(token, room_id, markdown, post=None):
    """Post `markdown` to the space. Returns the new message's ID."""
    post = post or requests.post
    try:
        resp = post(MESSAGES_URL, headers={"Authorization": f"Bearer {token}"},
                    json={"roomId": room_id, "markdown": markdown}, timeout=TIMEOUT)
    except requests.exceptions.RequestException as err:
        raise WebexFailed(f"Could not reach Webex: {err.__class__.__name__}") from err
    return _check(resp).get("id")


def rooms(token, get=None):
    """[(title, id)] of the spaces the token can post in - to find WEBEX_ROOM_ID."""
    get = get or requests.get
    try:
        resp = get(ROOMS_URL, headers={"Authorization": f"Bearer {token}"},
                   params={"max": 100, "sortBy": "lastactivity"}, timeout=TIMEOUT)
    except requests.exceptions.RequestException as err:
        raise WebexFailed(f"Could not reach Webex: {err.__class__.__name__}") from err
    return [(item.get("title", ""), item.get("id", "")) for item in _check(resp).get("items", [])]
