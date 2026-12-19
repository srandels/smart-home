#!/usr/bin/env python3
"""Checks "what's playing" by voice on the live hub (not run in CI).

    set -a && . ./.env && set +a && python3 tests/hub-whats-playing.py

Deploy the branch to the hub first (shell_command.config_branch). Two parts:
the wording, from script.voice_music_describe, which only reads its fields;
and the phrases, typed to Assist, which must be answered with whatever
sensor.now_playing says at that moment. Nothing is played or changed.
"""
import json
import os
import sys
import urllib.request

HUB = os.environ.get("HA_URL", "http://homeassistant.local")
ROOM = {"room_name": "Living Room"}
NOTHING = "Nothing is playing in the Living Room."

# (fields, expected answer)
WORDING = [
    ({"title": "So What", "artist": "Miles Davis", "source": "Streaming", "playing": True},
     "So What by Miles Davis."),
    ({"title": "So What", "artist": "Miles Davis", "source": "WiiM", "playing": True},
     "So What by Miles Davis."),
    ({"title": "Morning Show", "artist": "", "source": "Streaming", "playing": True},
     "Morning Show."),
    ({"title": "Vinyl", "artist": "", "source": "Turntable", "playing": True},
     "A record on the turntable."),
    ({"title": "TV", "artist": "", "source": "TV", "playing": True},
     "The TV."),
    ({"title": "Severance", "artist": "", "source": "Apple TV", "playing": True},
     "Severance, on the Apple TV."),
    # Paused, off, or the sensor not there
    ({"title": "So What", "artist": "Miles Davis", "source": "Streaming", "playing": False}, NOTHING),
    ({"title": "Nothing", "artist": "", "source": "", "playing": False}, NOTHING),
    ({"title": "unavailable", "artist": "", "source": "", "playing": ""}, NOTHING),
    ({"title": "", "artist": "", "source": "Streaming", "playing": True}, NOTHING),
]

PHRASES = [
    "what song is playing",
    "what's playing",
    "what is playing",
    "what's playing in the living room",
    "what song is this",
    "what is this song",
    "what's this song called",
    "what album is this",
    "which track is playing",
    "what music is playing in the living room",
    "who is this",
    "who sings this",
    "who's singing",
    "what are we listening to",
    "what am I listening to",
]


def call(path, body):
    req = urllib.request.Request(
        f"{HUB}/api/{path}",
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Bearer {os.environ['HA_TOKEN']}",
                 "Content-Type": "application/json"},
        method="POST" if body is not None else "GET",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)


def describe(fields):
    return call("services/script/voice_music_describe?return_response",
                {**ROOM, **fields})["service_response"].get("text")


def ask(text):
    return call("conversation/process",
                {"text": text, "language": "en"})["response"]["speech"]["plain"]["speech"]


def main() -> int:
    bad = 0
    for fields, want in WORDING:
        try:
            got = describe(fields)
        except Exception as err:  # noqa: BLE001 - report and count
            got = f"error: {err}"
        ok = got == want
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {fields} -> {got!r} (want {want!r})")

    # What the phrases should be answered with right now.
    try:
        now = call("states/sensor.now_playing", None)
        attrs = now["attributes"]
        want = describe({"title": now["state"], "artist": attrs.get("artist", ""),
                         "source": attrs.get("source", ""), "playing": attrs.get("playing", "")})
    except Exception as err:  # noqa: BLE001
        want = f"error: {err}"
    for text in PHRASES:
        try:
            got = ask(text)
        except Exception as err:  # noqa: BLE001
            got = f"error: {err}"
        ok = got == want
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {text!r} -> {got!r} (want {want!r})")

    print(f"{len(WORDING) + len(PHRASES)} cases, {bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
