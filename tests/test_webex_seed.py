import unittest
from datetime import datetime, timezone

from peekaboard import seed, webex
from tests.fakes import NETWORK_DOWN, FakeResponse, Recorder


class WebexTest(unittest.TestCase):
    def test_settings(self):
        self.assertEqual(webex.settings({"WEBEX_TOKEN": "t", "WEBEX_ROOM_ID": "r"}), ("t", "r"))
        self.assertIsNone(webex.settings({"WEBEX_TOKEN": "t"}))

    def test_send_posts_markdown_with_bearer_token(self):
        post = Recorder()
        self.assertEqual(webex.send("tok", "room", "**hi**", post), "msg-1")
        (url,), kwargs = post.calls[0]
        self.assertEqual(url, "https://webexapis.com/v1/messages")
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer tok")
        self.assertEqual(kwargs["json"], {"roomId": "room", "markdown": "**hi**"})

    def test_errors_are_explained(self):
        cases = {401: "expired", 404: "WEBEX_ROOM_ID", 500: "HTTP 500"}
        for status, words in cases.items():
            with self.assertRaises(webex.WebexFailed) as ctx:
                webex.send("t", "r", "m", Recorder(FakeResponse(status, {})))
            self.assertIn(words, str(ctx.exception))

    def test_network_down(self):
        with self.assertRaises(webex.WebexFailed):
            webex.send("t", "r", "m", Recorder(error=NETWORK_DOWN))
        with self.assertRaises(webex.WebexFailed):
            webex.rooms("t", Recorder(error=NETWORK_DOWN))

    def test_rooms(self):
        get = Recorder(FakeResponse(200, {"items": [{"title": "Reports", "id": "R1"}]}))
        self.assertEqual(webex.rooms("tok", get), [("Reports", "R1")])
        self.assertEqual(get.calls[0][0][0], "https://webexapis.com/v1/rooms")


class FakeTrello:
    def __init__(self):
        self.lists, self.labels, self.cards = [], {}, []

    def create_board(self, name):
        return {"id": "B", "name": name, "url": "https://trello.com/b/B"}

    def create_list(self, board_id, name):
        self.lists.append(name)
        return {"id": "L-" + name, "name": name}

    def create_label(self, board_id, name, color):
        self.labels[name] = color
        return "lbl-" + name

    def create_card(self, list_id, name, desc="", due=None, label_ids=()):
        self.cards.append((list_id, name, due, list(label_ids)))
        return {"id": str(len(self.cards))}


class SeedTest(unittest.TestCase):
    def setUp(self):
        self.client = FakeTrello()
        self.now = datetime(2026, 12, 18, 1, 0, tzinfo=timezone.utc)
        self.board = seed.seed(self.client, now=self.now)

    def test_creates_the_scrum_lists_in_order(self):
        self.assertEqual(self.client.lists, seed.LISTS)
        self.assertEqual(self.board["name"], "Peek-a-Board Sprint 4")

    def test_every_card_is_created(self):
        self.assertEqual(len(self.client.cards), len(seed.CARDS))

    def test_owner_and_blocked_labels(self):
        self.assertEqual(self.client.labels["Blocked"], "red")
        blocked = [c for c in self.client.cards if "lbl-Blocked" in c[3]]
        self.assertEqual(len(blocked), 1)
        self.assertIn("lbl-@Kristofer", blocked[0][3])

    def test_due_dates_are_relative_to_today(self):
        due = {name: when for _, name, when, _ in self.client.cards}
        self.assertTrue(due["Daily stand-up reminder message (5)"].startswith("2026-12-18T09:00"))
        self.assertIsNone(due["Jira support next to Trello (8)"])


if __name__ == "__main__":
    unittest.main()
