"""IPeek-a-Boo v2.0 - Ghost Trail edition ("I see your IP - and where it really is!").
DEVASC final project (IT26210), topic 2: IP Geolocation and Network Mapper.
Team We Don't Byte: Tinio, Carpio, Cabuhat, Vidal.

Shows network technicians their public IPv4/IPv6 and where they are, maps the
route to any host hop by hop (Ghost Trail), and checks every location the
geolocation databases give against the speed of light, so a wrong map is
caught instead of trusted. Reports go to a Webex space and to an HTML map.

Run:   python app.py                     the menu
       python app.py --trail 8.8.8.8     one Ghost Trail, then exit
       python app.py --seance 1.1.1.1    one Seance, then exit
       python app.py --demo              replay a real saved trace (no network needed)
Extra: --webex (post the report to Webex), --no-open (don't open the map), --out DIR
Tests: python -m unittest

Each menu action returns a "result" dict (section -> fields) that the user can
save with option 4. See README.md for the full design and how to extend it.
"""

import argparse
import json
import os
import sys
import webbrowser

from ipinfo import (analysis, api, dashboard, display, export, history, maps, seance,
                    trail, twins, webex)

SAMPLES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ipinfo", "samples")
DEMO_TARGET = "8.8.8.8"
MENU_OPTIONS = {"out": export.EXPORT_DIR, "open": None, "webex": None}  # None = ask


def fetch_details(ip=None):
    """Look up and display location/ISP/ASN for `ip`. Returns the details or None."""
    with display.status("Consulting the crystal ball for location and provider..."):
        try:
            details = api.get_ip_details(ip)
        except api.LookupFailed as err:
            display.show_error(str(err))
            return None
    display.show_table("Location & provider", details)
    return details


def show_map(details, results):
    """Add 'Where am I?' map links for `details` to the screen and to `results`."""
    links = maps.map_links(details)
    if links:
        display.show_table("Where am I?", links)
        display.show_info("IP locations are approximate - usually the ISP's city, not your street.")
        results["Where am I?"] = links


def fetch_privacy(ip):
    """Run the Peek-a-Boo check on `ip`. Returns the flags or None.

    This is a bonus section, so a failure is shown as a note, not an error.
    """
    with display.status("Playing peek-a-boo in the dark..."):
        try:
            flags = api.get_privacy_check(ip)
        except api.LookupFailed as err:
            display.show_info(f"Peek-a-Boo check skipped: {err}")
            return None
    display.show_table("Peek-a-Boo check", flags)
    display.show_peekaboo_verdict(flags)
    return flags


def twin_check(ipv6, v4_details, flags):
    """Compare the IPv6 address with the IPv4 one (same network? a VPN leak?)."""
    if not (ipv6 and v4_details):
        return None
    with display.status("Looking for your IPv6 twin..."):
        try:
            v6_details = api.get_ip_details(ipv6)
        except api.LookupFailed as err:
            display.show_info(f"Twin check skipped: {err}")
            return None
    result = twins.compare(v4_details, v6_details, flags)
    display.show_table("Twin check (IPv4 vs IPv6)", result)
    display.show_twins(result)
    return result


def my_public_ip():
    """Menu 1: show this computer's public IPv4 / IPv6 and where it is."""
    with display.status("Summoning your public IP addresses..."):
        try:
            ipv4 = api.get_public_ipv4()
        except api.LookupFailed as err:
            display.show_error(str(err))
            return None
        ipv6 = api.get_public_ipv6()

    addresses = {
        "IPv4": ipv4,
        "IPv6": ipv6 or "Not available (this network has no IPv6)",
    }
    display.show_table("Your public addresses", addresses)
    results = {"Public addresses": addresses}

    change = history.check_and_record(ipv4, ipv6)
    display.show_table("IP change check", change)
    display.show_ip_change(change)
    results["IP change check"] = change

    details = fetch_details(ipv4)
    if details:
        results["Location & provider"] = details
        show_map(details, results)
    flags = fetch_privacy(ipv4)
    if flags:
        results["Peek-a-Boo check"] = flags
    twin = twin_check(ipv6, details, flags)
    if twin:
        results["Twin check"] = twin
    return results


def lookup_ip():
    """Menu 2: analyze any IP the user types in, and geolocate it if it is public."""
    try:
        addr = analysis.parse_ip(display.ask("Enter an IPv4 or IPv6 address"))
    except ValueError as err:
        display.show_error(str(err))
        return None

    facts = analysis.analyze(addr)
    display.show_table("Address facts", facts)
    results = {"Address facts": facts}

    # Private/reserved addresses are not on the internet, so the APIs know nothing about them.
    if not addr.is_global:
        display.show_info("This is not a public address, so it has no geolocation or ISP.")
        return results

    details = fetch_details(str(addr))
    if details:
        results["Location & provider"] = details
        show_map(details, results)
    flags = fetch_privacy(str(addr))
    if flags:
        results["Peek-a-Boo check"] = flags
    return results


