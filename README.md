# IPeek-a-Boo v2.0 – Ghost Trail edition

*"I see your IP – and where it really is."*

[![CI](https://github.com/EiSchool/IPeek-a-boo/actions/workflows/ci.yml/badge.svg)](https://github.com/EiSchool/IPeek-a-boo/actions/workflows/ci.yml)

An **IP geolocation and network mapper** for network technicians, written in Python.
It shows your public **IPv4 and IPv6** and where they are, then follows the route your
packets take to any host (**Ghost Trail**), puts every hop on a map, and checks every
location the geolocation databases give against **the speed of light**.

Most IP tools just print what a database says. IPeek-a-Boo asks *"could that even be
true?"* A router that answers in 12 ms cannot be 13,000 km away, because light in fiber
only covers about 200 km per millisecond. When the map is wrong, the app catches it.

Final project for **IT26210 – System Integration and Architecture (Cisco DEVASC)**,
topic 2: *IP Geolocation and Network Mapper*. Built by **Team We Don't Byte** (4ITD Group 4).

| Member | Role | Owns |
|---|---|---|
| Eissa D. Tinio | Scrum Leader & Lead Python Developer | `app.py`, `ipinfo/trail.py`, `ipinfo/physics.py`, merges |
| Kristofer Luis Carpio | API Integration Specialist | `ipinfo/api.py`, `ipinfo/seance.py`, `ipinfo/webex.py` |
| Jethro Cabuhat | Recorder & UI/Dashboard Developer | `ipinfo/display.py`, `ipinfo/dashboard.py`, `ipinfo/twins.py`, docs |
| Cole Ezekiel Vidal | QA/Testing & CI/CD Engineer | `tests/`, `Jenkinsfile`, `ci/notify_webex.py`, `jenkins/` |

**Repository:** https://github.com/EiSchool/IPeek-a-boo · **Version:** 2.0.0 (Sprint 3, final)

---

## What makes it different

| Feature | What it does | Menu |
|---|---|---|
| **Ghost Trail** | Runs the system's own `tracert`/`traceroute`, geolocates every public hop in one batch request, and shows the km of each leg, the countries and every hand-off between networks (ASNs) | 6 |
| **Speed-of-light lie detector** | For every hop: *claimed distance* vs. *the farthest it can be* (`reply time ÷ 2 × 200 km/ms`). If the database puts a router farther away than light could travel, the location is marked **MAP LIE** | 6, 7 |
| **Seance** | Asks **three** geolocation APIs about the same IP, measures how far apart their answers are (confidence High/Medium/Low), pings the IP and names the APIs whose answer is physically impossible | 7 |
| **Twin check** | Compares your IPv4 and IPv6: same network? Same country? Spots an **IPv6 leak** (IPv4 behind a VPN but IPv6 still showing your real ISP) | 1 |
| **Haunted Map** | An HTML dashboard of the trail: summary cards, a dark world map with every hop and the circle the lying hops must really be inside, and the full hop table | 6 |
| **Webex reports** | Posts the trail summary with the map attached to a Webex Teams space; Jenkins posts every build result there too | 6, CI |

A real example (saved in `ipinfo/samples/`, replay it with `python app.py --demo`):

```
Hop  IP address       Database says      Best RTT  Speed-of-light check
2    112.209.192.1    Manila, PH         12 ms     OK (within 1,200 km)
6    72.14.208.142    Mountain View, US  76 ms     MAP LIE: claims 11,257 km, reply allows 7,600 km
9    8.8.8.8          Ashburn, US        12 ms     MAP LIE: claims 13,750 km, reply allows 1,200 km
```

8.8.8.8 is an **anycast** address: the same IP is served from many cities, and the one
that answered from Manila is close by – not in Virginia, as every database says.

## All features

| # | Feature | Menu |
|---|---|---|
| 1 | Public **IPv4** and **IPv6** (says so when the network has no IPv6) | 1 |
| 2 | **Location and provider**: city, region, country, postal code, coordinates, time zone, ISP, ASN | 1, 2 |
| 3 | **Peek-a-Boo check**: VPN/proxy/Tor, data center, mobile network | 1, 2 |
| 4 | **Twin check** of IPv4 vs IPv6, with **IPv6 leak** detection *(v2.0)* | 1 |
| 5 | **Look up any IP**, after validating it | 2 |
| 6 | **Offline analysis**: address type (incl. carrier-grade NAT), IPv4 class, binary, integer, reverse-DNS name, IPv6 forms | 2, 3 |
| 7 | **Save results** as JSON or CSV | 4 |
| 8 | **Subnet / CIDR calculator** | 5 |
| 9 | **Ghost Trail** network mapper + **Haunted Map** dashboard *(v2.0)* | 6 |
| 10 | **Speed-of-light lie detector** on every hop *(v2.0)* | 6, 7 |
| 11 | **Seance**: three APIs + ping + physics *(v2.0)* | 7 |
| 12 | **Webex Teams** reports with the map attached *(v2.0)* | 6 |
| 13 | **Command-line mode** for scripts and Jenkins: `--trail`, `--seance`, `--demo` *(v2.0)* | – |
| 14 | "Where am I?" map links, "Your IP changed!" alert, automatic API fallback, friendly errors | all |

## REST APIs used

None of the geolocation APIs needs a key. The only secret is the Webex token, which is
read from an environment variable and never stored in the code.

| API | Endpoint | Used for |
|---|---|---|
| [ipify](https://www.ipify.org) | `GET https://api.ipify.org?format=json`, `https://api6.ipify.org` | Public IPv4 / IPv6 |
| [ipapi.co](https://ipapi.co/api/) | `GET https://ipapi.co/<ip>/json/` | Geolocation (primary), Seance |
| [ip-api.com](https://ip-api.com/docs) | `GET http://ip-api.com/json/<ip>` | Geolocation (fallback), Peek-a-Boo flags, Seance |
| ip-api.com batch | `POST http://ip-api.com/batch` (up to 100 IPs) | Every hop of a Ghost Trail in **one** request |
| [ipwho.is](https://ipwhois.io/documentation) | `GET https://ipwho.is/<ip>` | Geolocation (second fallback), Seance |
| [Webex](https://developer.webex.com/docs/api/v1/messages/create-a-message) | `POST https://webexapis.com/v1/messages` | Trail reports and Jenkins build results |

---

## Setup

**Requirements:** Python 3.10+ and an internet connection. Ghost Trail uses the
`tracert` (Windows) or `traceroute` (Linux/macOS: `sudo apt install traceroute`) that
comes with the system – no admin rights needed.

```bash
git clone https://github.com/EiSchool/IPeek-a-boo.git
cd IPeek-a-boo
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

**Webex (optional).** Get a token at developer.webex.com (personal tokens last 12 hours;
a bot token does not expire) and the ID of your space, then:

```powershell
$env:WEBEX_TOKEN = "<token>"        # macOS/Linux: export WEBEX_TOKEN=<token>
$env:WEBEX_ROOM_ID = "<room id>"
```

The room ID is not the ID in the space's share link. Ask the API for it (after setting the token):

```powershell
(Invoke-RestMethod -Uri "https://webexapis.com/v1/rooms?max=50" -Headers @{Authorization = "Bearer $env:WEBEX_TOKEN"}).items | Select-Object title, id
```

A "Webex returned HTTP 404" message means the room ID is wrong or your account is not a member of the space.

## Usage

```bash
python app.py                        # the menu
python app.py --trail 8.8.8.8        # one Ghost Trail, then exit (add --webex to post it)
python app.py --seance 1.1.1.1       # one Seance, then exit
python app.py --demo                 # replay the saved real trace to 8.8.8.8 (offline)
python app.py --help
```

```
  1  Show my public IP information  (unmask yourself)
  2  Look up any IP address  (hunt a stranger)
  3  Analyze an IP address (offline)  (read its bones)
  4  Save last result to a file  (bury it in exports/)
  5  Subnet / CIDR calculator  (carve up the graveyard)
  6  Ghost Trail: map the route to a host  (follow the footprints)
  7  Seance: ask 3 APIs + the speed of light  (summon a second opinion)
  0  Exit  (flee into the night)
```

Good targets to try: `8.8.8.8` and `1.1.1.1` (anycast – the lie detector fires),
`google.com`, a university or government website in another country.

## How the lie detector works

```
light in optical fiber  ≈ 200 km per millisecond (about 2/3 of c)

farthest possible distance = RTT / 2 × 200 km          (the packet goes there and back)
claimed distance           = haversine(our location, database location)

claimed distance > farthest possible distance + 100 km   →   MAP LIE
```

"Our location" is the first public hop (your ISP's router). The 100 km grace covers the
fact that this location is only known to the city. A hop is never accused unfairly:
`<1 ms` counts as 1 ms, and hops without a reply time are marked *Unknown*. This is the
same idea as constraint-based geolocation in networking research (Gueye et al., 2006).

---

## Tests

```bash
python -m unittest -v
```

118 tests, all offline (APIs, `tracert` and Webex are replaced by saved real responses
and fakes). Coverage is about 91%, and the pipelines fail below 75%.

| File | What it checks |
|---|---|
| `test_trail.py` | Parsing real Windows and Linux traceroute output, `<1 ms`, silent hops, missing tool, timeouts, ping, building the trail, ASN hand-offs, distances |
| `test_physics.py` | Haversine distances, reach vs. minimum RTT, the 8.8.8.8 lie, the grace margin, unknown cases |
| `test_seance.py`, `test_twins.py` | Confidence levels, spread, naming the impossible answers; Twin check and IPv6 leak |
| `test_dashboard.py`, `test_webex.py` | Map page content, Pacific crossing, **HTML/script injection from API values**; Webex message, file upload, errors |
| `test_api.py` | Every API's JSON converted to one format, fallback, batch (duplicates, 100-IP chunks), Seance |
| `test_app.py` | Every menu action, Webex on/off/failing, command-line mode, end-to-end runs of `python app.py` |
| `test_notify_webex.py` | Jenkins build message, JUnit counting, never failing a build because of Webex |
| `test_analysis.py`, `test_export.py`, `test_maps.py`, `test_history.py` | Sprint 1–2 features |

```bash
pip install -r requirements-dev.txt
python -m coverage run -m unittest && python -m coverage report
python -m flake8 .
```

## CI/CD pipeline (Jenkins)

`Jenkinsfile` runs on **every push** (GitHub webhook, with SCM polling every 5 minutes as
a backup for a Jenkins that GitHub cannot reach):

```
push ──► Install ──► Lint (flake8) ──► Unit tests (JUnit XML) ──► Coverage gate (≥75%)
                                                                        │
                                       Demo Haunted Map (python app.py --demo)
                                                                        │
post: test report in Jenkins, map + coverage archived, result posted to Webex Teams
```

**Run Jenkins with Python** (the image in `jenkins/Dockerfile`):

```bash
docker build -t ipeekaboo-jenkins jenkins/
docker run -d --name jenkins -p 8080:8080 -v jenkins_home:/var/jenkins_home ipeekaboo-jenkins
docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword
```

1. Open http://localhost:8080, paste the password, install the suggested plugins.
2. **New Item → Pipeline** → *Pipeline script from SCM* → Git →
   `https://github.com/EiSchool/IPeek-a-boo.git`, branch `*/main`, script path `Jenkinsfile`.
3. **Manage Jenkins → Credentials** → add two *Secret text* credentials:
   `webex-token` and `webex-room-id`.
4. For instant builds, add a GitHub webhook (*Settings → Webhooks*) to
   `http://<public-jenkins-address>/github-webhook/`. Without a public address the
   pipeline still starts within 5 minutes through polling.

GitHub Actions (`.github/workflows/ci.yml`) runs the same lint and tests on Ubuntu and
Windows for every pull request, and its **`CI passed`** check is required before merging
into `main`.

---

## Project structure

```
app.py               Menu loop + command-line mode; connects all the modules
ipinfo/
  api.py             REST API calls; every API's JSON -> one standard dict
  trail.py           Ghost Trail: traceroute, parsing, building the trail, ping
  physics.py         Speed-of-light lie detector (haversine, reach, verdict)
  seance.py          Three-API second opinion with confidence and physics
  twins.py           IPv4 vs IPv6 twin check / IPv6 leak
  dashboard.py       Haunted Map HTML dashboard (Leaflet)
  webex.py           Webex Teams messages with an attached file
  display.py         All screen output (rich)
  analysis.py        Offline IP facts and the subnet calculator
  export.py, maps.py, history.py
  samples/           A real trace to 8.8.8.8 and its geolocation (for --demo and tests)
ci/notify_webex.py   Jenkins -> Webex build result
jenkins/Dockerfile   Jenkins LTS + Python + traceroute
Jenkinsfile          The CI/CD pipeline
tests/               118 unittest tests
```

### How a Ghost Trail flows

```
app.ghost_trail("8.8.8.8")
   │
   ├─► trail.run_traceroute()        tracert -d / traceroute -n   (subprocess, no shell)
   ├─► trail.parse_traceroute()      text -> [{hop, ip, rtts, best_ms}]
   ├─► api.get_batch_details()       ONE POST to ip-api.com/batch for all public hops
   ├─► trail.build_trail()           legs (haversine), ASN hand-offs, physics.check() per hop
   ├─► display.show_trail()          rich table + summary + verdict
   ├─► dashboard.build_html()/save() exports/ghost_trail_<target>_<time>.html
   └─► webex.send()                  markdown summary + the map as an attachment
```

Design rules: `api.py` never prints and `display.py` never calls the network; every API is
converted to the same dict; traceroute is run as an argument list (never through a shell)
and the target is checked first; every value shown in the HTML map is inserted with
`textContent`, so a strange city name from an API cannot inject code.

## Team workflow (GitHub + Scrum)

- `main` always works. Every change goes through a **pull request** from
  `feature/<task>-<surname>` and needs one review (Cole) and green checks before Eissa merges.
- Sprint 3 branches: `feature/trail-tinio`, `feature/physics-tinio`,
  `feature/seance-carpio`, `feature/webex-carpio`, `feature/dashboard-cabuhat`,
  `feature/twins-cabuhat`, `feature/jenkins-vidal`, `feature/e2e-vidal`.
- The backlog lives on the **GitHub Projects** board (To Do → In Progress → In Review → Done).

## Limitations

- IP geolocation is approximate (usually the ISP's city). The lie detector can prove a
  location is **impossible**, but it cannot prove one is correct.
- Many routers and some hosts ignore traceroute/ping; those hops show as *no reply*.
- ip-api.com's free tier is HTTP only and limited to 45 requests/min (batch: 15/min).
- Webex personal tokens expire after 12 hours; use a bot token for a permanent setup.
- The Haunted Map needs internet for the map tiles; the table works offline.

## Backlog (next sprints)

1. Several vantage points (e.g. RIPE Atlas probes) to place a router by triangulation,
   not only rule places out
2. Batch Ghost Trails from a file and a comparison of two trails (IPv4 vs IPv6 route)
3. A Webex bot that answers `trail 8.8.8.8` in the space
4. Flask web version of the Haunted Map with saved history
5. Docker image of the app built and pushed by the pipeline

## Troubleshooting

| Problem | Fix |
|---|---|
| `'traceroute' is not installed` | Linux: `sudo apt install traceroute`. macOS and Windows already have it |
| The trail ends with many "no reply" hops | The target or the routers ignore traceroute. The trail up to that point is still valid |
| "Rate limit reached" | Wait a minute; the free APIs limit requests |
| Webex: "token is invalid or expired" | Get a new token (personal tokens last 12 hours) |
| The map in the HTML page is blank | It needs internet for the map tiles; the table still works |
| `python` opens the Microsoft Store | Install Python from python.org with "Add to PATH" ticked |
