"""Tests for the Webex reports (ipinfo/webex.py)."""

import os
import tempfile
import unittest
from unittest import mock

import requests

from ipinfo import trail, webex
from tests.test_trail import WINDOWS_TRACE, fake_geolocate


def demo_trail():
    return trail.build_trail(trail.parse_traceroute(WINDOWS_TRACE), fake_geolocate)


class WebexTests(unittest.TestCase):

    def test_settings_from_environment(self):
        self.assertEqual(webex.settings({"WEBEX_TOKEN": "t", "WEBEX_ROOM_ID": "r"}), ("t", "r"))
        self.assertIsNone(webex.settings({"WEBEX_TOKEN": "t"}))

    def test_report_mentions_the_lies(self):
        _, summary = demo_trail()
        report = webex.trail_report("8.8.8.8", summary)
        self.assertIn("**IPeek-a-Boo Ghost Trail to 8.8.8.8**", report)
        self.assertIn("4 map lie(s)", report)
        self.assertIn("starting at hop 6", report)
        self.assertIn("AS15169 (Google LLC)", report)

    def test_report_when_everything_is_possible(self):
        summary = dict(demo_trail()[1], impossible=0, first_lie=None)
        self.assertIn("every location is physically possible",
                      webex.trail_report("x", summary))

    def test_send_text(self):
        post = mock.Mock(return_value=mock.Mock(status_code=200, json=lambda: {"id": "m1"}))
        self.assertEqual(webex.send("tok", "room", "hi", post=post), "m1")
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs["headers"], {"Authorization": "Bearer tok"})
        self.assertEqual(kwargs["json"], {"roomId": "room", "markdown": "hi"})

    def test_send_with_file(self):
        post = mock.Mock(return_value=mock.Mock(status_code=200, json=lambda: {"id": "m2"}))
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "map.html")
            with open(path, "w", encoding="utf-8") as f:
                f.write("<html></html>")
            webex.send("tok", "room", "hi", path, post=post)
        kwargs = post.call_args.kwargs
        self.assertEqual(kwargs["data"]["roomId"], "room")
        self.assertEqual(kwargs["files"]["files"][0], "map.html")

    def test_errors(self):
        expired = mock.Mock(return_value=mock.Mock(status_code=401))
        with self.assertRaisesRegex(webex.WebexFailed, "expired"):
            webex.send("tok", "room", "hi", post=expired)
        server = mock.Mock(return_value=mock.Mock(status_code=500))
        with self.assertRaisesRegex(webex.WebexFailed, "HTTP 500"):
            webex.send("tok", "room", "hi", post=server)
        offline = mock.Mock(side_effect=requests.exceptions.ConnectionError())
        with self.assertRaisesRegex(webex.WebexFailed, "Could not reach"):
            webex.send("tok", "room", "hi", post=offline)


if __name__ == "__main__":
    unittest.main()
