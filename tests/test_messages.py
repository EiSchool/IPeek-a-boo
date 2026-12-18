import unittest
from datetime import datetime, timezone

from app import DemoSource
from peekaboard import backlog, messages, updates


def demo():
    source = DemoSource()
    snap = source.snapshot()
    return snap["board"], backlog.enrich(snap, source.now()), snap["actions"], source.now()


def action(kind, **extra):
    base = {"type": kind, "date": "2026-12-18T00:00:00.000Z", "who": "Eissa", "card": "Map (3)",
            "list_before": None, "list_after": None, "list": None, "text": ""}
    base.update(extra)
    return base


class UpdatesTest(unittest.TestCase):
    def test_move_and_finish(self):
        self.assertEqual(updates.describe(action("moveCard", list_before="To Do",
                                                 list_after="In Progress")),
                         "Eissa moved **Map** from To Do to In Progress")
        self.assertEqual(updates.describe(action("moveCard", list_before="Review",
                                                 list_after="Done")),
                         "Eissa finished **Map** (moved to Done)")

    def test_create_comment_archive(self):
        self.assertIn("added **Map** to Backlog",
                      updates.describe(action("createCard", list="Backlog")))
        self.assertIn('commented on **Map**: "Looks good"',
                      updates.describe(action("commentCard", text="Looks  good")))
        self.assertIn("archived **Map**", updates.describe(action("archiveCard")))

    def test_long_comment_is_shortened(self):
        line = updates.describe(action("commentCard", text="x" * 300))
        self.assertTrue(line.endswith('..."'))
        self.assertLess(len(line), 170)

    def test_unknown_action_is_skipped(self):
        self.assertIsNone(updates.describe(action("addMemberToCard")))
        self.assertEqual(updates.changes([action("addMemberToCard")]), [])

    def test_changes_are_oldest_first(self):
        lines = updates.changes([action("createCard", date="2", card="B"),
                                 action("createCard", date="1", card="A")])
        self.assertIn("**A**", lines[0])

    def test_finished(self):
        _, _, actions, _ = demo()
        self.assertEqual(updates.finished(actions), ["Kanban board view in the terminal"])


class StandupTest(unittest.TestCase):
    def setUp(self):
        self.board, self.cards, self.actions, self.now = demo()
        self.text = messages.standup(self.board, self.cards, self.now)

    def test_has_the_three_scrum_questions(self):
        for question in ("What did I finish yesterday?", "What will I work on today?",
                         "Is anything blocking me?"):
            self.assertIn(question, self.text)

    def test_has_date_progress_and_people(self):
        self.assertIn("Friday, December 18", self.text)
        self.assertIn("16/45 story points done (36%)", self.text)
        self.assertIn("- Eissa: Daily stand-up reminder message; Task updates", self.text)
        self.assertIn("- Kristofer: nothing in progress yet", self.text)

    def test_lists_the_risks(self):
        self.assertIn("BLOCKED: Create a demo board from the app (Kristofer)", self.text)
        self.assertIn("OVERDUE: Sprint progress and workload screen (Jethro)", self.text)
        self.assertIn("Due today: Daily stand-up reminder message (Eissa)", self.text)
        self.assertIn("No activity for 2+ days: Jenkins pipeline", self.text)

    def test_links_the_board(self):
        self.assertIn("Board: https://trello.com/b/demo", self.text)

    def test_quiet_board_has_no_attention_section(self):
        text = messages.standup({"name": "B"}, [], self.now)
        self.assertNotIn("Needs attention", text)
        self.assertNotIn("Board:", text)


class OtherMessagesTest(unittest.TestCase):
    def setUp(self):
        self.board, self.cards, self.actions, _ = demo()

    def test_task_updates(self):
        text = messages.task_updates(self.board, self.actions, self.cards)
        self.assertTrue(text.startswith("**Task updates - Peek-a-Board Sprint 4**"))
        self.assertIn("Jethro Cabuhat finished **Kanban board view in the terminal**", text)
        self.assertIn("Sprint now at 16/45 points (36%).", text)

    def test_no_updates_gives_none(self):
        self.assertIsNone(messages.task_updates(self.board, [], self.cards))

    def test_many_updates_are_cut(self):
        many = [action("createCard", date=f"{i:03d}", card=f"Card {i}") for i in range(30)]
        text = messages.task_updates(self.board, many, self.cards)
        self.assertIn("(14 older changes not shown)", text)
        self.assertIn("Card 29", text)
        self.assertNotIn("Card 0 ", text)

    def test_sprint_summary(self):
        text = messages.sprint_summary(self.board, self.cards)
        self.assertIn("- Done: 16/45 points (36%)", text)
        self.assertIn("- In Progress: 3 cards", text)
        self.assertIn("- Product backlog: 4 stories, 23 points", text)
        self.assertIn("- Blocked: **Create a demo board from the app**", text)

    def test_names_are_cut_after_eight(self):
        cards = [{"title": f"T{i}"} for i in range(10)]
        self.assertTrue(messages._names(cards).endswith("and 2 more"))


class WhenTest(unittest.TestCase):
    def test_standup_uses_the_given_day(self):
        text = messages.standup({"name": "B"}, [], datetime(2026, 12, 21, tzinfo=timezone.utc))
        self.assertIn("Monday, December 21", text)


if __name__ == "__main__":
    unittest.main()
