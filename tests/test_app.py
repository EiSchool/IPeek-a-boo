"""Integration tests for app.py: the menu actions with the APIs faked, and one
end-to-end run of the real program driven through stdin (offline options only).
"""

import io
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from rich.console import Console

import app
from ipinfo import api, display, history

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DETAILS = {
    "ip": "203.0.113.5", "city": "Manila", "region": "Metro Manila",
    "country": "Philippines", "country_code": "PH", "postal": "1000",
    "latitude": 14.5995, "longitude": 120.9842, "timezone": "Asia/Manila",
    "isp": "Example ISP", "asn": "AS64500", "source": "ipapi.co",
}
FLAGS = {"VPN / proxy / Tor": False, "Hosting / data center": False, "Mobile network": False}


class MenuActionTests(unittest.TestCase):
    """Each menu action, with the network and the screen replaced by fakes."""

    def setUp(self):
        self.screen = io.StringIO()
        self.folder = tempfile.TemporaryDirectory()
        patches = [
            mock.patch.object(display, "console", Console(file=self.screen, width=120)),
            mock.patch.object(history, "HISTORY_FILE",
                              os.path.join(self.folder.name, "last_ip.json")),
            mock.patch.object(api, "get_public_ipv4", return_value="203.0.113.5"),
            mock.patch.object(api, "get_public_ipv6", return_value=None),
            mock.patch.object(api, "get_ip_details", return_value=DETAILS),
            mock.patch.object(api, "get_privacy_check", return_value=FLAGS),
        ]
        for patch in patches:
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.folder.cleanup)

    def test_my_public_ip_has_every_section(self):
        result = app.my_public_ip()
        self.assertEqual(list(result), ["Public addresses", "IP change check",
                                        "Location & provider", "Where am I?",
                                        "Peek-a-Boo check"])
        self.assertEqual(result["IP change check"]["Status"], "First peek")
        self.assertIn("14.5995,120.9842", result["Where am I?"]["Google Maps"])

    def test_second_run_with_new_ip_raises_the_alert(self):
        app.my_public_ip()
        with mock.patch.object(api, "get_public_ipv4", return_value="198.51.100.7"):
            result = app.my_public_ip()
        self.assertEqual(result["IP change check"]["Status"], "CHANGED")
        self.assertIn("BOO! Your IP changed", self.screen.getvalue())

    def test_lookup_private_ip_skips_geolocation(self):
        with mock.patch.object(display, "ask", return_value="192.168.1.1"):
            result = app.lookup_ip()
        self.assertEqual(list(result), ["Address facts"])
        api.get_ip_details.assert_not_called()

    def test_lookup_public_ip_adds_map(self):
        with mock.patch.object(display, "ask", return_value="8.8.8.8"):
            result = app.lookup_ip()
        self.assertIn("Where am I?", result)

    def test_geolocation_failure_is_friendly(self):
        with mock.patch.object(display, "ask", return_value="8.8.8.8"), \
             mock.patch.object(api, "get_ip_details", side_effect=api.LookupFailed("offline")):
            result = app.lookup_ip()
        self.assertNotIn("Location & provider", result)
        self.assertIn("Eek!", self.screen.getvalue())

    def test_subnet_calculator(self):
        with mock.patch.object(display, "ask", return_value="10.0.0.1 255.255.255.0"):
            result = app.subnet_calculator()
        self.assertEqual(result["Subnet calculator"]["Broadcast address"], "10.0.0.255")

    def test_subnet_calculator_rejects_bad_input(self):
        with mock.patch.object(display, "ask", return_value="not a subnet"):
            self.assertIsNone(app.subnet_calculator())

    def test_every_menu_number_works(self):
        menu_keys = {key for key, _, _ in display.MENU}
        self.assertEqual(menu_keys, set(app.ACTIONS) | {"0", "4"})

    def test_twin_check_runs_when_there_is_ipv6(self):
        v6 = dict(DETAILS, ip="2001:db8::1", asn="AS64501", isp="Other ISP")
        with mock.patch.object(api, "get_public_ipv6", return_value="2001:db8::1"), \
             mock.patch.object(api, "get_ip_details", side_effect=[DETAILS, v6]):
            result = app.my_public_ip()
        self.assertEqual(result["Twin check"]["Verdict"], "Different roads")

    # --- Ghost Trail (menu 6) and Seance (menu 7) ---------------------------

    def demo(self, **extra):
        options = app.demo_options({"out": self.folder.name, "open": False, "webex": False})
        options.update(extra)
        return options

    def test_ghost_trail_demo(self):
        result = app.ghost_trail("8.8.8.8", self.demo())
        self.assertEqual(result["Ghost Trail"]["Map lies caught"], 4)
        self.assertIn("Impossible", result["Hops"]["Hop 9"])
        saved = [f for f in os.listdir(self.folder.name) if f.startswith("ghost_trail_")]
        self.assertEqual(len(saved), 1)
        self.assertIn("BOO! The map is lying from hop 6", self.screen.getvalue())

    def test_ghost_trail_rejects_option_like_targets(self):
        for bad in ("-h 1 8.8.8.8", "8.8.8.8; rm -rf /", ""):
            with mock.patch.object(display, "ask", return_value=bad):
                self.assertIsNone(app.ghost_trail(options=self.demo()))

    def test_ghost_trail_trace_failure(self):
        with mock.patch.object(app.trail, "run_traceroute",
                               side_effect=app.trail.TraceFailed("no tracert")):
            self.assertIsNone(app.ghost_trail("8.8.8.8", {"open": False, "webex": False}))
        self.assertIn("no tracert", self.screen.getvalue())

    def test_ghost_trail_still_works_when_geolocation_fails(self):
        def offline(ips):
            raise api.LookupFailed("offline")
        result = app.ghost_trail("8.8.8.8", self.demo(geolocate=offline))
        self.assertEqual(result["Ghost Trail"]["Located"], 0)

    def test_ghost_trail_posts_to_webex(self):
        with mock.patch.dict(os.environ, {"WEBEX_TOKEN": "t", "WEBEX_ROOM_ID": "r"}), \
             mock.patch.object(app.webex, "send", return_value="m1") as send:
            app.ghost_trail("8.8.8.8", self.demo(webex=True))
        token, room, markdown, path = send.call_args.args
        self.assertEqual((token, room), ("t", "r"))
        self.assertIn("4 map lie(s)", markdown)
        self.assertTrue(path.endswith(".html"))

    def test_webex_errors_are_friendly(self):
        with mock.patch.dict(os.environ, {"WEBEX_TOKEN": "t", "WEBEX_ROOM_ID": "r"}), \
             mock.patch.object(app.webex, "send", side_effect=app.webex.WebexFailed("expired")):
            self.assertIsNotNone(app.ghost_trail("8.8.8.8", self.demo(webex=True)))
        self.assertIn("expired", self.screen.getvalue())

    def test_webex_not_set_up(self):
        with mock.patch.dict(os.environ, {"WEBEX_TOKEN": "", "WEBEX_ROOM_ID": ""}):
            app.ghost_trail("8.8.8.8", self.demo(webex=True))
        self.assertIn("Webex is not set up", self.screen.getvalue())

    def test_seance(self):
        answers = [("ipapi.co", dict(DETAILS, city="Makati"), None),
                   ("ip-api.com", dict(DETAILS, latitude=39.03, longitude=-77.5,
                                       city="Ashburn"), None),
                   ("ipwho.is", None, "timed out")]
        app._own_location.clear()
        with mock.patch.object(api, "ask_every_provider", return_value=answers), \
             mock.patch.object(app.trail, "ping_ms", return_value=12.0):
            result = app.seance_lookup("8.8.8.8")
        self.assertEqual(result["Seance"]["Physically impossible"], "ip-api.com")
        self.assertEqual(result["Seance"]["Confidence"], "Low")
        self.assertIn("no answer (timed out)", result["Seance"]["ipwho.is"])

    def test_seance_when_every_api_is_wrong(self):
        far = dict(DETAILS, latitude=39.03, longitude=-77.5, city="Ashburn")
        app._own_location.clear()
        with mock.patch.object(api, "ask_every_provider",
                               return_value=[("ipapi.co", far, None), ("ip-api.com", far, None)]), \
             mock.patch.object(app.trail, "ping_ms", return_value=13.0):
            app.seance_lookup("8.8.8.8")
        self.assertIn("within 1,300 km", self.screen.getvalue())
        self.assertIn("anycast", self.screen.getvalue())

    def test_seance_needs_a_public_ip(self):
        self.assertIsNone(app.seance_lookup("10.1.2.3"))
        self.assertIsNone(app.seance_lookup("not an ip"))


