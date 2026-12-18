"""Trello REST API client: read the team's board (and create one) over HTTPS.

Settings come from environment variables, never from the code:
  TRELLO_KEY       the API key from https://trello.com/power-ups/admin
  TRELLO_TOKEN     a token generated for that key (read/write)
  TRELLO_BOARD_ID  the board to read (the short ID in the board's URL also works)

Every Trello answer is converted into plain dicts with the same keys, so the
rest of the app never depends on Trello's field names:

  board   {"id", "name", "url"}
  list    {"id", "name", "pos"}
  card    {"id", "name", "list_id", "members", "labels", "due", "due_complete",
           "last_activity", "url"}
  action  {"type", "date", "who", "card", "list_before", "list_after", "list", "text"}

This module never prints; display.py shows the results.
"""

import os

import requests

API = "https://api.trello.com/1"
TIMEOUT = 15


class TrelloFailed(Exception):
    """Raised when Trello cannot be reached or rejects the request."""


def settings(env=None):
    """Return (key, token, board_id) from the environment, or None if one is missing."""
    env = os.environ if env is None else env
    values = (env.get("TRELLO_KEY"), env.get("TRELLO_TOKEN"), env.get("TRELLO_BOARD_ID"))
    return values if all(values) else None


class Client:
    """A small Trello client. `session` can be replaced by a fake in the tests."""

    def __init__(self, key, token, session=None):
        if not key or not token:
            raise TrelloFailed("Trello key and token are required (TRELLO_KEY, TRELLO_TOKEN)")
        self.auth = {"key": key, "token": token}
        self.session = session or requests

    # --- low level -----------------------------------------------------------
    def _call(self, method, path, params=None):
        query = dict(params or {}, **self.auth)
        try:
            resp = self.session.request(method, API + path, params=query, timeout=TIMEOUT)
        except requests.exceptions.RequestException as err:
            raise TrelloFailed(f"Could not reach Trello: {err.__class__.__name__}") from err
        if resp.status_code == 401:
            raise TrelloFailed("Trello says the key or token is invalid")
        if resp.status_code == 404:
            raise TrelloFailed("Trello could not find that board (check TRELLO_BOARD_ID)")
        if resp.status_code == 429:
            raise TrelloFailed("Trello rate limit reached - wait a few seconds")
        if resp.status_code != 200:
            raise TrelloFailed(f"Trello returned HTTP {resp.status_code}")
        try:
            return resp.json()
        except ValueError as err:
            raise TrelloFailed("Trello did not return JSON") from err

    def get(self, path, **params):
        return self._call("GET", path, params)

    def post(self, path, **params):
        return self._call("POST", path, params)

    # --- reading a board -----------------------------------------------------
    def board(self, board_id):
        return to_board(self.get(f"/boards/{board_id}", fields="name,url"))

    def lists(self, board_id):
        data = self.get(f"/boards/{board_id}/lists", filter="open", fields="name,pos")
        return sorted((to_list(item) for item in data), key=lambda lst: lst["pos"])

    def cards(self, board_id):
        data = self.get(f"/boards/{board_id}/cards", filter="open", members="true",
                        member_fields="fullName,username",
                        fields="name,idList,labels,due,dueComplete,dateLastActivity,url")
        return [to_card(item) for item in data]

    def actions(self, board_id, since=None, limit=100):
        params = {"filter": "updateCard:idList,createCard,commentCard,updateCard:closed",
                  "limit": limit}
        if since:
            params["since"] = since
        return [to_action(item) for item in self.get(f"/boards/{board_id}/actions", **params)]

    def snapshot(self, board_id, since=None):
        """Everything the bot needs from one board, in one dict."""
        return {"board": self.board(board_id), "lists": self.lists(board_id),
                "cards": self.cards(board_id), "actions": self.actions(board_id, since)}

    # --- writing (used by seed.py) ------------------------------------------
    def create_board(self, name):
        return to_board(self.post("/boards", name=name, defaultLists="false",
                                  prefs_permissionLevel="private"))

    def create_list(self, board_id, name):
        return to_list(self.post("/lists", name=name, idBoard=board_id, pos="bottom"))

    def create_label(self, board_id, name, color):
        return self.post("/labels", name=name, color=color, idBoard=board_id)["id"]

    def create_card(self, list_id, name, desc="", due=None, label_ids=()):
        params = {"idList": list_id, "name": name, "desc": desc, "pos": "bottom"}
        if due:
            params["due"] = due
        if label_ids:
            params["idLabels"] = ",".join(label_ids)
        return to_card(self.post("/cards", **params))


# --- converters: Trello JSON -> our standard dicts ---------------------------
def to_board(data):
    return {"id": data.get("id"), "name": data.get("name", "Unnamed board"),
            "url": data.get("url", "")}


def to_list(data):
    return {"id": data.get("id"), "name": data.get("name", ""), "pos": data.get("pos", 0)}


def to_card(data):
    members = [m.get("fullName") or m.get("username") for m in data.get("members") or []]
    labels = [lbl.get("name") or lbl.get("color") or "" for lbl in data.get("labels") or []]
    return {"id": data.get("id"), "name": data.get("name", ""), "list_id": data.get("idList"),
            "members": [m for m in members if m], "labels": [lbl for lbl in labels if lbl],
            "due": data.get("due"), "due_complete": bool(data.get("dueComplete")),
            "last_activity": data.get("dateLastActivity"), "url": data.get("url", "")}


def to_action(data):
    info = data.get("data") or {}
    creator = data.get("memberCreator") or {}
    kind = data.get("type", "")
    if kind == "updateCard" and "listAfter" in info:
        kind = "moveCard"
    elif kind == "updateCard" and (info.get("card") or {}).get("closed"):
        kind = "archiveCard"
    return {"type": kind, "date": data.get("date", ""),
            "who": creator.get("fullName") or creator.get("username") or "Someone",
            "card": (info.get("card") or {}).get("name", ""),
            "list_before": (info.get("listBefore") or {}).get("name"),
            "list_after": (info.get("listAfter") or {}).get("name"),
            "list": (info.get("list") or {}).get("name"),
            "text": info.get("text", "")}
