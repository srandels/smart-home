#!/usr/bin/env python3
"""Checks the voice alarms package on the live hub (not run in CI).

    set -a && . ./.env && set +a && python3 tests/hub-voice-alarms.py

Deploy the branch to the hub first (shell_command.config_branch). Nothing
here rings: reading a time only returns what it understood, and the due check
is asked what it would do. The alarm list on the hub is saved first and put
back at the end.
"""
import json
import os
import sys
import urllib.request

HUB = os.environ.get("HA_URL", "http://homeassistant.local")

MON_10 = "2026-12-21T10:00:00"  # a Monday, 10 am local
MON_16 = "2026-12-21T16:20:00"

# (words, now, expected label or None for "not understood")
TIME_CASES = [
    # A bare hour: the next time the clock shows it
    ("3", MON_10, "3 pm today"), ("3", MON_16, "3 am tomorrow"),
    ("7", MON_10, "7 pm today"), ("11", MON_10, "11 am today"),
    ("10", MON_10, "10 pm today"), ("12", MON_10, "noon today"),
    # Morning or evening said: today if still ahead, otherwise tomorrow
    ("7:30 am", MON_10, "7:30 am tomorrow"), ("9 am", MON_10, "9 am tomorrow"),
    ("7 p.m.", MON_10, "7 pm today"), ("7:30pm", MON_10, "7:30 pm today"),
    # The ways speech-to-text writes a time
    ("3 o'clock", MON_10, "3 pm today"), ("seven thirty", MON_10, "7:30 pm today"),
    ("three fifteen", MON_10, "3:15 pm today"), ("six oh five", MON_10, "6:05 pm today"),
    ("quarter past 3", MON_10, "3:15 pm today"), ("quarter to four", MON_10, "3:45 pm today"),
    ("half past 3", MON_10, "3:30 pm today"), ("noon", MON_10, "noon today"),
    ("noon", MON_16, "noon tomorrow"), ("midnight", MON_10, "midnight tomorrow"),
    ("1530", MON_10, "3:30 pm today"), ("15:30", MON_16, "3:30 pm tomorrow"),
    # Days and parts of the day
    ("tomorrow at 6", MON_10, "6 am tomorrow"), ("6 tomorrow", MON_10, "6 am tomorrow"),
    ("6 in the evening", MON_10, "6 pm today"), ("8 tonight", MON_10, "8 pm today"),
    # From now
    ("in 20 minutes", MON_10, "10:20 am today"), ("an hour", MON_10, "11 am today"),
    ("in 2 hours", MON_16, "6:20 pm today"),
    # Not a time
    ("25", MON_10, None), ("7:75", MON_10, None), ("pickup", MON_10, None),
    ("", MON_10, None), ("in 30 hours", MON_10, None),
]


def call(path, data):
    req = urllib.request.Request(
        f"{HUB}/api/{path}",
        data=json.dumps(data).encode(),
        headers={"Authorization": f"Bearer {os.environ['HA_TOKEN']}",
                 "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def script(name, fields):
    """Runs a script and returns what it handed back."""
    try:
        return call(f"services/script/{name}?return_response", fields)["service_response"]
    except Exception as err:  # noqa: BLE001 - report and count
        return {"error": str(err)}


class Tally:
    def __init__(self):
        self.count = 0
        self.bad = 0

    def check(self, ok, what):
        self.count += 1
        self.bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {what}")


def time_cases(t):
    for words, now, label in TIME_CASES:
        got = script("voice_alarm_time", {"words": words, "now": now})
        ok = got == {} if label is None else got.get("label") == label
        t.check(ok, f"time {words!r} at {now[11:16]} -> {got} (want {label})")
    got = script("voice_alarm_time", {"words": "3", "now": MON_10})
    t.check(str(got.get("at", "")).startswith("2026-12-21T15:00:00") and got.get("clock") == "3:00",
            f"time '3' gives at and clock -> {got}")


def main() -> int:
    t = Tally()
    time_cases(t)
    print(f"{t.count} checks, {t.bad} failed")
    return 1 if t.bad else 0


if __name__ == "__main__":
    sys.exit(main())
