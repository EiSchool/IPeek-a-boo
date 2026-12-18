"""Tests for Ghost Trail (ipinfo/trail.py): parsing tracert/traceroute output,
running the tool, and building the trail with fake geolocation.

The Windows sample is a real trace to 8.8.8.8 saved in ipinfo/samples/.
"""

import json
import os
import subprocess
import unittest
from unittest import mock

from ipinfo import api, trail

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


WINDOWS_TRACE = read("ipinfo", "samples", "trace_8.8.8.8.txt")
LINUX_TRACE = read("tests", "samples", "traceroute_linux.txt")
PLACES = {d["query"]: api._from_ip_api_com(d)
          for d in json.loads(read("ipinfo", "samples", "geo_8.8.8.8.json"))}


def fake_geolocate(ips):
    return {ip: PLACES[ip] for ip in ips if ip in PLACES}


class ParseTests(unittest.TestCase):

    def test_windows_tracert(self):
        hops = trail.parse_traceroute(WINDOWS_TRACE)
        self.assertEqual(len(hops), 9)
        self.assertEqual(hops[0], {"hop": 1, "ip": "192.168.1.1", "rtts": [2.0, 2.0, 2.0],
                                   "best_ms": 2.0})
        self.assertEqual(hops[3]["rtts"], [52.0, 12.0])      # "*" probe is skipped
        self.assertEqual(hops[-1]["ip"], "8.8.8.8")

    def test_linux_traceroute(self):
        hops = trail.parse_traceroute(LINUX_TRACE)
        self.assertEqual([h["hop"] for h in hops], [1, 2, 3, 4, 5])
        self.assertIsNone(hops[1]["ip"])                     # "* * *"
        self.assertIsNone(hops[1]["best_ms"])
        self.assertEqual(hops[2]["ip"], "203.0.113.9")       # first of two IPs
        self.assertEqual(hops[2]["best_ms"], 4.877)

    def test_less_than_one_ms_counts_as_one(self):
        hops = trail.parse_traceroute("  1    <1 ms    <1 ms    <1 ms  192.168.0.1")
        self.assertEqual(hops[0]["best_ms"], 1.0)

    def test_request_timed_out_line(self):
        hops = trail.parse_traceroute("  4     *        *        *     Request timed out.")
        self.assertEqual(hops, [{"hop": 4, "ip": None, "rtts": [], "best_ms": None}])

    def test_headers_are_ignored(self):
        self.assertEqual(trail.parse_traceroute("Tracing route to x\n\nTrace complete."), [])


class CommandTests(unittest.TestCase):

    def test_windows_and_linux_commands(self):
        self.assertEqual(trail.trace_command("8.8.8.8", 20, "Windows")[:3],
                         ["tracert", "-d", "-h"])
        self.assertEqual(trail.trace_command("8.8.8.8", 20, "Linux")[0], "traceroute")
        self.assertIn("20", trail.trace_command("8.8.8.8", 20, "Darwin"))

    def test_run_returns_output(self):
        runner = mock.Mock(return_value=mock.Mock(stdout=WINDOWS_TRACE, stderr=""))
        self.assertEqual(trail.run_traceroute("8.8.8.8", runner=runner), WINDOWS_TRACE)
        self.assertEqual(runner.call_args.args[0][-1], "8.8.8.8")

    def test_missing_tool(self):
        runner = mock.Mock(side_effect=FileNotFoundError)
        with self.assertRaisesRegex(trail.TraceFailed, "not installed"):
            trail.run_traceroute("8.8.8.8", runner=runner)

    def test_timeout(self):
        runner = mock.Mock(side_effect=subprocess.TimeoutExpired("tracert", 180))
        with self.assertRaisesRegex(trail.TraceFailed, "longer than"):
            trail.run_traceroute("8.8.8.8", runner=runner)

    def test_unknown_host(self):
        runner = mock.Mock(return_value=mock.Mock(
            stdout="", stderr="Unable to resolve target system name nope.invalid."))
        with self.assertRaisesRegex(trail.TraceFailed, "Unable to resolve"):
            trail.run_traceroute("nope.invalid", runner=runner)

    def test_ping(self):
        windows = ("Reply from 8.8.8.8: bytes=32 time=14ms TTL=117\n"
                   "Reply from 8.8.8.8: bytes=32 time=11ms TTL=117\n")
        runner = mock.Mock(return_value=mock.Mock(stdout=windows))
        self.assertEqual(trail.ping_ms("8.8.8.8", system="Windows", runner=runner), 11.0)
        linux = "64 bytes from 1.1.1.1: icmp_seq=1 ttl=57 time=9.84 ms\n"
        runner = mock.Mock(return_value=mock.Mock(stdout=linux))
        self.assertEqual(trail.ping_ms("1.1.1.1", system="Linux", runner=runner), 9.84)
        self.assertEqual(runner.call_args.args[0][:3], ["ping", "-c", "3"])

    def test_ping_without_reply_or_tool(self):
        runner = mock.Mock(return_value=mock.Mock(stdout="Request timed out."))
        self.assertIsNone(trail.ping_ms("8.8.8.8", runner=runner))
        self.assertIsNone(trail.ping_ms("8.8.8.8", runner=mock.Mock(side_effect=FileNotFoundError)))


