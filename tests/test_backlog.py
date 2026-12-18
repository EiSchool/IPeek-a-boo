import unittest
from datetime import datetime, timedelta, timezone

from app import DemoSource
from peekaboard import backlog


def demo_cards():
    source = DemoSource()
    return backlog.enrich(source.snapshot(), source.now())


def by_title(cards, words):
    return next(c for c in cards if words in c["title"])


class ConventionTest(unittest.TestCase):
    def test_status_from_list_name(self):
        cases = {"Product Backlog": "Backlog", "Sprint Backlog": "To Do", "To Do": "To Do",
                 "Doing": "In Progress", "In Progress": "In Progress", "Code Review": "Review",
                 "QA / Testing": "Review", "Done": "Done", "Done this sprint": "Done",
                 "Random": "Other", "": "Other"}
        for name, status in cases.items():
            self.assertEqual(backlog.status_of(name), status, name)

    def test_story_points(self):
        self.assertEqual(backlog.story_points("Login page (5)"), 5)
        self.assertEqual(backlog.story_points("Login page [8]"), 8)
        self.assertEqual(backlog.story_points("Login page (3 pts)"), 3)
        self.assertEqual(backlog.story_points("Login page"), 0)
        self.assertEqual(backlog.story_points(None), 0)

    def test_clean_title(self):
        self.assertEqual(backlog.clean_title("Login page (5)"), "Login page")

    def test_owners_from_members_then_labels(self):
        self.assertEqual(backlog.owners({"members": ["Cole"], "labels": ["@Eissa"]}), ["Cole"])
        self.assertEqual(backlog.owners({"members": [], "labels": ["@Eissa", "UI"]}), ["Eissa"])
        self.assertEqual(backlog.owners({"labels": []}), [])

    def test_blocked_label(self):
        self.assertTrue(backlog.is_blocked({"labels": ["blocked"]}))
        self.assertFalse(backlog.is_blocked({"labels": ["UI"]}))

    def test_parse_time(self):
        when = backlog.parse_time("2026-12-18T09:00:00.000Z")
        self.assertEqual((when.hour, when.tzinfo), (9, timezone.utc))
        self.assertIsNone(backlog.parse_time("yesterday"))
        self.assertIsNone(backlog.parse_time(None))


class DemoBoardTest(unittest.TestCase):
    def setUp(self):
        self.cards = demo_cards()

    def test_sprint_progress(self):
        stats = backlog.sprint_progress(self.cards)
        self.assertEqual((stats["points_done"], stats["points"], stats["percent"]), (16, 45, 36))
        self.assertEqual((stats["cards_done"], stats["cards"]), (4, 12))
        self.assertEqual((stats["backlog_cards"], stats["backlog_points"]), (4, 23))

    def test_flags(self):
        self.assertTrue(by_title(self.cards, "Create a demo board")["blocked"])
        self.assertTrue(by_title(self.cards, "Sprint progress and workload")["overdue"])
        self.assertTrue(by_title(self.cards, "Daily stand-up reminder")["due_today"])
        self.assertTrue(by_title(self.cards, "Jenkins pipeline")["stale"])

    def test_done_cards_are_never_overdue(self):
        done = [c for c in self.cards if c["status"] == "Done"]
        self.assertTrue(done)
        self.assertFalse(any(c["overdue"] for c in done))

    def test_workload(self):
        people = {row["name"]: row for row in backlog.workload(self.cards)}
        self.assertEqual(sorted(people), ["Cole", "Eissa", "Jethro", "Kristofer"])
        self.assertEqual((people["Eissa"]["open"], people["Eissa"]["open_points"]), (3, 13))
        self.assertEqual(people["Kristofer"]["done_points"], 8)
        self.assertEqual(len(people["Cole"]["in_progress"]), 2)

    def test_risks(self):
        found = backlog.risks(self.cards)
        self.assertEqual({k: len(v) for k, v in found.items()},
                         {"blocked": 1, "overdue": 1, "due_today": 1, "stale": 1})

    def test_product_backlog_biggest_first(self):
        items = backlog.product_backlog(self.cards)
        self.assertEqual([c["points"] for c in items], [8, 8, 5, 2])

    def test_by_status_keeps_empty_columns(self):
        groups = backlog.by_status([])
        self.assertEqual(list(groups), backlog.STATUSES)


class EdgeCaseTest(unittest.TestCase):
    NOW = datetime(2026, 12, 18, 1, 0, tzinfo=timezone.utc)

    def snap(self, **card):
        base = {"id": "c", "name": "Story (2)", "list_id": "L", "members": [], "labels": [],
                "due": None, "due_complete": False, "last_activity": None}
        base.update(card)
        return {"lists": [{"id": "L", "name": "In Progress"}], "cards": [base]}

    def test_unassigned_work_is_listed_last(self):
        cards = backlog.enrich({"lists": [{"id": "L", "name": "To Do"}],
                                "cards": [self.snap()["cards"][0],
                                          dict(self.snap()["cards"][0], labels=["@Zed"])]},
                               self.NOW)
        names = [row["name"] for row in backlog.workload(cards)]
        self.assertEqual(names, ["Zed", "Unassigned"])

    def test_completed_due_date_is_not_overdue(self):
        past = (self.NOW - timedelta(days=1)).isoformat()
        card = backlog.enrich(self.snap(due=past, due_complete=True), self.NOW)[0]
        self.assertFalse(card["overdue"])

    def test_card_in_unknown_list(self):
        card = backlog.enrich({"lists": [], "cards": self.snap()["cards"]}, self.NOW)[0]
        self.assertEqual((card["status"], card["list"]), ("Other", "?"))

    def test_empty_sprint_has_zero_percent(self):
        self.assertEqual(backlog.sprint_progress([])["percent"], 0)


if __name__ == "__main__":
    unittest.main()
