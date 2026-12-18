# Peek-a-Board v3.0 – Agile Backlog & Stand-up Bot

*"We peek at the board so the Scrum Leader doesn't have to."*

[![CI](https://github.com/EiSchool/IPeek-a-boo/actions/workflows/ci.yml/badge.svg)](https://github.com/EiSchool/IPeek-a-boo/actions/workflows/ci.yml)

A Python bot that helps a team's **Scrum Leader** and **Recorder** run the sprint. It reads
the team's backlog from the **Trello REST API** over HTTPS, shows the sprint board, progress,
workload and risks in the terminal, and posts **daily stand-up reminders**, **task updates**
and **sprint summaries** to the team's **Webex Teams** space.

Final project for **IT26210 – System Integration and Architecture (Cisco DEVASC)**,
topic 7: *Agile Team Backlog & Communication Bot*. Built by **Team We Don't Byte** (4ITD Group 4).

| Member | Role | Owns |
|---|---|---|
| Eissa D. Tinio | Scrum Leader & Lead Python Developer | `app.py`, `backlog.py`, `messages.py`, `schedule.py`, merges |
| Kristofer Luis Carpio | API Integration Specialist | `trello.py`, `webex.py`, `seed.py` |
| Jethro Cabuhat | Recorder & UI Developer | `display.py`, `updates.py`, docs |
| Cole Ezekiel Vidal | QA/Testing & CI/CD Engineer | `tests/`, `Jenkinsfile`, `ci/notify_webex.py`, `.github/workflows/ci.yml` |

**Repository:** https://github.com/EiSchool/IPeek-a-boo · **Version:** 3.0.0 (Sprint 4)

---

## What it does

| # | Feature | Menu |
|---|---|---|
| 1 | **Sprint board**: a Kanban view of To Do / In Progress / Review / Done with points, owners and warnings | 1 |
| 2 | **Product backlog**: the stories not yet in a sprint, biggest first | 2 |
| 3 | **Sprint progress and workload**: points done vs. planned, a progress bar, open work per person | 3 |
| 4 | **Risk check**: blocked cards, overdue cards, cards due today, in-progress cards with no activity for 2+ days | 1, 3, 4 |
| 5 | **Daily stand-up reminder** to Webex: the three Scrum questions, who is working on what, what needs attention | 4 |
| 6 | **Task updates** to Webex: cards moved, finished, added or commented on since the last check (never posted twice) | 5 |
| 7 | **Sprint summary** to Webex for the Recorder's notes | 6 |
| 8 | **The bot**: posts the stand-up every weekday at 09:00 and task updates every 30 minutes | 7 |
| 9 | **Find my Webex room ID** and **create a ready-made sprint board** in Trello | 8, `--seed-board` |
| 10 | **Offline demo board** (real Trello JSON) for the tests, the pipeline and presentations | `--demo` |

A real stand-up reminder posted by the bot:

```
Daily stand-up - Friday, December 18 (Peek-a-Board Sprint 4)
Good morning, team! Stand-up starts now. Please answer in this space:
1. What did I finish yesterday?  2. What will I work on today?  3. Is anything blocking me?

Sprint progress: 16/45 story points done (36%), 4/12 cards.
Who is working on what:
- Eissa: Daily stand-up reminder message; Task updates since the last check (3 open, 13 pts left)
Needs attention:
- BLOCKED: Create a demo board from the app (Kristofer)
- OVERDUE: Sprint progress and workload screen (Jethro)
```

## Board conventions

The bot works with any Trello board; these simple conventions make it smarter:

| On the board | Means |
|---|---|
| List name contains *backlog* (e.g. "Product Backlog") | Product backlog (not in the sprint) |
| *sprint*, *to do*, *ready* | To Do |
| *progress*, *doing* | In Progress |
| *review*, *testing*, *QA* | Review |
| *done* | Done |
| `(5)` or `[5]` in the card name | 5 story points |
| Card members, or a label starting with `@` (e.g. `@Eissa`) | Owner |
| A label named `Blocked` | Blocked card |
| A due date | Overdue / due today warnings |

## REST APIs used

| API | Endpoint | Used for |
|---|---|---|
| [Trello](https://developer.atlassian.com/cloud/trello/rest/) | `GET /1/boards/{id}`, `/lists`, `/cards`, `/actions?since=` | Reading the board, cards and what changed |
| Trello | `POST /1/boards`, `/1/lists`, `/1/labels`, `/1/cards` | Creating a ready-made sprint board (`--seed-board`) |
| [Webex](https://developer.webex.com/docs/api/v1/messages/create-a-message) | `POST https://webexapis.com/v1/messages` | Stand-up reminders, task updates, summaries, Jenkins results |
| Webex | `GET https://webexapis.com/v1/rooms` | Finding the room ID of your space |

Every call uses HTTPS. Keys and tokens are read from environment variables (or Jenkins
credentials) and are never stored in the repository.

---

## Setup

**Requirements:** Python 3.10+.

```powershell
git clone https://github.com/EiSchool/IPeek-a-boo.git
cd IPeek-a-boo
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py --demo            # try it right away with the saved demo board
```

**1. Trello.** Log in at trello.com, open https://trello.com/power-ups/admin, create a
Power-Up (any name) and copy its **API key**. On the same page click the link to generate a
**token**, and allow it. Then:

```powershell
$env:TRELLO_KEY = "<api key>"
$env:TRELLO_TOKEN = "<token>"
python app.py --seed-board       # optional: creates "Peek-a-Board Sprint 4" with our backlog
$env:TRELLO_BOARD_ID = "<board id printed above, or the short id from your board's URL>"
```

**2. Webex.** Copy your token from https://developer.webex.com/docs/getting-started
(personal tokens last 12 hours; a bot token does not expire), then find your space's ID:

```powershell
$env:WEBEX_TOKEN = "<token>"
python app.py --rooms            # lists your spaces and their room IDs
$env:WEBEX_ROOM_ID = "<room id of your team's space>"
```

The room ID is **not** the ID in a space's share link: always copy it from `--rooms`.
A "404" from Webex means the room ID is wrong or your account is not a member of the space.

## Usage

```powershell
python app.py                    # the menu
python app.py --standup          # post today's stand-up reminder (asks first; --yes to skip)
python app.py --updates          # post what changed since the last check
python app.py --summary          # post the sprint summary
python app.py --watch            # run the bot: stand-up weekdays 09:00 + updates every 30 min
python app.py --watch --at 08:30 --every 10
python app.py --demo --standup --no-post   # preview with the offline demo board
```

```
  1  Sprint board (Kanban)  (who is doing what)
  2  Product backlog  (what comes next)
  3  Sprint progress and workload  (how far along are we)
  4  Daily stand-up reminder  (preview, then post to Webex)
  5  Task updates since the last check  (preview, then post to Webex)
  6  Sprint summary  (preview, then post to Webex)
  7  Run the bot  (stand-up every weekday + updates)
  8  Find my Webex room ID  (for WEBEX_ROOM_ID)
  0  Exit  (see you at stand-up)
```

---

## Tests

```powershell
python -m unittest -v
```

All tests run offline: Trello and Webex are replaced by fakes that return saved real
responses (`peekaboard/samples/demo_board.json`). Coverage is about 99%, and both pipelines
fail below 75%.

| File | What it checks |
|---|---|
| `test_trello.py` | HTTPS calls with key and token, board snapshot, every error (401/404/429/500/network/not JSON), converters, creating cards and boards |
| `test_backlog.py` | List-name statuses, story points, owners, blocked/overdue/due-today/stale flags, progress, workload, backlog order |
| `test_messages.py` | Stand-up (three questions, people, risks), task-update lines, long comments, summary |
| `test_schedule_state.py` | Next stand-up (weekdays, Friday to Monday), time parsing, last-check memory |
| `test_webex_seed.py` | Webex message and room calls and errors; the ready-made board |
| `test_app.py` | Every menu action, posting modes, the bot loop with a fake clock, command-line options, end-to-end runs of `python app.py` |
| `test_notify_webex.py` | Jenkins build message, JUnit counting, never failing a build because of Webex |

```powershell
pip install -r requirements-dev.txt
python -m coverage run -m unittest; python -m coverage report
python -m flake8 .
```

## CI/CD

**Jenkins** (`Jenkinsfile`) runs on every push (GitHub webhook, with SCM polling every
5 minutes as a backup):

```
push --> Install --> Lint (flake8) --> Unit tests (JUnit XML) --> Coverage gate (>= 75%)
                                                                        |
                        Demo stand-up (python app.py --demo --standup --no-post)
                                                                        |
post: test report in Jenkins, coverage archived, build result posted to Webex Teams
```

Run Jenkins in Docker with Python (`jenkins/Dockerfile`):

```powershell
docker build -t peekaboard-jenkins jenkins/
docker run -d --name jenkins -p 8080:8080 -v jenkins_home:/var/jenkins_home peekaboard-jenkins
docker exec jenkins cat /var/jenkins_home/secrets/initialAdminPassword
```

Then: open http://localhost:8080, install the suggested plugins, create a **Pipeline** job
from SCM (`https://github.com/EiSchool/IPeek-a-boo.git`, branch `*/main`, script
`Jenkinsfile`), and add two *Secret text* credentials: `webex-token` and `webex-room-id`.

**GitHub Actions** (`.github/workflows/ci.yml`) runs the same lint and tests on Ubuntu and
Windows with Python 3.10 and 3.13 for every push and pull request. Its **`CI passed`** check
and one approving review are required before anything is merged into `main`.

---

## Project structure

```
app.py                  Menu, command-line options and the bot loop; connects the modules
peekaboard/
  trello.py             Trello REST API over HTTPS -> standard dicts (board, list, card, action)
  backlog.py            Statuses, story points, owners, progress, workload, risks (no I/O)
  updates.py            Trello actions -> readable change lines
  messages.py           Webex markdown: stand-up, task updates, sprint summary
  webex.py              Webex Messages and Rooms API
  schedule.py           When the next stand-up is due
  state.py              Last check per board (exports/peekaboard_state.json)
  seed.py               Creates a ready-made sprint board in Trello
  display.py            Everything on screen (rich)
  samples/demo_board.json   A saved board in Trello's own JSON format
ci/notify_webex.py      Jenkins -> Webex build result
jenkins/Dockerfile      Jenkins LTS + Python
Jenkinsfile             The CI/CD pipeline
tests/                  Offline unit, integration and end-to-end tests
```

Design rules: `trello.py` and `webex.py` never print, and `display.py` never calls the
network; `backlog.py` has no I/O at all, so the Scrum logic is tested without any API;
every Trello answer is converted into the same small dicts, so another tool (Jira) only
needs a new client module.

## Team workflow (GitHub + Scrum)

- `main` always works. Every change goes through a **pull request** from
  `feature/<task>-<surname>` and needs one review and a green `CI passed` check.
- The sprint backlog lives on our **Trello** board (the same board the bot reads), and
  the stand-up happens in our **Webex** space.

## Limitations

- Trello only (Jira is in the backlog). One board per run of the bot.
- The bot must be running (`--watch`) on a computer or server to post on time.
- Webex personal tokens expire after 12 hours; use a bot token for a permanent setup.
- Story points and owners follow the naming conventions above; cards without them count as 0 points / unassigned.

## Backlog (next sprints)

1. A Webex bot that answers `status`, `blocked` or `my tasks` in the space (webhooks)
2. Burndown chart image attached to the sprint summary
3. Jira support next to Trello
4. Mention each owner with @ in Webex
5. Docker image of the bot, built and deployed by the pipeline

## Troubleshooting

| Problem | Fix |
|---|---|
| "Trello is not set up" | Set `TRELLO_KEY`, `TRELLO_TOKEN`, `TRELLO_BOARD_ID`, or use `--demo` |
| "Trello says the key or token is invalid" | Generate a new token for your key at trello.com/power-ups/admin |
| "Trello could not find that board" | Use the ID printed by `--seed-board` or the short ID in the board URL |
| Webex 404 | Copy the room ID from `python app.py --rooms`, and make sure you are in the space |
| Webex 401 | Get a new token (personal tokens last 12 hours) |
| `.venv\Scripts\activate` is blocked | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |
