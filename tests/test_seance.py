"""Tests for the Seance (ipinfo/seance.py)."""

import unittest

from ipinfo import seance


MANILA = {"latitude": 14.6, "longitude": 120.98}
ASHBURN = {"city": "Ashburn", "latitude": 39.03, "longitude": -77.5}
SAN_JOSE = {"city": "San Jose", "latitude": 37.34, "longitude": -121.89}
MAKATI = {"city": "Makati", "latitude": 14.55, "longitude": 121.02}


class SeanceTests(unittest.TestCase):

    def test_confidence_levels(self):
        self.assertEqual(seance.confidence(10, 3), "High")
        self.assertEqual(seance.confidence(300, 3), "Medium")
        self.assertEqual(seance.confidence(3800, 3), "Low")
        self.assertEqual(seance.confidence(0, 1), "Not enough answers")

    def test_spread(self):
        self.assertEqual(seance.spread_km([ASHBURN]), 0)
        self.assertAlmostEqual(seance.spread_km([ASHBURN, SAN_JOSE, ASHBURN]), 3860, delta=60)

    def test_physics_names_the_liars(self):
        answers = [("ipapi.co", MAKATI, None), ("ip-api.com", ASHBURN, None),
                   ("ipwho.is", None, "ipwho.is: timed out")]
        rows, verdict = seance.hold(answers, origin=MANILA, rtt_ms=12)
        self.assertEqual(verdict["answers"], 2)
        self.assertEqual(verdict["confidence"], "Low")
        self.assertEqual(verdict["liars"], ["ip-api.com"])
        self.assertEqual(verdict["truthful"], ["ipapi.co"])
        self.assertEqual(rows[2]["error"], "ipwho.is: timed out")

    def test_without_origin_physics_is_skipped(self):
        rows, verdict = seance.hold([("ipapi.co", ASHBURN, None)])
        self.assertIsNone(rows[0]["physics"])
        self.assertEqual(verdict["liars"], [])


if __name__ == "__main__":
    unittest.main()
