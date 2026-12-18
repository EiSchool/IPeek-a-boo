"""Tests for the Twin check (ipinfo/twins.py): IPv4 vs IPv6 and the IPv6 leak."""

import unittest

from ipinfo import twins

V4 = {"asn": "AS9299", "isp": "PLDT", "country_code": "PH", "latitude": 14.6, "longitude": 121.0}
V6_SAME = dict(V4)
V6_OTHER = {"asn": "AS4775", "isp": "Globe", "country_code": "PH",
            "latitude": 14.55, "longitude": 121.02}
VPN = {"VPN / proxy / Tor": True}


class TwinTests(unittest.TestCase):

    def test_no_ipv6(self):
        self.assertEqual(twins.compare(V4, None)["Verdict"], "No IPv6 twin")

    def test_same_network(self):
        result = twins.compare(V4, V6_SAME)
        self.assertEqual(result["Verdict"], "Twins")
        self.assertEqual(result["Same network (ASN)"], "Yes")
        self.assertEqual(result["Distance apart"], "0 km")

    def test_different_networks(self):
        self.assertEqual(twins.compare(V4, V6_OTHER)["Verdict"], "Different roads")

    def test_ipv6_leak_behind_vpn(self):
        result = twins.compare(V4, V6_OTHER, VPN)
        self.assertEqual(result["Verdict"], "IPv6 leak")
        self.assertIn("Globe", result["Why"])


if __name__ == "__main__":
    unittest.main()
