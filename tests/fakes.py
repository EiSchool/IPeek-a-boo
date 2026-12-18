"""Fakes shared by the tests: no test ever reaches Trello or Webex."""

import json
import os

import requests

DEMO_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "peekaboard", "samples", "demo_board.json")


def demo_data():
    with open(DEMO_FILE, encoding="utf-8") as f:
        return json.load(f)


class FakeResponse:
    def __init__(self, status=200, data=None, bad_json=False):
        self.status_code = status
        self._data = data
        self._bad = bad_json

    def json(self):
        if self._bad:
            raise ValueError("not json")
        return self._data


class FakeSession:
    """Answers Trello calls from a dict {path: json}, and records every call."""

    def __init__(self, routes=None, status=200, error=None):
        self.routes = routes or {}
        self.status = status
        self.error = error
        self.calls = []

    def request(self, method, url, params=None, timeout=None):
        self.calls.append((method, url, params))
        if self.error:
            raise self.error
        path = url.split("/1", 1)[1]
        return FakeResponse(self.status, self.routes.get(path, {}))


def demo_session():
    """A FakeSession that serves the saved demo board like the real Trello API."""
    d = demo_data()
    return FakeSession({
        "/boards/demo-board": d["board"],
        "/boards/demo-board/lists": d["lists"],
        "/boards/demo-board/cards": d["cards"],
        "/boards/demo-board/actions": d["actions"],
    })


class Recorder:
    """Stands in for requests.post / requests.get / webex.send and remembers calls."""

    def __init__(self, response=None, error=None):
        self.response = response or FakeResponse(200, {"id": "msg-1", "items": []})
        self.error = error
        self.calls = []

    def __call__(self, *args, **kwargs):
        self.calls.append((args, kwargs))
        if self.error:
            raise self.error
        return self.response


NETWORK_DOWN = requests.exceptions.ConnectionError("down")
