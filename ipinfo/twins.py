"""Twin check: do this computer's IPv4 and IPv6 addresses tell the same story?

On a normal dual-stack connection both addresses belong to the same ISP (same
ASN) and the same area. When they don't, something is going on:

* IPv4 goes through a VPN but IPv6 doesn't -> an IPv6 leak: websites that
  use IPv6 still see the real ISP, even though the VPN is on
* the two belong to different networks    -> a tunnel, a second line or
  a carrier that routes IPv6 separately
"""

from ipinfo import physics


def compare(v4, v6, v4_flags=None):
    """Compare the details dicts of the IPv4 and IPv6 addresses.

    v4_flags is the Peek-a-Boo result for the IPv4 address (to spot VPN leaks).
    Returns a dict ready for display.show_table(); its "Verdict" key is one of
    "No IPv6 twin", "Twins", "Different roads" or "IPv6 leak".
    """
    if not v6:
        return {"Verdict": "No IPv6 twin",
                "Why": "This network has no public IPv6, so only IPv4 is used."}

    same_asn = bool(v4.get("asn")) and v4.get("asn") == v6.get("asn")
    same_country = v4.get("country_code") == v6.get("country_code")
    km = physics.distance_km(v4, v6)
    on_vpn = bool(v4_flags and v4_flags.get("VPN / proxy / Tor"))

    if on_vpn and not same_asn:
        verdict = "IPv6 leak"
        why = (f"IPv4 hides behind a VPN/proxy, but IPv6 still shows "
               f"{v6.get('isp') or 'your real ISP'}.")
    elif same_asn:
        verdict = "Twins"
        why = "Both addresses come from the same network."
    else:
        verdict = "Different roads"
        why = "IPv4 and IPv6 leave through different networks (a tunnel or a second line?)."

    return {
        "IPv4 network": f"{v4.get('asn') or '?'} {v4.get('isp') or ''}".strip(),
        "IPv6 network": f"{v6.get('asn') or '?'} {v6.get('isp') or ''}".strip(),
        "Same network (ASN)": "Yes" if same_asn else "No",
        "Same country": "Yes" if same_country else "No",
        "Distance apart": f"{round(km):,} km" if km is not None else None,
        "Verdict": verdict,
        "Why": why,
    }
