"""The Haunted Map: an HTML dashboard of a Ghost Trail.

Builds one self-contained .html file (saved in exports/) that opens in any
browser: summary cards, a world map with every located hop (Leaflet +
OpenStreetMap/CARTO tiles) and the full hop table with the physics verdicts.
For the hops the speed-of-light check caught, the map also draws the circle
they must really be inside.

No web server is needed. Only the map tiles (Esri's free dark gray basemap)
and the Leaflet library come from the internet; the table and cards work
offline too.
"""

import html
import json
import os
import re
from datetime import datetime

from ipinfo import physics
from ipinfo import trail as trail_module

EXPORT_DIR = "exports"


def _unwrap(points):
    """Shift longitudes by 360 degrees so a line never jumps across the whole map.

    Manila (121 E) to Virginia (77 W) should cross the Pacific, not Europe.
    """
    unwrapped, last = [], None
    for lat, lon in points:
        if last is not None:
            while lon - last > 180:
                lon -= 360
            while lon - last < -180:
                lon += 360
        unwrapped.append((lat, lon))
        last = lon
    return unwrapped


def _rows(trail):
    """The hop data the page needs, as plain JSON-friendly dicts."""
    rows = []
    for hop in trail_module.collapse_silent(trail):
        place = hop["place"] or {}
        silent = hop.get("silent_count")
        rows.append({
            "hop": hop["hop"],
            "ip": hop["ip"] or (f"* ({silent} hops, no reply)" if silent else "* (no reply)"),
            "kind": hop["kind"],
            "where": ", ".join(p for p in (place.get("city"), place.get("country_code")) if p),
            "network": " ".join(p for p in (place.get("asn"), place.get("isp")) if p),
            "ms": hop["best_ms"],
            "leg_km": hop["leg_km"],
            "verdict": hop["physics"]["verdict"],
            "claimed_km": hop["physics"]["claimed_km"],
            "reach_km": hop["physics"]["reach_km"],
            "handoff": hop["new_network"],
            "lat": place.get("latitude") if physics.has_coordinates(place) else None,
            "lon": place.get("longitude") if physics.has_coordinates(place) else None,
        })
    located = [r for r in rows if r["lat"] is not None]
    for row, (lat, lon) in zip(located, _unwrap([(r["lat"], r["lon"]) for r in located])):
        row["lat"], row["lon"] = lat, lon
    return rows


def build_html(target, trail, summary, generated=None):
    """Return the dashboard page for a trail from trail.build_trail()."""
    generated = generated or datetime.now().strftime("%Y-%m-%d %H:%M")
    data = json.dumps({"rows": _rows(trail), "summary": summary}, default=str)
    data = data.replace("</", "<\\/")  # never let the data close the <script> tag
    cards = [
        ("Hops", summary["hops"]),
        ("Trail length (claimed)", f"{summary['trail_km']:,} km"),
        ("Countries", len(summary["countries"])),
        ("Networks (ASNs)", len(summary["networks"])),
        ("Network hand-offs", summary["handoffs"]),
        ("Map lies caught", summary["impossible"]),
    ]
    card_html = "\n".join(
        f'<div class="card{" lie" if label == "Map lies caught" and value else ""}">'
        f'<b>{html.escape(str(value))}</b><span>{html.escape(label)}</span></div>'
        for label, value in cards)
    return PAGE.replace("{{TARGET}}", html.escape(target)) \
               .replace("{{GENERATED}}", html.escape(generated)) \
               .replace("{{CARDS}}", card_html) \
               .replace("{{DATA}}", data)


