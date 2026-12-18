"""Everything the user sees: banner, menu, Kanban board, tables, prompts and messages.

Uses the `rich` library. Keeping all output here means the look of the app can
change without touching the Trello, Webex or backlog code.
"""

from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table

from peekaboard import backlog

console = Console()

# --- palette (the team's Halloween theme from earlier sprints) ---------------
PUMPKIN = "#ff7518"   # borders, titles, menu numbers
WITCH = "#b07cff"     # headers, info messages
SLIME = "#7fff00"     # values and success messages
BONE = "#f5f0e1"      # normal text
BLOOD = "#ff2e2e"     # errors, blocked and overdue

STATUS_COLORS = {"Backlog": "grey62", "To Do": WITCH, "In Progress": PUMPKIN,
                 "Review": "#4fc3f7", "Done": SLIME, "Other": "grey62"}

MENU = [
    ("1", "Sprint board (Kanban)", "who is doing what"),
    ("2", "Product backlog", "what comes next"),
    ("3", "Sprint progress and workload", "how far along are we"),
    ("4", "Daily stand-up reminder", "preview, then post to Webex"),
    ("5", "Task updates since the last check", "preview, then post to Webex"),
    ("6", "Sprint summary", "preview, then post to Webex"),
    ("7", "Run the bot", "stand-up every weekday + updates"),
    ("8", "Find my Webex room ID", "for WEBEX_ROOM_ID"),
    ("0", "Exit", "see you at stand-up"),
]


def banner(source):
    console.print(Panel.fit(
        f"[bold {PUMPKIN}]Peek-a-Board[/] [{BONE}]v3.0[/]  "
        f"[{WITCH}]Agile Backlog & Stand-up Bot[/]\n"
        f"[{BONE}]Team We Don't Byte - reads the backlog from Trello, "
        f"reminds the team on Webex[/]\n[grey62]Board source: {escape(source)}[/]",
        border_style=PUMPKIN))


def menu():
    for key, text, hint in MENU:
        console.print(f"  [bold {PUMPKIN}]{key}[/]  [{BONE}]{text}[/]  [italic grey62]({hint})[/]")
    return Prompt.ask(f"\n[bold {PUMPKIN}]Choose an option[/]",
                      choices=[k for k, _, _ in MENU], show_choices=False)


def ask(question, default=False):
    return Confirm.ask(f"[{PUMPKIN}]{question}[/]", default=default)


def ask_text(question, default=None):
    return Prompt.ask(f"[{PUMPKIN}]{question}[/]", default=default)


def status(text):
    return console.status(f"[{WITCH}]{text}[/]", spinner="dots")


def info(text):
    console.print(f"[{WITCH}]{escape(text)}[/]")


def success(text):
    console.print(f"[bold {SLIME}]{escape(text)}[/]")


def error(text):
    console.print(f"[bold {BLOOD}]Eek![/] [{BONE}]{escape(text)}[/]")


def _card_line(card):
    parts = [escape(card["title"])]
    if card["points"]:
        parts.append(f"[{SLIME}]{card['points']} pts[/]")
    if card["owners"]:
        parts.append(f"[{WITCH}]{escape(', '.join(card['owners']))}[/]")
    flags = []
    if card["blocked"]:
        flags.append(f"[bold {BLOOD}]BLOCKED[/]")
    if card["overdue"]:
        flags.append(f"[bold {BLOOD}]OVERDUE[/]")
    if card["due_today"]:
        flags.append(f"[{PUMPKIN}]due today[/]")
    if card["stale"]:
        flags.append("[grey62]no activity[/]")
    return " - ".join(parts) + ("  " + " ".join(flags) if flags else "")


def board(board_info, cards):
    """The sprint as a Kanban table: one column per status."""
    groups = backlog.by_status(cards)
    columns = [s for s in ("To Do", "In Progress", "Review", "Done") if s in groups]
    table = Table(title=f"[bold {PUMPKIN}]{escape(board_info['name'])}[/] - sprint board",
                  border_style=PUMPKIN, show_lines=True, expand=True)
    for name in columns:
        pts = sum(c["points"] for c in groups[name])
        table.add_column(f"[bold {STATUS_COLORS[name]}]{name}[/] ({len(groups[name])}, {pts} pts)",
                         ratio=1)
    rows = max((len(groups[name]) for name in columns), default=0)
    for i in range(rows):
        table.add_row(*[_card_line(groups[name][i]) if i < len(groups[name]) else ""
                        for name in columns])
    console.print(table)


def product_backlog(items):
    table = Table(title=f"[bold {PUMPKIN}]Product backlog[/] (biggest stories first)",
                  border_style=PUMPKIN)
    table.add_column("#", style=PUMPKIN, justify="right")
    table.add_column("Story", style=BONE)
    table.add_column("Points", style=SLIME, justify="right")
    for i, card in enumerate(items, 1):
        table.add_row(str(i), escape(card["title"]), str(card["points"] or "-"))
    if not items:
        table.add_row("-", "The product backlog is empty", "-")
    console.print(table)


def progress(stats, people, found):
    done, total = stats["points_done"], stats["points"]
    width = 30
    filled = round(width * done / total) if total else 0
    console.print(Panel.fit(
        f"[{BONE}]Story points done:[/] [bold {SLIME}]{done}/{total}[/] ({stats['percent']}%)\n"
        f"[{SLIME}]{'#' * filled}[/][grey37]{'-' * (width - filled)}[/]\n"
        f"[{BONE}]Cards done:[/] {stats['cards_done']}/{stats['cards']}   "
        f"[{BONE}]Backlog:[/] {stats['backlog_cards']} stories, {stats['backlog_points']} pts",
        title=f"[bold {PUMPKIN}]Sprint progress[/]", border_style=PUMPKIN))
    table = Table(title=f"[bold {PUMPKIN}]Workload[/]", border_style=PUMPKIN)
    table.add_column("Member", style=WITCH)
    table.add_column("Open cards", justify="right")
    table.add_column("Points left", justify="right", style=PUMPKIN)
    table.add_column("Points done", justify="right", style=SLIME)
    table.add_column("Working on", style=BONE)
    for row in people:
        table.add_row(escape(row["name"]), str(row["open"]), str(row["open_points"]),
                      str(row["done_points"]), escape("; ".join(row["in_progress"]) or "-"))
    console.print(table)
    labels = {"blocked": "Blocked", "overdue": "Overdue", "due_today": "Due today",
              "stale": "No activity for 2+ days"}
    for key, label in labels.items():
        for card in found[key]:
            owner = ", ".join(card["owners"]) or "unassigned"
            color = BLOOD if key in ("blocked", "overdue") else PUMPKIN
            console.print(f"  [bold {color}]{label}:[/] [{BONE}]{escape(card['title'])}[/] "
                          f"[grey62]({escape(owner)})[/]")


def message(title, markdown):
    """Show a Webex message before it is sent."""
    console.print(Panel(escape(markdown), title=f"[bold {PUMPKIN}]{escape(title)}[/]",
                        border_style=WITCH))


def rooms(found):
    table = Table(title=f"[bold {PUMPKIN}]Your Webex spaces[/]", border_style=PUMPKIN)
    table.add_column("Space", style=WITCH)
    table.add_column("Room ID (use as WEBEX_ROOM_ID)", style=BONE, overflow="fold")
    for title, room_id in found:
        table.add_row(escape(title), room_id)
    console.print(table)
