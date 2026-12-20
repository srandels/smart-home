#!/usr/bin/env python3
"""Checks how the live hub reads timer phrases (not run in CI).

    set -a && . ./.env && set +a && python3 tests/hub-voice-timers.py

Deploy the branch to the hub first (shell_command.config_branch). Each phrase
is only parsed, with Assist's own debug call, so no timer is started, changed
or cancelled. A phrase must land on the named timer command, with the given
values if any; "music" means the music controls in voice_music.yaml must
still catch it.
"""
import base64
import json
import os
import socket
import struct
import sys
from urllib.parse import urlparse

HUB = os.environ.get("HA_URL", "http://homeassistant.local")

STATUS = "HassTimerStatus"
ADD = "HassIncreaseTimer"
TAKE = "HassDecreaseTimer"
CANCEL = "HassCancelTimer"
PAUSE = "HassPauseTimer"
RESUME = "HassUnpauseTimer"
MUSIC = "music"

# (phrase, what it must be read as, values it must carry)
CASES = [
    # Built in, must keep working
    ("how much time is left on the timer", STATUS, {}),
    ("timer status", STATUS, {}),
    ("cancel the timer", CANCEL, {}),
    ("add 5 minutes to the timer", ADD, {"minutes": 5}),
    # Time left, without saying "timer"
    ("how much time is left", STATUS, {}),
    ("how much time's left", STATUS, {}),
    ("how much time is remaining", STATUS, {}),
    ("how much time remains", STATUS, {}),
    ("how much more time", STATUS, {}),
    ("how much time do I have", STATUS, {}),
    ("how much time do we have left", STATUS, {}),
    ("how much time have I got", STATUS, {}),
    ("how many minutes are left", STATUS, {}),
    ("how many more minutes", STATUS, {}),
    ("how many seconds are left", STATUS, {}),
    ("how many minutes do I have left", STATUS, {}),
    ("how much longer", STATUS, {}),
    ("how much longer is left", STATUS, {}),
    ("how much longer do I have", STATUS, {}),
    ("how long is left", STATUS, {}),
    ("how long left", STATUS, {}),
    ("how long to go", STATUS, {}),
    ("time left", STATUS, {}),
    ("time remaining", STATUS, {}),
    ("what's the time left", STATUS, {}),
    ("what's left", STATUS, {}),
    # Asking about the timer in other words
    ("what's left on the timer", STATUS, {}),
    ("how much is left on the timer", STATUS, {}),
    ("how long is left on my timer", STATUS, {}),
    ("when does the timer go off", STATUS, {}),
    ("when will the timer end", STATUS, {}),
    ("when is the timer done", STATUS, {}),
    ("when does it go off", STATUS, {}),
    ("is the timer done", STATUS, {}),
    ("is the timer done yet", STATUS, {}),
    ("is my timer still running", STATUS, {}),
    ("is there a timer running", STATUS, {}),
    ("do I have a timer set", STATUS, {}),
    ("are there any timers", STATUS, {}),
    ("what timers are running", STATUS, {}),
    ("what timers do I have", STATUS, {}),
    ("how is the timer doing", STATUS, {}),
    ("how's my timer", STATUS, {}),
    ("check the timer", STATUS, {}),
    ("check on my timers", STATUS, {}),
    # A named timer
    ("what's left on the pasta timer", STATUS, {"name": "pasta"}),
    ("how much is left on the pasta timer", STATUS, {"name": "pasta"}),
    ("how much longer on the pasta timer", STATUS, {"name": "pasta"}),
    ("how much longer on the pasta", STATUS, {"name": "pasta"}),
    ("how much longer for the pasta", STATUS, {"name": "pasta"}),
    ("how much time is left for the pasta", STATUS, {"name": "pasta"}),
    ("how long is left for the pasta", STATUS, {"name": "pasta"}),
    ("how much longer on the timer", STATUS, {}),
    ("how much longer on my timer", STATUS, {}),
    ("how is the pasta timer doing", STATUS, {"name": "pasta"}),
    ("is the pasta timer done", STATUS, {"name": "pasta"}),
    ("when does the pasta timer go off", STATUS, {"name": "pasta"}),
    ("check the pasta timer", STATUS, {"name": "pasta"}),
    # More time
    ("add 5 minutes", ADD, {"minutes": 5}),
    ("add five minutes", ADD, {"minutes": 5}),
    ("add 5 more minutes", ADD, {"minutes": 5}),
    ("add another 5 minutes", ADD, {"minutes": 5}),
    ("add 30 seconds", ADD, {"seconds": 30}),
    ("add one more minute", ADD, {"minutes": 1}),
    ("give me 2 more minutes", ADD, {"minutes": 2}),
    ("give it another 10 minutes", ADD, {"minutes": 10}),
    ("I need 5 more minutes", ADD, {"minutes": 5}),
    ("5 more minutes", ADD, {"minutes": 5}),
    ("another 2 minutes", ADD, {"minutes": 2}),
    ("one more minute", ADD, {"minutes": 1}),
    ("add 5 minutes to it", ADD, {"minutes": 5}),
    ("add 5 minutes to the pasta timer", ADD, {"minutes": 5, "name": "pasta"}),
    ("add 1 hour", ADD, {"hours": 1}),
    # Less time
    ("take 5 minutes off", TAKE, {"minutes": 5}),
    ("take off 5 minutes", TAKE, {"minutes": 5}),
    ("remove 2 minutes", TAKE, {"minutes": 2}),
    ("subtract 30 seconds", TAKE, {"seconds": 30}),
    ("5 minutes less", TAKE, {"minutes": 5}),
    # Cancel
    ("cancel it", CANCEL, {}),
    ("cancel that", CANCEL, {}),
    ("cancel my timer", CANCEL, {}),
    ("end the timer", CANCEL, {}),
    ("clear the timer", CANCEL, {}),
    ("delete the timer", CANCEL, {}),
    ("turn off the timer", CANCEL, {}),
    ("never mind the timer", CANCEL, {}),
    ("forget the timer", CANCEL, {}),
    ("cancel the pasta timer", CANCEL, {"name": "pasta"}),
    ("end the pasta timer", CANCEL, {"name": "pasta"}),
    # Pause and resume: before this, the music controls took these
    ("pause the timer", PAUSE, {}),
    ("pause my timer", PAUSE, {}),
    ("pause timer", PAUSE, {}),
    ("hold the timer", PAUSE, {}),
    ("resume the timer", RESUME, {}),
    ("resume timer", RESUME, {}),
    ("unpause the timer", RESUME, {}),
    ("restart the timer", RESUME, {}),
    ("continue the timer", RESUME, {}),
    # Still music
    ("pause", MUSIC, {}),
    ("pause in the living room", MUSIC, {}),
    ("pause the music", MUSIC, {}),
    ("pause the music in the living room", MUSIC, {}),
    ("resume the music", MUSIC, {}),
    ("resume", MUSIC, {}),
    ("resume in the living room", MUSIC, {}),
    ("unpause", MUSIC, {}),
    ("stop the music", MUSIC, {}),
    ("play", MUSIC, {}),
    ("next", MUSIC, {}),
    ("add So What to the queue", MUSIC, {}),
]


