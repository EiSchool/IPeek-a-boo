"""Tests for the Haunted Map dashboard (ipinfo/dashboard.py)."""

import json
import os
import re
import tempfile
import unittest

from ipinfo import dashboard, trail
from tests.test_trail import WINDOWS_TRACE, fake_geolocate


def demo_trail():
    return trail.build_trail(trail.parse_traceroute(WINDOWS_TRACE), fake_geolocate)


class DashboardTests(unittest.TestCase):

    def setUp(self):
        self.hops, self.summary = demo_trail()
        self.page = dashboard.build_html("8.8.8.8", self.hops, self.summary, "2026-12-17 21:00")

    def embedded(self, page):
        match = re.search(r'<script id="trail-data" type="application/json">(.*?)</script>',
                          page, re.S)
        return json.loads(match.group(1))

    def test_page_has_title_cards_and_data(self):
        self.assertIn("<title>Ghost Trail to 8.8.8.8 - IPeek-a-Boo</title>", self.page)
        self.assertIn("16,052 km", self.page)
        self.assertIn('class="card lie"><b>4</b>', self.page)
        rows = self.embedded(self.page)["rows"]
        self.assertEqual(len(rows), 9)
        self.assertEqual(rows[-1]["verdict"], "Impossible")

    def test_line_crosses_the_pacific_not_europe(self):
        rows = [r for r in self.embedded(self.page)["rows"] if r["lat"] is not None]
        # Virginia (77 W) is moved to 283 E so the line continues east from Manila.
        self.assertGreater(rows[-1]["lon"], 180)

    def test_api_values_cannot_inject_html(self):
        self.hops[1]["place"] = dict(self.hops[1]["place"], city="</script><script>alert(1)")
        page = dashboard.build_html("<b>x</b>", self.hops, self.summary)
        self.assertNotIn("</script><script>alert(1)", page)
        self.assertIn("&lt;b&gt;x&lt;/b&gt;", page)
        self.assertEqual(self.embedded(page)["rows"][1]["where"].split(",")[0],
                         "</script><script>alert(1)")

    def test_save(self):
        with tempfile.TemporaryDirectory() as folder:
            path = dashboard.save("<html></html>", "google.com/x y", folder)
            self.assertTrue(os.path.basename(path).startswith("ghost_trail_google.com_x_y_"))
            with open(path, encoding="utf-8") as f:
                self.assertEqual(f.read(), "<html></html>")


if __name__ == "__main__":
    unittest.main()
