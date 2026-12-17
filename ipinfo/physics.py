"""The speed-of-light lie detector.

Geolocation databases sometimes put an IP address in the wrong place (anycast
addresses, a company's head office instead of the real server, old records).
Physics can catch them: a packet cannot travel faster than light in fiber,
which is about 200 km per millisecond (roughly 2/3 of the speed of light in a
vacuum). So a reply that came back in `rtt` milliseconds can only have come
from at most rtt / 2 * 200 km away.

If a database says a router is 13,000 km away but it answered in 12 ms, the
database is wrong - the router must be within 1,200 km. No API key, no
guessing: just distance and time.
"""

import math

EARTH_RADIUS_KM = 6371.0
FIBER_KM_PER_MS = 200.0   # light in optical fiber travels about 200 km in 1 ms
GRACE_KM = 100.0          # our own location is only known to the ISP's city


def _lat_lon(place):
    """Return (lat, lon) as floats from a details dict or a (lat, lon) pair, or None."""
    if place is None:
        return None
    if isinstance(place, dict):
        lat, lon = place.get("latitude"), place.get("longitude")
    else:
        lat, lon = place
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    return lat, lon


def has_coordinates(place):
    """True if `place` has a usable latitude and longitude."""
    return _lat_lon(place) is not None


def distance_km(a, b):
    """Great-circle distance in km between two places (haversine formula), or None."""
    a, b = _lat_lon(a), _lat_lon(b)
    if a is None or b is None:
        return None
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(h))


def min_rtt_ms(km):
    """The fastest possible round trip (there and back) over `km` of fiber."""
    return 2 * km / FIBER_KM_PER_MS


def max_reach_km(rtt_ms):
    """The farthest a device can be if it answered in `rtt_ms` milliseconds."""
    return rtt_ms / 2 * FIBER_KM_PER_MS


def check(origin, claimed, rtt_ms):
    """Compare where a database says an IP is with how fast it really answered.

    origin   where we are (details dict or (lat, lon))
    claimed  where the database says the IP is (details dict or (lat, lon))
    rtt_ms   the fastest measured round-trip time in ms, or None

    Returns a dict:
      verdict      "Plausible", "Impossible" or "Unknown"
      claimed_km   distance from us to the claimed place
      reach_km     the farthest the IP can really be (from the RTT)
      min_rtt_ms   the fastest possible RTT to the claimed place
    """
    km = distance_km(origin, claimed)
    if km is None or rtt_ms is None:
        return {"verdict": "Unknown", "claimed_km": km, "reach_km": None, "min_rtt_ms": None}
    reach = max_reach_km(rtt_ms)
    verdict = "Impossible" if km > reach + GRACE_KM else "Plausible"
    return {
        "verdict": verdict,
        "claimed_km": round(km),
        "reach_km": round(reach),
        "min_rtt_ms": round(min_rtt_ms(km), 1),
    }
