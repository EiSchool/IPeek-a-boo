import io
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from unittest import mock

from rich.console import Console

import app
from peekaboard import display, trello, webex
from tests.fakes import Recorder, demo_session

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEBEX_ENV = {"WEBEX_TOKEN": "tok", "WEBEX_ROOM_ID": "room"}


class AppTest(unittest.TestCase):
    """Runs the menu actions on the demo board with the screen captured."""

    def setUp(self):
        self.screen = io.StringIO()
        patcher = mock.patch.object(display, "console", Console(file=self.screen, width=160))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.source = app.DemoSource()
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.state_file = os.path.join(self.folder.name, "state.json")

    def output(self):
        return self.screen.getvalue()


class SourceTest(AppTest):
    def test_make_source(self):
        self.assertTrue(app.make_source(demo=True).demo)
        self.assertIsNone(app.make_source(env={}))
        live = app.make_source(env={"TRELLO_KEY": "k", "TRELLO_TOKEN": "t",
                                    "TRELLO_BOARD_ID": "b"})
        self.assertEqual((live.board_id, live.demo), ("b", False))

    def test_live_source_reads_through_the_client(self):
        live = app.LiveSource(trello.Client("k", "t", demo_session()), "demo-board")
        board, cards, actions = app.load(live)
        self.assertEqual((board["name"], len(cards), len(actions)),
                         ("Peek-a-Board Sprint 4", 16, 7))
        self.assertIsNotNone(live.now().tzinfo)

    def test_demo_since_filters_actions(self):
        snap = self.source.snapshot(since="2026-12-17T12:00:00.000Z")
        self.assertEqual(len(snap["actions"]), 4)

    def test_trello_error_is_shown_not_raised(self):
        class Broken:
            def snapshot(self, since=None):
                raise trello.TrelloFailed("Trello says the key or token is invalid")

            def now(self):
                return None
        self.assertIsNone(app.load(Broken()))
        self.assertIn("invalid", self.output())


class ScreenTest(AppTest):
    def test_board(self):
        app.show_board(self.source)
        text = self.output()
        for words in ("To Do (3, 8 pts)", "In Progress (3, 11 pts)", "Done (4, 16 pts)",
                      "BLOCKED", "OVERDUE"):
            self.assertIn(words, text)

    def test_backlog(self):
        app.show_backlog(self.source)
        self.assertIn("Webex bot that answers 'status' in the space", self.output())

    def test_progress(self):
        app.show_progress(self.source)
        text = self.output()
        self.assertIn("16/45", text)
        self.assertIn("Overdue:", text)
        self.assertIn("Kristofer", text)

    def test_empty_backlog_and_rooms(self):
        display.product_backlog([])
        display.rooms([("Reports", "R1")])
        self.assertIn("The product backlog is empty", self.output())
        self.assertIn("R1", self.output())


class PostTest(AppTest):
    def test_preview_only(self):
        sender = Recorder()
        self.assertFalse(app.post("hi", "no", WEBEX_ENV, sender))
        self.assertEqual(sender.calls, [])

    def test_webex_not_set_up(self):
        self.assertFalse(app.post("hi", "yes", {}, Recorder()))
        self.assertIn("not set up", self.output())

    def test_yes_posts(self):
        sender = Recorder()
        self.assertTrue(app.post("hi", "yes", WEBEX_ENV, sender))
        self.assertEqual(sender.calls[0][0], ("tok", "room", "hi"))

    def test_ask_respects_the_answer(self):
        sender = Recorder()
        with mock.patch.object(display, "ask", return_value=False):
            self.assertFalse(app.post("hi", "ask", WEBEX_ENV, sender))
        with mock.patch.object(display, "ask", return_value=True):
            self.assertTrue(app.post("hi", "ask", WEBEX_ENV, sender))
        self.assertEqual(len(sender.calls), 1)

    def test_webex_error_is_shown(self):
        sender = Recorder(error=webex.WebexFailed("Webex returned HTTP 500"))
        self.assertFalse(app.post("hi", "yes", WEBEX_ENV, sender))
        self.assertIn("HTTP 500", self.output())