def analyze_offline():
    """Menu 3: show address facts only - no internet needed."""
    try:
        addr = analysis.parse_ip(display.ask("Enter an IPv4 or IPv6 address"))
    except ValueError as err:
        display.show_error(str(err))
        return None
    facts = analysis.analyze(addr)
    display.show_table("Address facts", facts)
    return {"Address facts": facts}


def subnet_calculator():
    """Menu 5: network, mask, broadcast and host range of a subnet - no internet needed."""
    try:
        net = analysis.parse_network(
            display.ask("Enter a network (e.g. 192.168.1.0/24 or 10.0.0.1 255.0.0.0)"))
    except ValueError as err:
        display.show_error(str(err))
        return None
    facts = analysis.subnet_info(net)
    display.show_table("Subnet calculator", facts)
    return {"Subnet calculator": facts}


# --------------------------------------------------------------------------
# v2.0: Ghost Trail and Seance
# --------------------------------------------------------------------------

def _wants(options, key, question):
    """options[key] is True/False on the command line, None in the menu (then ask)."""
    if options.get(key) is None:
        return display.confirm(question)
    return options[key]


def send_to_webex(markdown, file_path, options):
    """Post a report to the Webex space if the user wants it and it is set up."""
    config = webex.settings()
    if config is None:
        if options.get("webex"):
            display.show_error("Webex is not set up: set WEBEX_TOKEN and WEBEX_ROOM_ID.")
        return None
    if not _wants(options, "webex", "Post this report to your Webex space?"):
        return None
    try:
        message_id = webex.send(*config, markdown, file_path)
    except webex.WebexFailed as err:
        display.show_error(str(err))
        return None
    display.show_success("Report posted to Webex.")
    return message_id


def trail_result(target, hops, summary):
    """Turn a trail into the {section: {field: value}} shape export.py saves."""
    overview = {
        "Target": target,
        "Hops": summary["hops"],
        "Answered": summary["answered"],
        "Located": summary["located"],
        "Claimed trail length (km)": summary["trail_km"],
        "Countries": ", ".join(summary["countries"]),
        "Networks": ", ".join(f"{a} {i}" for a, i in summary["networks"]),
        "Network hand-offs": summary["handoffs"],
        "Map lies caught": summary["impossible"],
    }
    rows = {}
    for hop in hops:
        place = hop["place"] or {}
        where = ", ".join(p for p in (place.get("city"), place.get("country_code")) if p)
        rows[f"Hop {hop['hop']}"] = (f"{hop['ip'] or '*'} | {where or hop['kind']} | "
                                     f"{hop['best_ms']} ms | {hop['physics']['verdict']}")
    return {"Ghost Trail": overview, "Hops": rows}


def ghost_trail(target=None, options=None):
    """Menu 6: trace the route to a host, map every hop and catch lying locations."""
    options = options or MENU_OPTIONS
    target = (target or display.ask("Host or IP to trace (e.g. 8.8.8.8 or google.com)")).strip()
    # The target is passed to tracert/traceroute, so allow only a host name or an IP
    # (no spaces, no shell characters, and no leading "-" that would look like an option).
    if (not target or target.startswith("-")
            or any(c.isspace() or c in ";&|<>`$\"'" for c in target)):
        display.show_error("Please type one host name or IP address.")
        return None

    with display.status(f"Following the ghost's footsteps to {target} (up to a minute)..."):
        try:
            output = options.get("trace_output") or trail.run_traceroute(target)
        except trail.TraceFailed as err:
            display.show_error(str(err))
            return None
    hops = trail.parse_traceroute(output)

    geolocate = options.get("geolocate") or api.get_batch_details
    with display.status("Asking ip-api.com where every hop lives..."):
        try:
            hops, summary = trail.build_trail(hops, geolocate)
        except api.LookupFailed as err:
            display.show_error(f"Could not locate the hops: {err}")
            hops, summary = trail.build_trail(hops, lambda ips: {})

    display.show_trail(target, hops)
    display.show_trail_summary(summary)

    page = dashboard.build_html(target, hops, summary)
    path = dashboard.save(page, target, folder=options.get("out", export.EXPORT_DIR))
    display.show_success(f"Haunted Map saved to {path}")
    if _wants(options, "open", "Open the Haunted Map in your browser?"):
        webbrowser.open("file://" + os.path.abspath(path))
    send_to_webex(webex.trail_report(target, summary), path, options)
    return trail_result(target, hops, summary)


_own_location = {}


