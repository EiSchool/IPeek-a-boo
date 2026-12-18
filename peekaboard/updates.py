"""Task updates: turn Trello actions into short, readable change lines."""

from peekaboard.backlog import clean_title, status_of


def describe(action):
    """One action -> one sentence, or None if it is not worth posting."""
    who, card = action["who"], clean_title(action["card"])
    kind = action["type"]
    if kind == "moveCard":
        after = action["list_after"] or "?"
        if status_of(after) == "Done":
            return f"{who} finished **{card}** (moved to {after})"
        return f"{who} moved **{card}** from {action['list_before']} to {after}"
    if kind == "createCard":
        return f"{who} added **{card}** to {action['list'] or 'the board'}"
    if kind == "commentCard":
        text = " ".join(action["text"].split())
        if len(text) > 120:
            text = text[:117] + "..."
        return f"{who} commented on **{card}**: \"{text}\""
    if kind == "archiveCard":
        return f"{who} archived **{card}**"
    return None


def changes(actions):
    """Oldest first, skipping actions we don't describe."""
    ordered = sorted(actions, key=lambda a: a["date"])
    lines = [describe(a) for a in ordered]
    return [line for line in lines if line]


def finished(actions):
    """Card names moved into a Done list."""
    return [clean_title(a["card"]) for a in actions
            if a["type"] == "moveCard" and status_of(a["list_after"]) == "Done"]
