import os
import tempfile
import unittest
from datetime import datetime, timezone

from peekaboard import schedule, state

FRI_8AM = datetime(2026, 12, 18, 8, 0)    # a Friday
FRI_10AM = datetime(2026, 12, 18, 10, 0)
SAT = datetime(2026, 12, 19, 12, 0)


class ScheduleTest(unittest.TestCase):
    def test_parse_hhmm(self):
        self.assertEqual(schedule.parse_hhmm("09:00"), (9, 0))
        self.assertEqual(schedule.parse_hhmm(" 7:30 "), (7, 30))
        for bad in ("9", "25:00", "09:60", "nine:00", "", None):
            with self.assertRaises(ValueError):
                schedule.parse_hhmm(bad)

    def test_later_today(self):
        self.assertEqual(schedule.next_standup(FRI_8AM, "09:00"), datetime(2026, 12, 18, 9, 0))

    def test_after_friday_standup_comes_monday(self):
        self.assertEqual(schedule.next_standup(FRI_10AM, "09:00"), datetime(2026, 12, 21, 9, 0))
        self.assertEqual(schedule.next_standup(SAT, "09:00"), datetime(2026, 12, 21, 9, 0))

    def test_exactly_at_the_time_means_the_next_one(self):
        at_nine = datetime(2026, 12, 17, 9, 0)
        self.assertEqual(schedule.next_standup(at_nine, "09:00"), datetime(2026, 12, 18, 9, 0))

    def test_custom_days(self):
        self.assertEqual(schedule.next_standup(FRI_10AM, "09:00", days=(5,)),
                         datetime(2026, 12, 19, 9, 0))
        with self.assertRaises(ValueError):
            schedule.next_standup(FRI_10AM, "09:00", days=())

    def test_seconds_until(self):
        self.assertEqual(schedule.seconds_until(FRI_8AM, datetime(2026, 12, 18, 9, 0)), 3600)
        self.assertEqual(schedule.seconds_until(FRI_10AM, FRI_8AM), 0)

    def test_describe(self):
        self.assertEqual(schedule.describe(datetime(2026, 12, 18, 9, 0), FRI_8AM), "today at 09:00")
        self.assertEqual(schedule.describe(datetime(2026, 12, 19, 9, 0), FRI_8AM),
                         "tomorrow at 09:00")
        self.assertEqual(schedule.describe(datetime(2026, 12, 21, 9, 0), FRI_8AM),
                         "Monday at 09:00")


class StateTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.folder.name, "sub", "state.json")

    def tearDown(self):
        self.folder.cleanup()

    def test_first_check_looks_back_24_hours(self):
        now = datetime(2026, 12, 18, 1, 0, tzinfo=timezone.utc)
        self.assertEqual(state.last_check("b", self.path, now), "2026-12-17T01:00:00.000Z")

    def test_saved_check_is_remembered_per_board(self):
        state.save_check("b1", "2026-12-18T00:00:00.000Z", self.path)
        state.save_check("b2", "2026-12-18T05:00:00.000Z", self.path)
        self.assertEqual(state.last_check("b1", self.path), "2026-12-18T00:00:00.000Z")
        self.assertEqual(state.last_check("b2", self.path), "2026-12-18T05:00:00.000Z")

    def test_broken_file_is_ignored(self):
        os.makedirs(os.path.dirname(self.path))
        with open(self.path, "w", encoding="utf-8") as f:
            f.write("not json")
        now = datetime(2026, 12, 18, tzinfo=timezone.utc)
        self.assertTrue(state.last_check("b", self.path, now).startswith("2026-12-17"))

    def test_newest(self):
        self.assertEqual(state.newest([{"date": "1"}, {"date": "3"}, {"date": "2"}], "0"), "3")
        self.assertEqual(state.newest([], "fallback"), "fallback")


if __name__ == "__main__":
    unittest.main()