def save(page, target, folder=EXPORT_DIR):
    """Write the page to exports/ghost_trail_<target>_<time>.html and return the path."""
    os.makedirs(folder, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9.-]+", "_", target)[:40]
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    path = os.path.join(folder, f"ghost_trail_{safe}_{stamp}.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return path


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Ghost Trail to {{TARGET}} - IPeek-a-Boo</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" crossorigin=""
      onerror="this.href='https://cdn.jsdelivr.net/npm/leaflet@1.9.4/dist/leaflet.css'">
<style>
  :root { --bg:#120e18; --panel:#1d1726; --line:#3a2f48; --pumpkin:#ff7518;
          --witch:#b07cff; --slime:#7fff00; --bone:#f5f0e1; --blood:#ff2e2e; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--bone);
         font-family: "Segoe UI", Roboto, Arial, sans-serif; }
  header { padding:18px 28px 10px; border-bottom:2px solid var(--pumpkin); }
  header h1 { margin:0; font-size:26px; color:var(--pumpkin); }
  header p { margin:4px 0 0; color:var(--witch); font-size:14px; }
  .cards { display:grid; grid-template-columns:repeat(auto-fit, minmax(140px, 1fr)); gap:12px;
           padding:16px 28px; }
  .card { background:var(--panel); border:1px solid var(--line); border-radius:8px;
          padding:12px 14px; }
  .card b { display:block; font-size:24px; color:var(--slime); }
  .card span { font-size:12px; color:#bfb6cc; text-transform:uppercase; letter-spacing:.5px; }
  .card.lie { border-color:var(--blood); } .card.lie b { color:var(--blood); }
  #map { height:440px; margin:0 28px; border:1px solid var(--line); border-radius:8px; }
  .legend { padding:8px 28px 0; font-size:13px; color:#bfb6cc; }
  .dot { display:inline-block; width:11px; height:11px; border-radius:50%;
         margin:0 5px 0 14px; vertical-align:-1px; }
  table { width:calc(100% - 56px); margin:14px 28px 28px; border-collapse:collapse;
          font-size:13px; }
  th { text-align:left; color:var(--witch); border-bottom:2px solid var(--pumpkin);
       padding:7px 8px; }
  td { padding:6px 8px; border-bottom:1px solid var(--line); }
  td.Impossible { color:var(--blood); font-weight:600; }
  td.Plausible { color:var(--slime); }
  td.Unknown { color:#8c8299; }
  tr.handoff td { border-top:2px dashed var(--witch); }
  footer { padding:0 28px 22px; font-size:12px; color:#8c8299; }
  .leaflet-container { background:#0b0910; }
</style>
</head>
<body>
<header>
  <h1>Ghost Trail to {{TARGET}}</h1>
  <p>IPeek-a-Boo network mapper - every hop geolocated, every location checked
     against the speed of light - {{GENERATED}}</p>
</header>
<section class="cards">
{{CARDS}}
</section>
<div id="map"></div>
<div class="legend">
  <span class="dot" style="background:#ff7518"></span>start (first public hop)
  <span class="dot" style="background:#7fff00"></span>location is physically possible
  <span class="dot" style="background:#ff2e2e"></span>map lie: too far for the reply time
  <span class="dot" style="border:2px dashed #ff2e2e"></span>where the caught hops must really be
</div>
<table>
  <thead><tr><th>Hop</th><th>IP address</th><th>Database says</th><th>Network</th>
  <th>Best RTT</th><th>Leg</th><th>Speed-of-light check</th></tr></thead>
  <tbody id="hops"></tbody>
</table>
<footer>Locations come from ip-api.com and are approximate. A "map lie" means the reply
came back faster than light in fiber (about 200 km per ms) could travel to the claimed
place and back - usually an anycast address or a database that lists the company's
head office. Dashed lines above a row mark a hand-off to a new network (ASN).</footer>

<script id="trail-data" type="application/json">{{DATA}}</script>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js" crossorigin=""></script>
<script>
  // Second CDN, in case a school or office network blocks the first one.
  window.L || document.write('<script src="https://cdn.jsdelivr.net/npm/'
                             + 'leaflet@1.9.4/dist/leaflet.js"><\\/script>');
</script>
<script>
const data = JSON.parse(document.getElementById("trail-data").textContent);
const COLORS = { Plausible: "#7fff00", Impossible: "#ff2e2e", Unknown: "#8c8299" };

// ---- hop table (textContent only, so no value from an API can inject HTML)
const body = document.getElementById("hops");
for (const r of data.rows) {
  const tr = document.createElement("tr");
  if (r.handoff) tr.className = "handoff";
  let check = r.verdict;
  if (r.verdict === "Impossible") {
    check = "MAP LIE - claims " + r.claimed_km.toLocaleString() + " km, reply allows "
          + r.reach_km.toLocaleString() + " km";
  } else if (r.verdict === "Plausible") {
    check = "OK - within " + r.reach_km.toLocaleString() + " km";
  } else if (r.kind === "private") {
    check = "private address (inside a network)";
  } else if (r.kind === "silent") {
    check = "no reply";
  }
  const cells = [r.hop, r.ip, r.where || "-", r.network || "-",
                 r.ms === null ? "-" : r.ms + " ms",
                 r.leg_km === null ? "-" : r.leg_km.toLocaleString() + " km", check];
  cells.forEach((value, i) => {
    const td = document.createElement("td");
    td.textContent = value;
    if (i === 6) td.className = r.verdict;
    tr.appendChild(td);
  });
  body.appendChild(tr);
}

// ---- map
if (window.L) {
  const map = L.map("map", { worldCopyJump: true });
  L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/"
              + "World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", {
    attribution: "Tiles &copy; Esri &mdash; Esri, HERE, Garmin, &copy; OpenStreetMap contributors",
    maxZoom: 16
  }).addTo(map);
  const located = data.rows.filter(r => r.lat !== null);
  const points = located.map(r => [r.lat, r.lon]);
  if (points.length) {
    L.polyline(points, { color: "#ff7518", weight: 3, opacity: .85 }).addTo(map);
    const origin = located[0];
    // Draw the start last so it stays on top of the nearby hops.
    located.slice(1).concat([origin]).forEach(r => {
      const i = r === origin ? 0 : 1;
      const color = i === 0 ? "#ff7518" : COLORS[r.verdict];
      const marker = L.circleMarker([r.lat, r.lon], {
        radius: 8, color: "#120e18", weight: 2, fillColor: color, fillOpacity: 1 }).addTo(map);
      const tip = document.createElement("div");
      tip.textContent = "Hop " + r.hop + ": " + r.ip + " - " + (r.where || "?")
                      + (r.ms === null ? "" : " - " + r.ms + " ms");
      marker.bindTooltip(tip);
    });
    // The tightest circle any caught hop allows: the real router is inside it.
    const lies = located.filter(r => r.verdict === "Impossible");
    if (lies.length) {
      const tightest = Math.min(...lies.map(r => r.reach_km));
      L.circle([origin.lat, origin.lon], { radius: tightest * 1000, color: "#ff2e2e",
        weight: 2, dashArray: "6 6", fill: false }).addTo(map);
    }
    map.fitBounds(L.latLngBounds(points).pad(0.25));
  } else {
    map.setView([20, 0], 2);
  }
} else {
  document.getElementById("map").textContent = "Map needs an internet connection.";
}
</script>
</body>
</html>
"""
