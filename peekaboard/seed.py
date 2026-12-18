"""Create a ready-made Scrum board in Trello with the team's Sprint 4 backlog.

    python app.py --seed-board

Prints the new board's ID; put it in TRELLO_BOARD_ID. Owners are "@Name" labels,
so the board works even before every teammate has a Trello account.
"""

from datetime import datetime, timedelta, timezone

LISTS = ["Product Backlog", "Sprint Backlog", "In Progress", "Review", "Done"]

LABELS = {"@Eissa": "orange", "@Kristofer": "purple", "@Jethro": "green", "@Cole": "yellow",
          "Blocked": "red"}

# (list, card name with story points, owner, due in days or None, extra labels)
CARDS = [
    ("Done", "Read the board from the Trello REST API (5)", "@Kristofer", -3, ()),
    ("Done", "Post messages to the Webex space (3)", "@Kristofer", -2, ()),
    ("Done", "Story points, status and workload logic (5)", "@Eissa", -2, ()),
    ("Done", "Kanban board view in the terminal (3)", "@Jethro", -1, ()),
    ("Review", "Daily stand-up reminder message (5)", "@Eissa", 0, ()),
    ("Review", "Unit tests with saved Trello responses (5)", "@Cole", 1, ()),
    ("In Progress", "Task updates since the last check (5)", "@Eissa", 1, ()),
    ("In Progress", "Jenkins pipeline posts build results to Webex (3)", "@Cole", 2, ()),
    ("In Progress", "Sprint progress and workload screen (3)", "@Jethro", -1, ()),
    ("Sprint Backlog", "Scheduler: post the stand-up every weekday at 9:00 (3)", "@Eissa", 3, ()),
    ("Sprint Backlog", "Create a demo board from the app (2)", "@Kristofer", 3, ("Blocked",)),
    ("Sprint Backlog", "README, documentation and video (3)", "@Jethro", 4, ()),
    ("Product Backlog", "Webex bot that answers 'status' in the space (8)", None, None, ()),
    ("Product Backlog", "Burndown chart image attached to the summary (5)", None, None, ()),
    ("Product Backlog", "Jira support next to Trello (8)", None, None, ()),
    ("Product Backlog", "Mention each owner with @ in Webex (2)", None, None, ()),
]


def seed(client, name="Peek-a-Board Sprint 4", now=None):
    """Create the board, lists, labels and cards. Returns the new board dict."""
    now = now or datetime.now(timezone.utc)
    board = client.create_board(name)
    list_ids = {lst: client.create_list(board["id"], lst)["id"] for lst in LISTS}
    label_ids = {lbl: client.create_label(board["id"], lbl, color) for lbl, color in LABELS.items()}
    for list_name, card_name, owner, due_days, extra in CARDS:
        due = None
        if due_days is not None:
            due = (now + timedelta(days=due_days)).replace(hour=9, minute=0, second=0,
                                                           microsecond=0).isoformat()
        labels = [label_ids[owner]] if owner else []
        labels += [label_ids[lbl] for lbl in extra]
        client.create_card(list_ids[list_name], card_name, due=due, label_ids=labels)
    return board
