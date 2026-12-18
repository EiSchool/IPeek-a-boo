"""Backlog logic: turn a board snapshot into Scrum facts. No network, no printing.

Conventions the team uses on the Trello board (all optional):
  * Story points in the card name:  "Ghost Trail hop mapper (8)"  or  "[8]"
  * Owner: the card's Trello members, or a label that starts with "@" ("@Eissa")
  * A red label named "Blocked" marks a blocked card
  * List names decide the status (see STATUS_WORDS), e.g. "Sprint Backlog", "Doing"
"""

import re
from datetime import datetime, timedelta, timezone

STATUSES = ["Backlog", "To Do", "In Progress", "Review", "Done"]

# A list belongs to the first status whose words appear in its name.
STATUS_WORDS = [
    ("Done", ("done", "complete", "finished", "shipped")),
    ("Review", ("review", "testing", "qa", "verify")),
    ("In Progress", ("progress", "doing", "working", "wip")),
    ("To Do", ("to do", "todo", "sprint", "ready", "next")),
    ("Backlog", ("backlog", "icebox", "ideas", "later")),
]

POINTS = re.compile(r"[\(\[]\s*(\d{1,3})\s*(?:pts?|points?)?\s*[\)\]]", re.IGNORECASE)
STALE_DAYS = 2


def status_of(list_name):
    """Map a Trello list name to one of STATUSES ("Other" if nothing matches)."""
    name = (list_name or "").lower()
    for status, words in STATUS_WORDS:
        if any(word in name for word in words):
            return status
    return "Other"


def story_points(card_name):
    """Points written in the card name, e.g. 'Login page (5)' -> 5. 0 if none."""
    match = POINTS.search(card_name or "")
    return int(match.group(1)) if match else 0


def clean_title(card_name):
    """The card name without its story points."""
    return POINTS.sub("", card_name or "").strip(" -")


def owners(card):
    """Who owns a card: its Trello members, else its '@Name' labels."""
    if card.get("members"):
        return list(card["members"])
    return [lbl[1:].strip() for lbl in card.get("labels", []) if lbl.startswith("@")]


def is_blocked(card):
    return any(lbl.lower() == "blocked" for lbl in card.get("labels", []))


def parse_time(value):
    """Trello's ISO 8601 time ('2026-12-18T09:00:00.000Z') -> aware datetime, or None."""
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def enrich(snapshot, now=None):
    """Return the cards with status, points, owners and risk flags added."""
    now = now or datetime.now(timezone.utc)
    list_names = {lst["id"]: lst["name"] for lst in snapshot["lists"]}
    cards = []
    for card in snapshot["cards"]:
        status = status_of(list_names.get(card["list_id"], ""))
        due = parse_time(card.get("due"))
        active = parse_time(card.get("last_activity"))
        open_card = status != "Done" and not card.get("due_complete")
        cards.append(dict(
            card,
            list=list_names.get(card["list_id"], "?"),
            status=status,
            title=clean_title(card["name"]),
            points=story_points(card["name"]),
            owners=owners(card),
            blocked=is_blocked(card),
            overdue=bool(due and open_card and due < now),
            due_today=bool(due and open_card and due.date() == now.date() and due >= now),
            stale=bool(status == "In Progress" and active
                       and now - active > timedelta(days=STALE_DAYS)),
        ))
    return cards


def by_status(cards):
    """{status: [cards]} in board order, including empty statuses."""
    groups = {status: [] for status in STATUSES}
    for card in cards:
        groups.setdefault(card["status"], []).append(card)
    return groups


def sprint_progress(cards):
    """Story points and card counts for the sprint (everything not in Backlog)."""
    sprint = [c for c in cards if c["status"] not in ("Backlog", "Other")]
    total = sum(c["points"] for c in sprint)
    done = sum(c["points"] for c in sprint if c["status"] == "Done")
    return {
        "cards": len(sprint),
        "cards_done": sum(1 for c in sprint if c["status"] == "Done"),
        "points": total,
        "points_done": done,
        "percent": round(100 * done / total) if total else 0,
        "backlog_cards": sum(1 for c in cards if c["status"] == "Backlog"),
        "backlog_points": sum(c["points"] for c in cards if c["status"] == "Backlog"),
    }


def workload(cards):
    """Per person: open cards and points, in progress, done. Unassigned work included."""
    people = {}
    for card in cards:
        if card["status"] in ("Backlog", "Other"):
            continue
        for name in card["owners"] or ["Unassigned"]:
            row = people.setdefault(name, {"name": name, "open": 0, "open_points": 0,
                                           "in_progress": [], "done_points": 0})
            if card["status"] == "Done":
                row["done_points"] += card["points"]
            else:
                row["open"] += 1
                row["open_points"] += card["points"]
                if card["status"] in ("In Progress", "Review"):
                    row["in_progress"].append(card["title"])
    return sorted(people.values(), key=lambda r: (r["name"] == "Unassigned", r["name"].lower()))


def risks(cards):
    """Cards the Scrum Leader should talk about: blocked, overdue, due today, stale."""
    return {
        "blocked": [c for c in cards if c["blocked"] and c["status"] != "Done"],
        "overdue": [c for c in cards if c["overdue"]],
        "due_today": [c for c in cards if c["due_today"]],
        "stale": [c for c in cards if c["stale"]],
    }


def product_backlog(cards):
    """Backlog cards, biggest stories first (what to pull into the next sprint)."""
    items = [c for c in cards if c["status"] == "Backlog"]
    return sorted(items, key=lambda c: (-c["points"], c["title"].lower()))