def own_location():
    """Where this computer is (its public IP's location), looked up once per run."""
    if "details" not in _own_location:
        try:
            _own_location["details"] = api.get_ip_details()
        except api.LookupFailed:
            _own_location["details"] = None
    return _own_location["details"]


def seance_lookup(ip=None, options=None):
    """Menu 7: ask all three geolocation APIs, then let physics judge them."""
    try:
        addr = analysis.parse_ip(ip or display.ask("IP address for the seance"))
    except ValueError as err:
        display.show_error(str(err))
        return None
    if not addr.is_global:
        display.show_info("The spirits only know public addresses.")
        return None

    with display.status("Lighting the candles: asking ipapi.co, ip-api.com and ipwho.is..."):
        answers = api.ask_every_provider(str(addr))
    with display.status("Timing its reply with ping..."):
        rtt = trail.ping_ms(str(addr))
        origin = own_location()
    rows, verdict = seance.hold(answers, origin, rtt)
    display.show_seance(str(addr), rows, verdict, rtt)
    if origin is None:
        display.show_info("Our own location is unknown, so the speed-of-light check was skipped.")

    said = {}
    for row in rows:
        if row["details"]:
            said[row["source"]] = ", ".join(
                p for p in (row["details"].get("city"), row["details"].get("country_code")) if p)
        else:
            said[row["source"]] = f"no answer ({row['error']})"
    return {"Seance": {"IP": str(addr), "Fastest ping (ms)": rtt, **said,
                       "Spread (km)": verdict["spread_km"],
                       "Confidence": verdict["confidence"],
                       "Physically impossible": ", ".join(verdict["liars"]) or "none"}}


def demo_options(options):
    """Options that replay the real trace to 8.8.8.8 saved in ipinfo/samples/."""
    with open(os.path.join(SAMPLES, "trace_8.8.8.8.txt"), encoding="utf-8") as f:
        output = f.read()
    with open(os.path.join(SAMPLES, "geo_8.8.8.8.json"), encoding="utf-8") as f:
        places = [api._from_ip_api_com(d) for d in json.load(f)]
    lookup = {p["ip"]: p for p in places}
    return dict(options, trace_output=output,
                geolocate=lambda ips: {ip: lookup[ip] for ip in ips if ip in lookup})


def save_last(last_result):
    """Menu 4: save the most recent result to exports/."""
    if not last_result:
        display.show_info("Nothing to save yet - run another option first.")
        return
    fmt = display.ask("File format", choices=list(export.FORMATS), default="json")
    path = export.save_results(last_result, fmt)
    display.show_success(f"Saved to {path}")


# Menu number -> function. Add new features here (and to display.MENU).
ACTIONS = {
    "1": my_public_ip,
    "2": lookup_ip,
    "3": analyze_offline,
    "5": subnet_calculator,
    "6": ghost_trail,
    "7": seance_lookup,
}


def menu():
    last_result = None
    while True:
        display.show_menu()
        choice = display.ask("Choose an option").strip().lower()
        if choice in ("0", "q", "quit", "exit"):
            break
        if choice == "4":
            save_last(last_result)
            continue
        action = ACTIONS.get(choice)
        if action is None:
            display.show_error("Please choose one of the numbers in the menu.")
            continue
        result = action()
        if result:
            last_result = result
    display.show_goodbye()


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="app.py", description="IPeek-a-Boo: IP geolocation and Ghost Trail network mapper")
    run_once = parser.add_mutually_exclusive_group()
    run_once.add_argument("--trail", metavar="HOST", help="map the route to HOST, then exit")
    run_once.add_argument("--seance", metavar="IP", help="ask all APIs about IP, then exit")
    run_once.add_argument("--demo", action="store_true",
                          help="replay the saved real trace to 8.8.8.8 (works offline)")
    parser.add_argument("--webex", action="store_true",
                        help="post the Ghost Trail report to Webex (needs WEBEX_TOKEN, "
                             "WEBEX_ROOM_ID)")
    parser.add_argument("--no-open", action="store_true", help="don't open the map in a browser")
    parser.add_argument("--out", default=export.EXPORT_DIR, help="folder for the HTML map")
    return parser.parse_args(argv)


def main(argv=None):
    """Returns the exit code: 0 = done, 1 = the one-off command failed."""
    args = parse_args(argv)
    display.show_banner()
    if not (args.trail or args.seance or args.demo):
        menu()
        return 0
    options = {"out": args.out, "open": not args.no_open, "webex": args.webex}
    if args.demo:
        result = ghost_trail(DEMO_TARGET, demo_options(options))
    elif args.trail:
        result = ghost_trail(args.trail, options)
    else:
        result = seance_lookup(args.seance, options)
    return 0 if result else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print()
        display.show_goodbye()
