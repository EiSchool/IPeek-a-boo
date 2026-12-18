"""Tests for the speed-of-light lie detector (ipinfo/physics.py)."""

import unittest

from ipinfo import physics

LONDON = {"latitude": 51.5074, "longitude": -0.1278}
PARIS = {"latitude": 48.8566, "longitude": 2.3522}
MANILA = {"latitude": 14.6019, "longitude": 120.9896}
ASHBURN = {"latitude": 39.03, "longitude": -77.5}


class DistanceTests(unittest.TestCase):

    def test_london_to_paris_is_about_344_km(self):
        self.assertAlmostEqual(physics.distance_km(LONDON, PARIS), 344, delta=2)

    def test_same_place_is_zero(self):
        self.assertEqual(physics.distance_km(MANILA, MANILA), 0)

    def test_accepts_lat_lon_pairs(self):
        self.assertAlmostEqual(physics.distance_km((51.5074, -0.1278), (48.8566, 2.3522)),
                               344, delta=2)

    def test_missing_or_bad_coordinates_give_none(self):
        self.assertIsNone(physics.distance_km(MANILA, {"latitude": None, "longitude": 1}))
        self.assertIsNone(physics.distance_km(MANILA, {"latitude": "x", "longitude": 1}))
        self.assertIsNone(physics.distance_km(MANILA, {"latitude": 95, "longitude": 1}))
        self.assertIsNone(physics.distance_km(None, MANILA))
        self.assertFalse(physics.has_coordinates({}))


class SpeedOfLightTests(unittest.TestCase):

    def test_reach_and_minimum_rtt_are_inverse(self):
        self.assertEqual(physics.max_reach_km(12), 1200)      # 12 ms -> 1,200 km
        self.assertEqual(physics.min_rtt_ms(1200), 12)

    def test_google_dns_in_ashburn_is_impossible_at_12_ms_from_manila(self):
        result = physics.check(MANILA, ASHBURN, 12)
        self.assertEqual(result["verdict"], "Impossible")
        self.assertAlmostEqual(result["claimed_km"], 13750, delta=50)
        self.assertEqual(result["reach_km"], 1200)
        self.assertGreater(result["min_rtt_ms"], 130)

    def test_slow_enough_reply_is_plausible(self):
        self.assertEqual(physics.check(MANILA, ASHBURN, 200)["verdict"], "Plausible")

    def test_grace_margin_for_our_own_approximate_location(self):
        # ~390 km away, 3 ms allows 300 km: within the 100 km grace -> not accused
        near = {"latitude": MANILA["latitude"] + 3.5, "longitude": MANILA["longitude"]}
        self.assertEqual(physics.check(MANILA, near, 3)["verdict"], "Plausible")

    def test_unknown_without_rtt_or_location(self):
        self.assertEqual(physics.check(MANILA, ASHBURN, None)["verdict"], "Unknown")
        self.assertEqual(physics.check(None, ASHBURN, 12)["verdict"], "Unknown")


if __name__ == "__main__":
    unittest.main()