class Hub:
    """Just enough of a websocket client for a few calls, standard library only."""

    def __init__(self, url, token):
        u = urlparse(url)
        self.sock = socket.create_connection((u.hostname, u.port or 80), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall(
            (f"GET /api/websocket HTTP/1.1\r\nHost: {u.hostname}\r\n"
             "Upgrade: websocket\r\nConnection: Upgrade\r\n"
             f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head:
            head += self._read(1)
        if b" 101 " not in head.split(b"\r\n", 1)[0]:
            raise RuntimeError("the hub did not open a websocket")
        self.next_id = 0
        self._receive()  # auth_required
        self._send({"type": "auth", "access_token": token})
        if self._receive().get("type") != "auth_ok":
            raise RuntimeError("the hub did not accept HA_TOKEN")

    def _read(self, count):
        data = b""
        while len(data) < count:
            part = self.sock.recv(count - len(data))
            if not part:
                raise RuntimeError("the hub closed the connection")
            data += part
        return data

    def _frame(self, opcode, payload):
        mask = os.urandom(4)
        size = len(payload)
        if size < 126:
            head = struct.pack("!BB", 0x80 | opcode, 0x80 | size)
        elif size < 65536:
            head = struct.pack("!BBH", 0x80 | opcode, 0x80 | 126, size)
        else:
            head = struct.pack("!BBQ", 0x80 | opcode, 0x80 | 127, size)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

    def _send(self, message):
        self._frame(0x1, json.dumps(message).encode())

    def _receive(self):
        text = b""
        while True:
            first, second = self._read(2)
            size = second & 0x7F
            if size == 126:
                size = struct.unpack("!H", self._read(2))[0]
            elif size == 127:
                size = struct.unpack("!Q", self._read(8))[0]
            payload = self._read(size)
            opcode = first & 0x0F
            if opcode == 0x9:  # ping
                self._frame(0xA, payload)
                continue
            if opcode == 0x8:
                raise RuntimeError("the hub closed the connection")
            if opcode in (0x0, 0x1):
                text += payload
                if first & 0x80:
                    return json.loads(text)

    def call(self, message):
        self.next_id += 1
        self._send({"id": self.next_id, **message})
        while True:
            reply = self._receive()
            if reply.get("id") == self.next_id and reply.get("type") == "result":
                if not reply.get("success"):
                    raise RuntimeError(reply.get("error"))
                return reply["result"]


def read_as(result):
    """(what the phrase was read as, its values) from one debug result."""
    if not result or not result.get("match"):
        return "nothing", {}
    if result.get("source") == "trigger":
        return MUSIC, {}
    values = {name: slot.get("value") for name, slot in result.get("details", {}).items()}
    return result["intent"]["name"], values


def same(got, want):
    if isinstance(want, (int, float)):
        try:
            return float(got) == float(want)
        except (TypeError, ValueError):
            return False
    return str(got).strip().lower() == str(want).lower()


def main() -> int:
    hub = Hub(HUB, os.environ["HA_TOKEN"])
    results = hub.call({"type": "conversation/agent/homeassistant/debug",
                        "sentences": [phrase for phrase, _, _ in CASES],
                        "language": "en"})["results"]
    bad = 0
    for (phrase, want, want_values), result in zip(CASES, results):
        got, values = read_as(result)
        ok = got == want and all(same(values.get(k), v) for k, v in want_values.items())
        # A timer phrase must not pick up a name, a room or a length by accident.
        ok = ok and set(values) == set(want_values)
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {phrase!r} -> {got} {values or ''}"
              + ("" if ok else f" (want {want} {want_values or ''})"))
    print(f"{len(CASES)} cases, {bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