class EndToEndTests(unittest.TestCase):
    """Runs `python app.py` for real, typing menu choices into it like a user would."""

    def test_offline_session(self):
        keystrokes = "\n".join([
            "3", "8.8.8.8",            # analyze an address
            "5", "192.168.1.0/24",     # subnet calculator
            "9",                       # invalid menu choice
            "0",                       # exit
        ]) + "\n"
        env = dict(os.environ, PYTHONIOENCODING="utf-8")
        run = subprocess.run([sys.executable, "app.py"], cwd=ROOT, input=keystrokes,
                             capture_output=True, text=True, encoding="utf-8",
                             env=env, timeout=60)
        self.assertEqual(run.returncode, 0, run.stderr)
        out = run.stdout
        self.assertIn("IPeek-a-Boo", out)               # banner
        self.assertIn("Public", out)                    # 8.8.8.8 analysis
        self.assertIn("192.168.1.255", out)             # broadcast from the calculator
        self.assertIn("Please choose one of the numbers", out)
        self.assertIn("Bye!", out)

    def test_demo_command_builds_the_map(self):
        """What the Jenkins 'Demo map' stage runs: python app.py --demo --no-open --out DIR"""
        env = dict(os.environ, PYTHONIOENCODING="utf-8", WEBEX_TOKEN="", WEBEX_ROOM_ID="")
        with tempfile.TemporaryDirectory() as folder:
            run = subprocess.run([sys.executable, "app.py", "--demo", "--no-open",
                                  "--out", folder], cwd=ROOT, capture_output=True,
                                 text=True, encoding="utf-8", env=env, timeout=60)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(len(os.listdir(folder)), 1)
        self.assertIn("Map lies caught", run.stdout)

    def test_bad_command_line_option(self):
        with mock.patch.object(display, "console", Console(file=io.StringIO())):
            self.assertEqual(app.main(["--seance", "not-an-ip"]), 1)


if __name__ == "__main__":
    unittest.main()
