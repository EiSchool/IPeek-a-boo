"""Everything the user sees: banner, menu, colored tables, prompts and messages.

Uses the `rich` library for colors and tables. Keeping all output here means
the look of the app can change without touching the API or analysis code.

Theme: Halloween. To re-skin the whole app, change only the five colors below.
"""

from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.table import Table

from ipinfo import physics
from ipinfo.trail import collapse_silent

console = Console()

# --- Halloween palette -------------------------------------------------------
PUMPKIN = "#ff7518"   # borders, titles, menu numbers
WITCH = "#b07cff"     # headers, info messages, spinners' text
SLIME = "#7fff00"     # values and success messages
BONE = "#f5f0e1"      # field names
BLOOD = "#ff2e2e"     # errors and "Yes" flags

PUMPKIN_ART = r"""      ,(
   .-'-'-.
  / /\ /\ \
 |    ^    |
  \ \/\/\/ /
   '-...-'"""

# Friendly names for the keys returned by api.get_ip_details().
LABELS = {
    "ip": "IP address",
    "city": "City",
    "region": "Region / State",
    "country": "Country",
    "country_code": "Country code",
    "postal": "Postal code",
    "latitude": "Latitude",
    "longitude": "Longitude",
    "timezone": "Time zone",
    "isp": "ISP / Organization",
    "asn": "ASN",
    "source": "Data source",
}

MENU = [
    ("1", "Show my public IP information", "unmask yourself"),
    ("2", "Look up any IP address", "hunt a stranger"),
    ("3", "Analyze an IP address (offline)", "read its bones"),
    ("4", "Save last result to a file", "bury it in exports/"),
    ("5", "Subnet / CIDR calculator", "carve up the graveyard"),
    ("6", "Ghost Trail: map the route to a host", "follow the footprints"),
    ("7", "Seance: ask 3 APIs + the speed of light", "summon a second opinion"),
    ("0", "Exit", "flee into the night"),
]

VERDICT_STYLE = {"Plausible": SLIME, "Impossible": f"bold {BLOOD}", "Unknown": "dim"}


def show_banner():
    console.print(Panel.fit(
        f"[{PUMPKIN}]{PUMPKIN_ART}[/]\n\n"
        f"[bold {PUMPKIN}]IPeek-a-Boo[/]  "
        f"[italic {WITCH}]I see your IP - and where it really is![/]\n"
        f"[{BONE}]IPv4 / IPv6 - Geolocation - Ghost Trail network mapper[/]\n"
        f"[dim]by team We Don't Byte  -  v2.0 Ghost Trail edition[/]",
        border_style=PUMPKIN,
    ))


def show_menu():
    console.print()
    for key, text, hint in MENU:
        console.print(f"  [bold {PUMPKIN}]{key}[/]  [{BONE}]{text}[/]  [dim italic]({hint})[/]")
    console.print()


def status(message):
    """Spinner shown while waiting for an API, e.g. `with display.status("..."):`."""
    return console.status(f"[{WITCH}]{message}[/]", spinner_style=PUMPKIN)


def show_table(title, fields):
    """Print a two-column table of field -> value. Missing values show as n/a."""
    table = Table(title=title, title_style=f"bold {PUMPKIN}", border_style=PUMPKIN,
                  show_header=True, header_style=f"bold {WITCH}")
    table.add_column("Field", style=f"bold {BONE}")
    table.add_column("Value", style=SLIME, overflow="fold")  # wrap long values
    for key, value in fields.items():
        label = LABELS.get(key, key)
        if isinstance(value, bool):
            shown = f"[bold {BLOOD}]Yes[/]" if value else "No"
        elif value in (None, ""):
            shown = "[dim]n/a[/]"
        else:
            shown = escape(str(value))
        table.add_row(label, shown)
    console.print(table)


