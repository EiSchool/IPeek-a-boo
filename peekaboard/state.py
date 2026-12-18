"""Remember when the bot last checked each board, so updates are never posted twice."""

import json
import os
from datetime import datetime, timedelta, timezone

STATE_FILE = os.path.join("exports", "peekaboard_state.json")
FIRST_LOOK_BACK = timedelta(hours=24)


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def last_check(board_id, path=STATE_FILE, now=None):
    """ISO time of the last check, or 24 hours ago for a board never checked."""
    saved = _load(path).get(board_id)
    if saved:
        return saved
    now = now or datetime.now(timezone.utc)
    return (now - FIRST_LOOK_BACK).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def save_check(board_id, when, path=STATE_FILE):
    """Store `when` (ISO text) as the last check for `board_id`."""
    data = _load(path)
    data[board_id] = when
    folder = os.path.dirname(path)
    if folder:
        os.makedirs(folder, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def newest(actions, fallback):
    """The time of the newest action, so the next check starts right after it."""
    dates = [a["date"] for a in actions if a.get("date")]
    return max(dates) if dates else fallback