class BuildTrailTests(unittest.TestCase):

    def setUp(self):
        self.hops, self.summary = trail.build_trail(trail.parse_traceroute(WINDOWS_TRACE),
                                                    fake_geolocate)

    def test_kinds(self):
        self.assertEqual(self.hops[0]["kind"], "private")
        self.assertTrue(all(h["kind"] == "public" for h in self.hops[1:]))

    def test_google_hops_are_caught_lying(self):
        verdicts = [h["physics"]["verdict"] for h in self.hops]
        self.assertEqual(verdicts, ["Unknown"] + ["Plausible"] * 4 + ["Impossible"] * 4)
        self.assertEqual(self.summary["impossible"], 4)
        self.assertEqual(self.summary["first_lie"], 6)

    def test_networks_and_handoff(self):
        self.assertTrue(self.hops[5]["new_network"])          # PLDT -> Google
        self.assertEqual(self.summary["handoffs"], 1)
        self.assertEqual([asn for asn, _ in self.summary["networks"]], ["AS9299", "AS15169"])
        self.assertEqual(self.summary["countries"], ["Philippines", "United States"])

    def test_distances(self):
        self.assertIsNone(self.hops[1]["leg_km"])              # the first located hop
        self.assertGreater(self.hops[5]["leg_km"], 11000)      # Manila -> Mountain View
        self.assertGreater(self.summary["trail_km"], 15000)
        self.assertEqual(self.summary["end_ms"], 12.0)

    def test_only_public_ips_are_geolocated(self):
        geolocate = mock.Mock(return_value={})
        trail.build_trail(trail.parse_traceroute(LINUX_TRACE), geolocate)
        geolocate.assert_called_once_with(["1.1.1.1"])          # the rest are private/test IPs

    def test_target_reached(self):
        self.assertTrue(self.summary["reached"])

    def test_one_network_per_asn_even_with_two_spellings(self):
        places = dict(PLACES)
        places["8.8.8.8"] = dict(PLACES["8.8.8.8"], isp="GOOGLE (AMERICA)")
        _, summary = trail.build_trail(trail.parse_traceroute(WINDOWS_TRACE),
                                       lambda ips: {ip: places[ip] for ip in ips})
        self.assertEqual(summary["networks"],
                         [("AS9299", "Philippine Long Distance Telephone Co."),
                          ("AS15169", "Google LLC")])

    def test_silent_tail_is_collapsed_for_display(self):
        silent = [{"hop": n, "ip": None, "rtts": [], "best_ms": None} for n in range(3, 31)]
        hops, summary = trail.build_trail(
            trail.parse_traceroute(WINDOWS_TRACE)[:2] + silent, fake_geolocate)
        self.assertFalse(summary["reached"])
        rows = trail.collapse_silent(hops)
        self.assertEqual([r["hop"] for r in rows], [1, 2, "3-30"])
        self.assertEqual(rows[-1]["silent_count"], 28)
        self.assertEqual(len(trail.collapse_silent(hops[:4])), 4)   # 2 silent: kept as-is

    def test_no_public_hops_skips_the_api(self):
        geolocate = mock.Mock()
        hops, summary = trail.build_trail([{"hop": 1, "ip": "10.0.0.1", "rtts": [1.0],
                                            "best_ms": 1.0}], geolocate)
        geolocate.assert_not_called()
        self.assertEqual(summary["located"], 0)


if __name__ == "__main__":
    unittest.main()
