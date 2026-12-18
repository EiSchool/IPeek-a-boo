"""Webex markdown for the three kinds of post the bot makes."""

from peekaboard import backlog, updates

MAX_ITEMS = 8


def _names(cards):
    return ", ".join(f"**{c['title']}**" for c in cards[:MAX_ITEMS]) + (
        f" and {len(cards) - MAX_ITEMS} more" if len(cards) > MAX_ITEMS else "")


def _owner(card):
    return ", ".join(card["owners"]) or "unassigned"


def standup(board, cards, now):
    """The daily stand-up reminder, with each person's open work and today's risks."""
    progress = backlog.sprint_progress(cards)
    lines = [f"**Daily stand-up - {now:%A, %B %d}** ({board['name']})",
             "Good morning, team! Stand-up starts now. Please answer in this space:",
             "1. What did I finish yesterday?",
             "2. What will I work on today?",
             "3. Is anything blocking me?",
             "",
             f"**Sprint progress:** {progress['points_done']}/{progress['points']} story points "
             f"done ({progress['percent']}%), {progress['cards_done']}/{progress['cards']} cards."]
    people = backlog.workload(cards)
    if people:
        lines.append("")
        lines.append("**Who is working on what:**")
        for row in people:
            doing = "; ".join(row["in_progress"]) or "nothing in progress yet"
            lines.append(f"- {row['name']}: {doing} ({row['open']} open, "
                         f"{row['open_points']} pts left)")
    found = backlog.risks(cards)
    if any(found.values()):
        lines.append("")
        lines.append("**Needs attention:**")
        for card in found["blocked"]:
            lines.append(f"- BLOCKED: {card['title']} ({_owner(card)})")
        for card in found["overdue"]:
            lines.append(f"- OVERDUE: {card['title']} ({_owner(card)})")
        for card in found["due_today"]:
            lines.append(f"- Due today: {card['title']} ({_owner(card)})")
        for card in found["stale"]:
            lines.append(f"- No activity for {backlog.STALE_DAYS}+ days: {card['title']} "
                         f"({_owner(card)})")
    if board.get("url"):
        lines.append("")
        lines.append(f"Board: {board['url']}")
    return "\n".join(lines)


def task_updates(board, actions, cards):
    """What changed on the board since the last check, or None if nothing did."""
    lines = updates.changes(actions)
    if not lines:
        return None
    progress = backlog.sprint_progress(cards)
    shown = lines[-MAX_ITEMS * 2:]
    out = [f"**Task updates - {board['name']}**"]
    if len(lines) > len(shown):
        out.append(f"({len(lines) - len(shown)} older changes not shown)")
    out += [f"- {line}" for line in shown]
    out.append(f"Sprint now at {progress['points_done']}/{progress['points']} points "
               f"({progress['percent']}%).")
    return "\n".join(out)


def sprint_summary(board, cards):
    """A short end-of-day summary for the Scrum Leader and Recorder."""
    progress = backlog.sprint_progress(cards)
    groups = backlog.by_status(cards)
    lines = [f"**Sprint summary - {board['name']}**",
             f"- Done: {progress['points_done']}/{progress['points']} points "
             f"({progress['percent']}%)"]
    for status in ("To Do", "In Progress", "Review", "Done"):
        lines.append(f"- {status}: {len(groups.get(status, []))} cards")
    lines.append(f"- Product backlog: {progress['backlog_cards']} stories, "
                 f"{progress['backlog_points']} points")
    blocked = backlog.risks(cards)["blocked"]
    if blocked:
        lines.append(f"- Blocked: {_names(blocked)}")
    return "\n".join(lines)
