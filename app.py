"""Peek-a-Board v3.0 - Agile Backlog & Stand-up Bot.
DEVASC final project (IT26210), topic 7: Agile Team Backlog & Communication Bot.
Team We Don't Byte: Tinio, Carpio, Cabuhat, Vidal.

Helps the Scrum Leader and the Recorder run the sprint: reads the team's backlog
from the Trello REST API over HTTPS, shows the sprint board, progress, workload
and risks, and posts daily stand-up reminders, task updates and sprint summaries
to the team's Webex Teams space.

Run:   python app.py                 the menu
       python app.py --standup       post today's stand-up reminder, then exit
       python app.py --updates       post the changes since the last check, then exit
       python app.py --summary       post the sprint summary, then exit
       python app.py --watch         run the bot: stand-up every weekday 09:00 + updates
       python app.py --demo          use the saved demo board (no Trello account needed)
       python app.py --seed-board    create a ready-made sprint board in Trello
       python app.py --rooms         list your Webex spaces and their room IDs
Extra: --yes (post without asking), --no-post (preview only), --at 09:00, --every 30
Tests: python -m unittest

Settings (environment variables): TRELLO_KEY, TRELLO_TOKEN, TRELLO_BOARD_ID,
WEBEX_TOKEN, WEBEX_ROOM_ID. See README.md.
"""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

from peekaboard import (backlog, display, messages, schedule, seed, state, trello,
                        webex)

DEMO_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "peekaboard",
                         "samples", "demo_board.json")


# --- where the board comes from ---------------------------------------------
class LiveSource:
    """The team's real board, read from Trello."""

    demo = False

    def __init__(self, client, board_id):
        self.client, self.board_id = client, board_id
        self.name = f"Trello board {board_id}"

    def now(self):
        return datetime.now(timezone.utc)

    def snapshot(self, since=None):
        return self.client.snapshot(self.board_id, since)


class DemoSource:
    """A saved board (real Trello JSON), so the app works offline and in the pipeline."""

    demo = True

    def __init__(self, path=DEMO_FILE):
        with open(path, encoding="utf-8") as f:
            self.data = json.load(f)
        self.name = "saved demo board (offline)"

    def now(self):
        return backlog.parse_time(self.data["now"])

    def snapshot(self, since=None):
        d = self.data
        actions = [trello.to_action(a) for a in d["actions"]]
        if since:
            actions = [a for a in actions if a["date"] > since]
        return {"board": trello.to_board(d["board"]),
                "lists": [trello.to_list(x) for x in d["lists"]],
                "cards": [trello.to_card(x) for x in d["cards"]], "actions": actions}


def make_source(demo=False, env=None):
    """The demo board, or the Trello board from the environment (None if not set up)."""
    if demo:
        return DemoSource()
    config = trello.settings(env)
    if config is None:
        return None
    key, token, board_id = config
    return LiveSource(trello.Client(key, token), board_id)


def load(source, since=None):
    """Read the board once. Returns (board, enriched cards, actions) or None on error."""
    with display.status("Reading the board from Trello..."):
        try:
            snap = source.snapshot(since)
        except trello.TrelloFailed as err:
            display.error(str(err))
            return None
    return snap["board"], backlog.enrich(snap, source.now()), snap["actions"]


# --- posting to Webex --------------------------------------------------------
def post(markdown, mode="ask", env=None, sender=None):
    """Send `markdown` to Webex. mode: 'ask', 'yes' (no question) or 'no' (preview only).
    Returns True if it was posted."""
    if mode == "no":
        return False
    config = webex.settings(env)
    if config is None:
        display.info("Webex is not set up (WEBEX_TOKEN and WEBEX_ROOM_ID) - preview only.")
        return False
    if mode == "ask" and not display.ask("Post this to your Webex space?", default=True):
        return False
    try:
        (sender or webex.send)(*config, markdown)
    except webex.WebexFailed as err:
        display.error(str(err))
        return False
    display.success("Posted to Webex.")
    return True


# --- menu actions ------------------------------------------------------------
def show_board(source):
    data = load(source)
    if data:
        display.board(data[0], data[1])
    return data


def show_backlog(source):
    data = load(source)
    if data:
        display.product_backlog(backlog.product_backlog(data[1]))
    return data


def show_progress(source):
    data = load(source)
    if data:
        cards = data[1]
        display.progress(backlog.sprint_progress(cards), backlog.workload(cards),
                         backlog.risks(cards))
    return data


def standup(source, mode="ask", env=None, sender=None):
    """Build (and optionally post) today's stand-up reminder. Returns the message."""
    data = load(source)
    if not data:
        return None
    board, cards, _ = data
    text = messages.standup(board, cards, source.now().astimezone())
    display.message("Daily stand-up reminder", text)
    post(text, mode, env, sender)
    return text


def task_updates(source, mode="ask", env=None, sender=None, state_file=state.STATE_FILE):
    """Post what changed since the last check. Returns the message, or None if nothing did."""
    board_key = getattr(source, "board_id", "demo")
    since = state.last_check(board_key, state_file, source.now())
    data = load(source, since)
    if not data:
        return None
    board, cards, actions = data
    text = messages.task_updates(board, actions, cards)
    if text is None:
        display.info("No changes on the board since the last check.")
        return None
    display.message("Task updates", text)
    if post(text, mode, env, sender) and not source.demo:
        state.save_check(board_key, state.newest(actions, since), state_file)
    return text


