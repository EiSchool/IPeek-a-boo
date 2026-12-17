"""Ghost Trail: follow the route packets take to a host and map every hop.

1. run_traceroute()  runs the system's own tool (tracert on Windows,
                     traceroute on Linux/macOS) - no admin rights needed
2. parse_traceroute() turns its text output into a list of hops
3. build_trail()     geolocates the public hops, measures the distance of each
                     leg, notes every hand-off between networks (ASNs) and runs
                     the speed-of-light check (physics.py) on every hop
"""

import ipaddress
import platform
import re
import subprocess

from ipinfo import physics

RTT_PATTERN = re.compile(r"(<)?(\d+(?:\.\d+)?)\s*ms")
TRACE_TIMEOUT = 180  # seconds; a 30-hop trace with silent hops can take a while


class TraceFailed(Exception):
    """Raised when the traceroute tool is missing, times out or finds nothing."""


def trace_command(target, max_hops=30, system=None):
    """Return the traceroute command for this operating system as a list."""
    system = system or platform.system()
    if system == "Windows":
        # -d: no DNS names (faster)  -h: max hops  -w: wait 1000 ms per probe
        return ["tracert", "-d", "-h", str(max_hops), "-w", "1000", target]
    # -n: no DNS names  -q 3: three probes  -w 2: wait 2 s  -m: max hops
    return ["traceroute", "-n", "-q", "3", "-w", "2", "-m", str(max_hops), target]


def run_traceroute(target, max_hops=30, runner=subprocess.run):
    """Run traceroute to `target` and return its text output."""
    command = trace_command(target, max_hops)
    try:
        done = runner(command, capture_output=True, text=True, timeout=TRACE_TIMEOUT)
    except FileNotFoundError as err:
        raise TraceFailed(f"'{command[0]}' is not installed on this computer") from err
    except subprocess.TimeoutExpired as err:
        raise TraceFailed(f"The trace took longer than {TRACE_TIMEOUT}s and was stopped") from err
    if not parse_traceroute(done.stdout):
        reason = (done.stderr or done.stdout or "no output").strip().splitlines()[0]
        raise TraceFailed(f"Could not trace {target}: {reason}")
    return done.stdout


PING_PATTERN = re.compile(r"time\s*([=<])\s*(\d+(?:\.\d+)?)\s*ms")


def ping_ms(target, count=3, system=None, runner=subprocess.run):
    """Ping `target` and return the fastest reply in ms, or None if it never answered."""
    system = system or platform.system()
    flag = "-n" if system == "Windows" else "-c"
    try:
        done = runner(["ping", flag, str(count), target],
                      capture_output=True, text=True, timeout=30)
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    times = [1.0 if sign == "<" else float(value)
             for sign, value in PING_PATTERN.findall(done.stdout)]
    return min(times) if times else None


def _is_ip(token):
    try:
        ipaddress.ip_address(token.strip("()[]"))
        return True
    except ValueError:
        return False


def parse_traceroute(text):
    """Turn tracert/traceroute output into [{"hop", "ip", "rtts", "best_ms"}, ...].

    Works for both formats:
      Windows:  "  9    12 ms    12 ms    13 ms  8.8.8.8"
      Linux:    " 9  8.8.8.8  12.104 ms  11.873 ms  12.311 ms"
    A hop that never answered ("* * *") has ip None and no RTTs. "<1 ms" is
    counted as 1 ms so the lie detector never accuses a hop unfairly.
    """
    hops = []
    for line in text.splitlines():
        parts = line.split()
        if not parts or not parts[0].isdigit():
            continue  # header, blank line or "Trace complete."
        ips = [p.strip("()[]") for p in parts[1:] if _is_ip(p)]
        rtts = [1.0 if less_than else float(value)
                for less_than, value in RTT_PATTERN.findall(line)]
        hops.append({
            "hop": int(parts[0]),
            "ip": ips[0] if ips else None,
            "rtts": rtts,
            "best_ms": min(rtts) if rtts else None,
        })
    return hops


def _kind(ip):
    if ip is None:
        return "silent"
    return "public" if ipaddress.ip_address(ip).is_global else "private"


def build_trail(hops, geolocate):
    """Add location, distance, network hand-offs and the physics verdict to each hop.

    `geolocate` is a function that takes a list of public IPs and returns
    {ip: details dict}, normally api.get_batch_details.

    The origin for the speed-of-light check is the first public hop: the
    ISP's own router, which is the closest known place to the user that has
    a location. Returns (hops, summary).
    """
    public = [h["ip"] for h in hops if _kind(h["ip"]) == "public"]
    places = geolocate(public) if public else {}

    trail, origin, previous, last_asn = [], None, None, None
    for hop in hops:
        row = dict(hop, kind=_kind(hop["ip"]), place=places.get(hop["ip"]),
                   leg_km=None, new_network=False)
        place = row["place"]
        if physics.has_coordinates(place):
            if origin is None:
                origin = place
            if previous is not None:
                row["leg_km"] = round(physics.distance_km(previous, place))
            previous = place
            row["new_network"] = last_asn is not None and place.get("asn") != last_asn
            last_asn = place.get("asn")
        row["physics"] = physics.check(origin, place, hop["best_ms"])
        trail.append(row)
    return trail, summarize(trail)


def collapse_silent(trail, minimum=3):
    """For display: replace a run of `minimum` or more silent hops with one row.

    Many routers (and some targets, like 1.1.1.1) never answer traceroute, so
    a trace can end with 20 rows of "* * *". The row keeps "hop" as a label
    such as "10-30" and adds "silent_count".
    """
    rows, run = [], []

    def flush():
        if len(run) >= minimum:
            rows.append(dict(run[0], hop=f"{run[0]['hop']}-{run[-1]['hop']}",
                             silent_count=len(run)))
        else:
            rows.extend(run)
        run.clear()

    for hop in trail:
        if hop["kind"] == "silent":
            run.append(hop)
            continue
        flush()
        rows.append(hop)
    flush()
    return rows


def summarize(trail):
    """Totals for the dashboard, the screen and the Webex report."""
    located = [h for h in trail if h["place"]]
    countries, networks = [], {}
    for hop in located:
        country = hop["place"].get("country")
        if country and country not in countries:
            countries.append(country)
        asn = hop["place"].get("asn")
        if asn and asn not in networks:          # one entry per ASN, first name wins
            networks[asn] = hop["place"].get("isp")
    impossible = [h for h in trail if h["physics"]["verdict"] == "Impossible"]
    return {
        "hops": len(trail),
        "answered": sum(1 for h in trail if h["ip"]),
        "private": sum(1 for h in trail if h["kind"] == "private"),
        "located": len(located),
        "trail_km": sum(h["leg_km"] or 0 for h in trail),
        "countries": countries,
        "networks": list(networks.items()),
        "reached": bool(trail) and trail[-1]["ip"] is not None,
        "handoffs": sum(1 for h in trail if h["new_network"]),
        "impossible": len(impossible),
        "first_lie": impossible[0]["hop"] if impossible else None,
        "end_ms": next((h["best_ms"] for h in reversed(trail) if h["best_ms"]), None),
    }