def show_peekaboo_verdict(flags):
    """Print a spooky one-line verdict for the flags from api.get_privacy_check()."""
    if flags["VPN / proxy / Tor"]:
        console.print(f"[bold {BLOOD}]BOO! Nice mask... but we still see you.[/] "
                      f"[{BONE}]ip-api.com lists this IP as a VPN, proxy or Tor exit.[/]")
    if flags["Hosting / data center"]:
        console.print(f"[{WITCH}]This IP haunts a data center (cloud/hosting), "
                      "not a home or office.[/]")
    if flags["Mobile network"]:
        console.print(f"[{WITCH}]This IP roams the night on a mobile/cellular network.[/]")
    if not any(flags.values()):
        console.print(f"[{SLIME}]No ghosts here - looks like a regular "
                      "home/office connection.[/]")


def show_ip_change(change):
    """Print a one-line verdict for the dict from history.check_and_record()."""
    status = change["Status"]
    if status == "CHANGED":
        console.print(f"[bold {BLOOD}]BOO! Your IP changed since the last peek[/] "
                      f"[{BONE}]({escape(change['Changed'])}). A new DHCP lease, a VPN "
                      "or a different network?[/]")
    elif status == "Unchanged":
        console.print(f"[{SLIME}]Same IP as last time - nothing has crept in.[/]")
    else:
        console.print(f"[{WITCH}]First peek recorded. Next time we'll tell you "
                      "if your IP changed.[/]")


def ask(question, choices=None, default=None):
    """Ask the user for input. With `choices`, keeps asking until one is picked."""
    return Prompt.ask(f"[bold {PUMPKIN}]{question}[/]", choices=choices, default=default)


def show_error(message):
    console.print(f"[bold {BLOOD}]Eek![/] [{BONE}]{escape(message)}[/]")


def show_info(message):
    console.print(f"[{WITCH}]{escape(message)}[/]")


def show_success(message):
    console.print(f"[bold {SLIME}]{escape(message)}[/]")


def confirm(question, default=False):
    """Ask a yes/no question."""
    return Confirm.ask(f"[bold {PUMPKIN}]{question}[/]", default=default)


def show_goodbye():
    console.print(f"[bold {PUMPKIN}]Bye! The ghosts will stop peeking now.[/]")


# --- v2.0: Ghost Trail, Seance and Twin check ---------------------------------

def _physics_text(check):
    """One short line for a speed-of-light result."""
    if check["verdict"] == "Impossible":
        return (f"MAP LIE: claims {check['claimed_km']:,} km, "
                f"reply allows {check['reach_km']:,} km")
    if check["verdict"] == "Plausible":
        return f"OK (within {check['reach_km']:,} km)"
    return "-"


def _place_text(place):
    if not place:
        return "-"
    return ", ".join(p for p in (place.get("city"), place.get("country_code")) if p) or "?"


def show_trail(target, trail):
    """The hop-by-hop table of a Ghost Trail."""
    table = Table(title=f"Ghost Trail to {target}", title_style=f"bold {PUMPKIN}",
                  border_style=PUMPKIN, header_style=f"bold {WITCH}")
    for column in ("Hop", "IP address", "Database says", "Network", "Best RTT",
                   "Speed-of-light check"):
        table.add_column(column, overflow="fold",
                         no_wrap=column in ("Hop", "IP address", "Best RTT"))
    for hop in collapse_silent(trail):
        if hop.get("silent_count"):
            check = f"[dim]{hop['silent_count']} hops did not reply[/]"
        elif hop["kind"] == "silent":
            check = "[dim]no reply[/]"
        elif hop["kind"] == "private":
            check = "[dim]private address[/]"
        else:
            verdict = hop["physics"]["verdict"]
            check = f"[{VERDICT_STYLE[verdict]}]{escape(_physics_text(hop['physics']))}[/]"
        place = hop["place"] or {}
        network = escape(" ".join(p for p in (place.get("asn"), place.get("isp")) if p) or "-")
        if hop["new_network"]:
            network = f"[bold {WITCH}]>> {network}[/]"
        table.add_row(str(hop["hop"]), escape(hop["ip"] or "*"), escape(_place_text(place)),
                      network, "-" if hop["best_ms"] is None else f"{hop['best_ms']:g} ms",
                      check)
    console.print(table)
    console.print(f"[dim]{TRAIL_NOTE}[/]")