class JobsTest(AppTest):
    def test_standup_is_posted(self):
        sender = Recorder()
        text = app.standup(self.source, "yes", WEBEX_ENV, sender)
        self.assertIn("Daily stand-up", text)
        self.assertEqual(sender.calls[0][0][2], text)

    def test_updates_on_the_demo_board_never_save_state(self):
        sender = Recorder()
        text = app.task_updates(self.source, "yes", WEBEX_ENV, sender, self.state_file)
        self.assertIn("Task updates", text)
        self.assertFalse(os.path.exists(self.state_file))

    def test_updates_on_a_live_board_save_the_newest_action(self):
        live = app.LiveSource(trello.Client("k", "t", demo_session()), "demo-board")
        app.task_updates(live, "yes", WEBEX_ENV, Recorder(), self.state_file)
        with open(self.state_file, encoding="utf-8") as f:
            self.assertIn("2026-12-17T16:00:00.000Z", f.read())

    def test_nothing_new(self):
        live = app.LiveSource(trello.Client("k", "t", demo_session()), "demo-board")
        live.client.session.routes["/boards/demo-board/actions"] = []
        self.assertIsNone(app.task_updates(live, "yes", WEBEX_ENV, Recorder(), self.state_file))
        self.assertIn("No changes", self.output())

    def test_summary(self):
        self.assertIn("Sprint summary", app.summary(self.source, "no"))

    def test_jobs_stop_on_trello_error(self):
        class Broken(app.DemoSource):
            def snapshot(self, since=None):
                raise trello.TrelloFailed("down")
        broken = Broken()
        self.assertIsNone(app.standup(broken, "no"))
        self.assertIsNone(app.summary(broken, "no"))
        self.assertIsNone(app.task_updates(broken, "no", state_file=self.state_file))
        for job in (app.show_board, app.show_backlog, app.show_progress):
            self.assertIsNone(job(broken))


class BotTest(AppTest):
    def test_bot_posts_standup_when_due_then_updates(self):
        times = iter([datetime(2026, 12, 18, 8, 50)] * 4 + [datetime(2026, 12, 18, 9, 0)] * 2)
        sleeps, sender = [], Recorder()
        cycles = app.run_bot(self.source, "09:00", 30, WEBEX_ENV, sender,
                             clock=lambda: next(times), sleep=sleeps.append, cycles=2,
                             state_file=self.state_file)
        self.assertEqual(cycles, 2)
        posted = [call[0][2] for call in sender.calls]
        self.assertEqual(sum("Good morning, team" in text for text in posted), 1)
        self.assertEqual(sum(text.startswith("**Task updates") for text in posted), 2)
        self.assertEqual(sleeps, [600.0])     # woke up again exactly at 09:00

    def test_bot_stops_on_ctrl_c(self):
        def clock():
            return datetime(2026, 12, 18, 10, 0)

        def sleep(_):
            raise KeyboardInterrupt
        done = app.run_bot(self.source, "09:00", 5, {}, Recorder(), clock=clock, sleep=sleep,
                           state_file=self.state_file)
        self.assertEqual(done, 1)
        self.assertIn("Bot stopped", self.output())

    def test_long_wait_is_capped_at_the_update_interval(self):
        sleeps = []
        clock_times = [datetime(2026, 12, 18, 10, 0)] * 6
        times = iter(clock_times)
        app.run_bot(self.source, "09:00", 30, {}, Recorder(), clock=lambda: next(times),
                    sleep=sleeps.append, cycles=2, state_file=self.state_file)
        self.assertEqual(sleeps, [1800])
        self.assertLess(timedelta(seconds=sleeps[0]), timedelta(hours=1))


