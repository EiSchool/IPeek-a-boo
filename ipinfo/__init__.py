"""ipinfo - the building blocks of IPeek-a-Boo, an IP geolocation tool and
network mapper by team We Don't Byte.

Modules
-------
api        Calls the public REST APIs (ipify, ipapi.co, ip-api.com, ipwho.is).
analysis   Offline facts about an address using Python's `ipaddress` module.
display    Everything the user sees: banner, menu, colored tables, prompts.
export     Saves results to JSON or CSV files.
maps       Builds "Where am I?" Google Maps / OpenStreetMap links.
history    Remembers the last public IP for the "Your IP changed!" alert.
trail      Ghost Trail: runs traceroute, parses it, geolocates every hop.   (v2.0)
physics    The speed-of-light lie detector.                                 (v2.0)
seance     Asks every API about one IP and judges the answers.             (v2.0)
twins      Compares the IPv4 and IPv6 addresses (IPv6 leak check).          (v2.0)
dashboard  The Haunted Map HTML dashboard.                                  (v2.0)
webex      Posts reports to a Webex Teams space.                            (v2.0)

`app.py` in the project root ties these together into the menu program.
"""

__version__ = "2.0.0"