def summary(source, mode="ask", env=None, sender=None):
    data = load(source)
    if not data:
        return None
    text = messages.sprint_summary(data[0], data[1])
    display.message("Sprint summary", text)
    post(text, mode, env, sender)
    return text


def run_bot(source, at="09:00", every=30, env=None, sender=None, clock=None, sleep=None,
            cycles=None, state_file=state.STATE_FILE):
    """Post the stand-up every weekday at `at` and task updates every `every` minutes.
    `clock`, `sleep` and `cycles` let the tests run it without waiting."""
    clock = clock or (lambda: datetime.now().astimezone())
    sleep = sleep or time.sleep
    next_standup = schedule.next_standup(clock(), at)
    display.info(f"Bot running. Next stand-up reminder {schedule.describe(next_standup, clock())}; "
                 f"task updates every {every} minutes. Press Ctrl+C to stop.")
    done = 0
    try:
        while cycles is None or done < cycles:
            now = clock()
            if now >= next_standup:
                standup(source, "yes", env, sender)
                next_standup = schedule.next_standup(now, at)
            task_updates(source, "yes", env, sender, state_file)
            done += 1
            if cycles is not None and done >= cycles:
                break
            sleep(min(every * 60, schedule.seconds_until(clock(), next_standup) or every * 60))
    except KeyboardInterrupt:
        display.info("Bot stopped.")
    return done


def find_rooms(env=None, getter=None):
    env = os.environ if env is None else env
    token = env.get("WEBEX_TOKEN")
    if not token:
        display.error("Set WEBEX_TOKEN first (copy it from developer.webex.com).")
        return None
    try:
        found = webex.rooms(token, getter)
    except webex.WebexFailed as err:
        display.error(str(err))
        return None
    display.rooms(found)
    return found


def seed_board(env=None, client=None):
    env = os.environ if env is None else env
    key, token = env.get("TRELLO_KEY"), env.get("TRELLO_TOKEN")
    if not client and not (key and token):
        display.error("Set TRELLO_KEY and TRELLO_TOKEN first (see README.md).")
        return None
    try:
        with display.status("Creating the sprint board in Trello..."):
            board = seed.seed(client or trello.Client(key, token))
    except trello.TrelloFailed as err:
        display.error(str(err))
        return None
    display.success(f"Board created: {board['name']}  {board['url']}")
    display.info(f"Now set:  $env:TRELLO_BOARD_ID = \"{board['id']}\"")
    return board


def interactive(source, env=None):
    display.banner(source.name)
    actions = {
        "1": lambda: show_board(source),
        "2": lambda: show_backlog(source),
        "3": lambda: show_progress(source),
        "4": lambda: standup(source, env=env),
        "5": lambda: task_updates(source, env=env),
        "6": lambda: summary(source, env=env),
        "7": lambda: run_bot(source, at=display.ask_text("Stand-up time", "09:00"),
                             every=int(display.ask_text("Check for updates every N minutes", "30")),
                             env=env),
        "8": lambda: find_rooms(env),
    }
    while True:
        choice = display.menu()
        if choice == "0":
            display.info("See you at stand-up!")
            return 0
        try:
            actions[choice]()
        except ValueError as err:
            display.error(str(err))
        display.console.print()


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Peek-a-Board: Agile backlog and stand-up bot")
    job = parser.add_mutually_exclusive_group()
    job.add_argument("--standup", action="store_true", help="post today's stand-up reminder")
    job.add_argument("--updates", action="store_true", help="post changes since the last check")
    job.add_argument("--summary", action="store_true", help="post the sprint summary")
    job.add_argument("--watch", action="store_true", help="run the bot until Ctrl+C")
    job.add_argument("--seed-board", action="store_true", help="create a demo board in Trello")
    job.add_argument("--rooms", action="store_true", help="list your Webex spaces and IDs")
    parser.add_argument("--demo", action="store_true", help="use the saved demo board")
    when = parser.add_mutually_exclusive_group()
    when.add_argument("--yes", action="store_true", help="post without asking")
    when.add_argument("--no-post", action="store_true", help="preview only, never post")
    parser.add_argument("--at", default="09:00", help="stand-up time for --watch (HH:MM)")
    parser.add_argument("--every", type=int, default=30, help="minutes between update checks")
    return parser.parse_args(argv)


def main(argv=None, env=None):
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.seed_board:
        return 0 if seed_board(env) else 1
    if args.rooms:
        return 0 if find_rooms(env) is not None else 1
    source = make_source(args.demo, env)
    if source is None:
        display.error("Trello is not set up. Set TRELLO_KEY, TRELLO_TOKEN and TRELLO_BOARD_ID, "
                      "or try the offline demo:  python app.py --demo")
        return 1
    mode = "yes" if args.yes else "no" if args.no_post else "ask"
    if args.standup:
        return 0 if standup(source, mode, env) else 1
    if args.updates:
        task_updates(source, mode, env)
        return 0
    if args.summary:
        return 0 if summary(source, mode, env) else 1
    if args.watch:
        schedule.parse_hhmm(args.at)
        run_bot(source, args.at, args.every, env)
        return 0
    return interactive(source, env)


if __name__ == "__main__":
    sys.exit(main())