class SetupHelpersTest(AppTest):
    def test_find_rooms(self):
        getter = Recorder()
        getter.response._data = {"items": [{"title": "IPeek-a-Boo Reports", "id": "R9"}]}
        self.assertEqual(app.find_rooms({"WEBEX_TOKEN": "t"}, getter),
                         [("IPeek-a-Boo Reports", "R9")])

    def test_find_rooms_needs_a_token_and_handles_errors(self):
        self.assertIsNone(app.find_rooms({}))
        self.assertIsNone(app.find_rooms({"WEBEX_TOKEN": "t"},
                                         Recorder(error=webex.WebexFailed("expired"))))
        self.assertIn("expired", self.output())

    def test_seed_board(self):
        from tests.test_webex_seed import FakeTrello
        board = app.seed_board({}, FakeTrello())
        self.assertEqual(board["id"], "B")
        self.assertIn("TRELLO_BOARD_ID", self.output())

    def test_seed_board_needs_keys_and_handles_errors(self):
        self.assertIsNone(app.seed_board({}))

        class Failing:
            def create_board(self, name):
                raise trello.TrelloFailed("Trello says the key or token is invalid")
        self.assertIsNone(app.seed_board({}, Failing()))
        self.assertIn("invalid", self.output())


class MenuAndArgsTest(AppTest):
    def test_menu_runs_each_option_then_exits(self):
        choices = iter(["1", "2", "3", "4", "5", "6", "8", "0"])
        with mock.patch.object(display, "menu", side_effect=lambda: next(choices)), \
                mock.patch.object(display, "ask", return_value=False):
            self.assertEqual(app.interactive(self.source, env={}), 0)
        text = self.output()
        self.assertIn("Daily stand-up reminder", text)
        self.assertIn("Set WEBEX_TOKEN first", text)
        self.assertIn("See you at stand-up", text)

    def test_menu_shows_bad_time_instead_of_crashing(self):
        choices = iter(["7", "0"])
        with mock.patch.object(display, "menu", side_effect=lambda: next(choices)), \
                mock.patch.object(display, "ask_text", side_effect=["25:99", "30"]):
            app.interactive(self.source, env={})
        self.assertIn("time out of range", self.output())

    def test_main_without_trello(self):
        self.assertEqual(app.main(["--standup"], env={}), 1)
        self.assertIn("python app.py --demo", self.output())

    def test_main_jobs_on_the_demo_board(self):
        self.assertEqual(app.main(["--demo", "--standup", "--no-post"], env={}), 0)
        self.assertEqual(app.main(["--demo", "--summary", "--no-post"], env={}), 0)
        with mock.patch.object(app, "task_updates") as updates:
            self.assertEqual(app.main(["--demo", "--updates", "--yes"], env={}), 0)
        self.assertEqual(updates.call_args[0][1], "yes")

    def test_main_watch_seed_rooms(self):
        with mock.patch.object(app, "run_bot") as bot:
            self.assertEqual(app.main(["--demo", "--watch", "--at", "08:30", "--every", "5"],
                                      env={}), 0)
        self.assertEqual(bot.call_args[0][1:3], ("08:30", 5))
        self.assertEqual(app.main(["--seed-board"], env={}), 1)
        self.assertEqual(app.main(["--rooms"], env={}), 1)

    def test_main_opens_the_menu(self):
        with mock.patch.object(app, "interactive", return_value=0) as menu:
            self.assertEqual(app.main(["--demo"], env={}), 0)
        self.assertTrue(menu.called)


class EndToEndTest(unittest.TestCase):
    """Runs the real program, like the Jenkins 'Demo stand-up' stage does."""

    def run_app(self, *args):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", COLUMNS="120")
        for name in ("WEBEX_TOKEN", "WEBEX_ROOM_ID", "TRELLO_KEY", "TRELLO_TOKEN",
                     "TRELLO_BOARD_ID"):
            env.pop(name, None)
        return subprocess.run([sys.executable, "app.py", *args], cwd=ROOT, env=env,
                              capture_output=True, text=True, encoding="utf-8", timeout=60)

    def test_demo_standup(self):
        result = self.run_app("--demo", "--standup", "--no-post")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Is anything blocking me?", result.stdout)

    def test_menu_through_stdin(self):
        env = dict(os.environ, PYTHONIOENCODING="utf-8", COLUMNS="120")
        result = subprocess.run([sys.executable, "app.py", "--demo"], cwd=ROOT, env=env,
                                input="1\n0\n", capture_output=True, text=True,
                                encoding="utf-8", timeout=60)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("sprint board", result.stdout)

    def test_missing_settings_explained(self):
        result = self.run_app("--summary")
        self.assertEqual(result.returncode, 1)
        self.assertIn("Trello is not set up", result.stdout)


if __name__ == "__main__":
    unittest.main()
