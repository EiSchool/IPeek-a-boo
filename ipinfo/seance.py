"""The Seance: ask every geolocation "spirit" (API) where an IP lives, then let
physics decide which of them could be telling the truth.

Different databases often disagree about the same address. Instead of trusting
whichever API answers first, the Seance:

1. asks all three APIs (api.ask_every_provider)
2. measures how far apart their answers are (the "spread")
3. gives a confidence level: High (within 50 km), Medium (within 500 km) or Low
4. if we pinged the IP, runs the speed-of-light check on each answer, so an
   answer that is physically impossible is called out by name
"""

from itertools import combinations

from ipinfo import physics

HIGH_KM = 50     # answers this close together are basically the same city
MEDIUM_KM = 500  # same region / neighbouring cities


def spread_km(places):
    """The largest distance in km between any two of the places (0 for one place)."""
    distances = [physics.distance_km(a, b) for a, b in combinations(places, 2)]
    return round(max(distances)) if distances else 0


def confidence(spread, answers):
    """Turn the spread between answers into a confidence level."""
    if answers < 2:
        return "Not enough answers"
    if spread <= HIGH_KM:
        return "High"
    if spread <= MEDIUM_KM:
        return "Medium"
    return "Low"


def hold(answers, origin=None, rtt_ms=None):
    """Judge the answers from api.ask_every_provider().

    origin   our own location (details dict), for the speed-of-light check
    rtt_ms   fastest ping time to the IP, or None if it did not answer pings

    Returns (rows, verdict):
      rows     one dict per provider: source, place, physics verdict or error
      verdict  {"answers", "spread_km", "confidence", "truthful", "liars"}
    """
    rows, located = [], []
    for source, details, error in answers:
        row = {"source": source, "details": details, "error": error, "physics": None}
        if details and physics.has_coordinates(details):
            located.append(details)
            if origin is not None:
                row["physics"] = physics.check(origin, details, rtt_ms)
        rows.append(row)

    spread = spread_km(located)
    judged = [r for r in rows if r["physics"]]
    return rows, {
        "answers": len(located),
        "spread_km": spread,
        "confidence": confidence(spread, len(located)),
        "truthful": [r["source"] for r in judged if r["physics"]["verdict"] == "Plausible"],
        "liars": [r["source"] for r in judged if r["physics"]["verdict"] == "Impossible"],
    }
