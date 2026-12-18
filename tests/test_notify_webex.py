"""Tests for the Jenkins -> Webex build notice (ci/notify_webex.py)."""

import os
import tempfile
import unittest
from unittest import mock

from ci import notify_webex

JUNIT = """<?xml version="1.0" encoding="UTF-8"?>
<testsuite name="tests.test_trail.ParseTests" tests="5" failures="1" errors="0"/>
"""
JUNIT_SUITES = """<?xml version="1.0" encoding="UTF-8"?>
<testsuites><testsuite tests="3" failures="0" errors="1"/></testsuites>
"""
ENV = {"JOB_NAME": "Peek-a-Board", "BUILD_NUMBER": "12", "GIT_COMMIT": "abc1234def",
       "GIT_BRANCH": "origin/feature/trail-tinio", "BUILD_URL": "http://jenkins/job/12/"}


class NotifyTests(unittest.TestCase):

    def test_counts_tests_in_every_report(self):
        with tempfile.TemporaryDirectory() as folder:
            for name, text in (("a.xml", JUNIT), ("b.xml", JUNIT_SUITES)):
                with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                    f.write(text)
            self.assertEqual(notify_webex.count_tests(folder), (8, 2))

    def test_success_message(self):
        message = notify_webex.build_message("SUCCESS", ENV, 109, 0)
        self.assertIn("**Jenkins build PASSED: Peek-a-Board #12**", message)
        self.assertIn("`feature/trail-tinio`", message)
        self.assertIn("`abc1234`", message)
        self.assertIn("109/109 passed", message)
        self.assertIn("safe to merge", message)

    def test_failure_message(self):
        message = notify_webex.build_message("FAILURE", {}, 10, 3)
        self.assertIn("FAILED", message)
        self.assertIn("7/10 passed", message)
        self.assertIn("Do not merge", message)

    def test_main_without_webex_still_succeeds(self):
        with mock.patch.object(notify_webex, "count_tests", return_value=(1, 0)):
            self.assertEqual(notify_webex.main(["success"], env=ENV), 0)

    def test_main_posts_and_survives_errors(self):
        env = dict(ENV, WEBEX_TOKEN="t", WEBEX_ROOM_ID="r")
        with mock.patch.object(notify_webex, "count_tests", return_value=(1, 0)), \
             mock.patch.object(notify_webex.webex, "send") as send:
            self.assertEqual(notify_webex.main(["SUCCESS"], env=env), 0)
            send.assert_called_once()
            send.side_effect = notify_webex.webex.WebexFailed("expired")
            self.assertEqual(notify_webex.main(["FAILURE"], env=env), 0)


if __name__ == "__main__":
    unittest.main()
