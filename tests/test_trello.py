import unittest

from peekaboard import trello
from tests.fakes import NETWORK_DOWN, FakeSession, demo_session


class SettingsTest(unittest.TestCase):
    def test_all_three_values_needed(self):
        env = {"TRELLO_KEY": "k", "TRELLO_TOKEN": "t", "TRELLO_BOARD_ID": "b"}
        self.assertEqual(trello.settings(env), ("k", "t", "b"))
        for missing in env:
            partial = {k: v for k, v in env.items() if k != missing}
            self.assertIsNone(trello.settings(partial))

    def test_client_needs_key_and_token(self):
        with self.assertRaises(trello.TrelloFailed):
            trello.Client("", "token")


class ReadingTest(unittest.TestCase):
    def setUp(self):
        self.session = demo_session()
        self.client = trello.Client("key", "token", self.session)

    def test_every_call_uses_https_and_the_credentials(self):
        self.client.board("demo-board")
        method, url, params = self.session.calls[0]
        self.assertEqual(method, "GET")
        self.assertTrue(url.startswith("https://api.trello.com/1/"))
        self.assertEqual((params["key"], params["token"]), ("key", "token"))

    def test_snapshot_has_board_lists_cards_and_actions(self):
        snap = self.client.snapshot("demo-board", since="2026-12-17T00:00:00.000Z")
        self.assertEqual(snap["board"]["name"], "Peek-a-Board Sprint 4")
        self.assertEqual([lst["name"] for lst in snap["lists"]][0], "Product Backlog")
        self.assertEqual(len(snap["cards"]), 16)
        self.assertEqual(len(snap["actions"]), 7)
        actions_call = self.session.calls[-1][2]
        self.assertEqual(actions_call["since"], "2026-12-17T00:00:00.000Z")

    def test_lists_are_sorted_by_position(self):
        session = FakeSession({"/boards/b/lists": [{"id": "2", "name": "B", "pos": 2},
                                                   {"id": "1", "name": "A", "pos": 1}]})
        lists = trello.Client("k", "t", session).lists("b")
        self.assertEqual([lst["name"] for lst in lists], ["A", "B"])

    def test_cards_ask_for_members(self):
        self.client.cards("demo-board")
        params = self.session.calls[0][2]
        self.assertEqual(params["members"], "true")
        self.assertIn("idList", params["fields"])


class ErrorTest(unittest.TestCase):
    def check(self, session, words):
        client = trello.Client("k", "t", session)
        with self.assertRaises(trello.TrelloFailed) as ctx:
            client.board("b")
        self.assertIn(words, str(ctx.exception))

    def test_bad_key(self):
        self.check(FakeSession(status=401), "invalid")

    def test_unknown_board(self):
        self.check(FakeSession(status=404), "TRELLO_BOARD_ID")

    def test_rate_limit(self):
        self.check(FakeSession(status=429), "rate limit")

    def test_server_error(self):
        self.check(FakeSession(status=500), "HTTP 500")

    def test_network_down(self):
        self.check(FakeSession(error=NETWORK_DOWN), "Could not reach Trello")

    def test_not_json(self):
        class BadJson(FakeSession):
            def request(self, *a, **k):
                from tests.fakes import FakeResponse
                return FakeResponse(200, bad_json=True)
        self.check(BadJson(), "JSON")


class ConverterTest(unittest.TestCase):
    def test_card_members_and_labels(self):
        card = trello.to_card({"id": "c", "name": "X (3)", "idList": "L",
                               "members": [{"fullName": "Eissa D. Tinio"}, {"username": "cole"}],
                               "labels": [{"name": "Blocked", "color": "red"}, {"color": "green"}],
                               "due": "2026-12-18T09:00:00.000Z", "dueComplete": True})
        self.assertEqual(card["members"], ["Eissa D. Tinio", "cole"])
        self.assertEqual(card["labels"], ["Blocked", "green"])
        self.assertTrue(card["due_complete"])

    def test_missing_fields_do_not_crash(self):
        card = trello.to_card({})
        self.assertEqual((card["members"], card["labels"], card["due"]), ([], [], None))
        self.assertEqual(trello.to_board({})["name"], "Unnamed board")

    def test_move_is_recognised(self):
        action = trello.to_action({"type": "updateCard", "date": "d",
                                   "memberCreator": {"fullName": "Jethro"},
                                   "data": {"card": {"name": "Map"}, "listBefore": {"name": "A"},
                                            "listAfter": {"name": "B"}}})
        self.assertEqual((action["type"], action["list_before"], action["list_after"]),
                         ("moveCard", "A", "B"))

    def test_archive_and_unknown_creator(self):
        closed = {"type": "updateCard", "data": {"card": {"name": "X", "closed": True}}}
        action = trello.to_action(closed)
        self.assertEqual(action["type"], "archiveCard")
        self.assertEqual(action["who"], "Someone")


class WritingTest(unittest.TestCase):
    def test_create_card_sends_labels_and_due(self):
        session = FakeSession({"/cards": {"id": "c1", "name": "Story (3)", "idList": "L"}})
        client = trello.Client("k", "t", session)
        card = client.create_card("L", "Story (3)", due="2026-12-19", label_ids=["a", "b"])
        method, _, params = session.calls[0]
        self.assertEqual(method, "POST")
        self.assertEqual(params["idLabels"], "a,b")
        self.assertEqual(params["due"], "2026-12-19")
        self.assertEqual(card["id"], "c1")

    def test_create_board_is_private_without_default_lists(self):
        session = FakeSession({"/boards": {"id": "B", "name": "Sprint", "url": "u"}})
        board = trello.Client("k", "t", session).create_board("Sprint")
        params = session.calls[0][2]
        self.assertEqual(params["defaultLists"], "false")
        self.assertEqual(params["prefs_permissionLevel"], "private")
        self.assertEqual(board["url"], "u")


if __name__ == "__main__":
    unittest.main()