TRAIL_NOTE = (">> = hand-off to a new network (ASN). Light in fiber covers about 200 km "
              "per ms, so a reply time limits how far away a router can be.")


def show_trail_summary(summary):
    """The totals under the trail table, and the verdict."""
    show_table("Trail summary", {
        "Hops (answered / total)": f"{summary['answered']} / {summary['hops']}",
        "Target answered": "Yes" if summary["reached"] else "No (it ignores traceroute)",
        "Located on the map": summary["located"],
        "Claimed trail length": f"{summary['trail_km']:,} km",
        "Countries": ", ".join(summary["countries"]) or None,
        "Networks (ASNs)": ", ".join(f"{a} {i}" for a, i in summary["networks"]) or None,
        "Network hand-offs": summary["handoffs"],
        "Map lies caught": summary["impossible"],
    })
    if summary["impossible"]:
        console.print(f"[bold {BLOOD}]BOO! The map is lying from hop {summary['first_lie']} on.[/] "
                      f"[{BONE}]Those routers answered faster than light could reach the place "
                      "the database names - they are much closer (anycast or a head-office "
                      "address).[/]")
    elif summary["located"]:
        console.print(f"[{SLIME}]Every location on this trail is physically possible.[/]")


def show_seance(ip, rows, verdict, rtt_ms):
    """What each API said about `ip`, and which answers physics allows."""
    table = Table(title=f"Seance for {ip}", title_style=f"bold {PUMPKIN}",
                  border_style=PUMPKIN, header_style=f"bold {WITCH}")
    for column in ("Spirit (API)", "Says it is in", "Coordinates", "Speed-of-light check"):
        table.add_column(column, overflow="fold")
    for row in rows:
        details = row["details"]
        if not details:
            table.add_row(row["source"], f"[dim]no answer: {escape(row['error'] or '')}[/]",
                          "-", "-")
            continue
        coords = (f"{float(details['latitude']):.2f}, {float(details['longitude']):.2f}"
                  if details.get("latitude") is not None else "-")
        check = row["physics"]
        shown = (f"[{VERDICT_STYLE[check['verdict']]}]{escape(_physics_text(check))}[/]"
                 if check else "[dim]not checked[/]")
        table.add_row(row["source"], escape(_place_text(details)), coords, shown)
    console.print(table)
    rtt = f"{rtt_ms:g} ms" if rtt_ms is not None else "no reply to ping"
    console.print(f"[{BONE}]Fastest ping: {rtt}.  The spirits are up to "
                  f"{verdict['spread_km']:,} km apart: confidence [bold]{verdict['confidence']}"
                  "[/].[/]")
    if verdict["liars"]:
        console.print(f"[bold {BLOOD}]BOO! Physics says {', '.join(verdict['liars'])} "
                      "cannot be right.[/]")
        if not verdict["truthful"]:
            console.print(f"[{BONE}]Every database is wrong for you: the server that answered "
                          f"is within {round(physics.max_reach_km(rtt_ms)):,} km. "
                          "This is typical of anycast "
                          "addresses, where the same IP lives in many cities at once.[/]")
    if verdict["truthful"]:
        console.print(f"[{SLIME}]Physically possible: {', '.join(verdict['truthful'])}.[/]")


def show_twins(result):
    """One-line verdict for twins.compare()."""
    colors = {"Twins": SLIME, "Different roads": WITCH, "IPv6 leak": f"bold {BLOOD}",
              "No IPv6 twin": WITCH}
    console.print(f"[{colors[result['Verdict']]}]Twin check: {result['Verdict']}.[/] "
                  f"[{BONE}]{escape(result['Why'])}[/]")
