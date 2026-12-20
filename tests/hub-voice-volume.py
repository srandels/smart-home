#!/usr/bin/env python3
"""Checks script.voice_volume_level on the live hub (not run in CI).

    set -a && . ./.env && set +a && python3 tests/hub-voice-volume.py

Deploy the branch to the hub first (shell_command.config_branch). The script
only reads its fields and answers which level a change of house mode calls
for, so this changes no volume.
"""
import json
import os
import sys
import urllib.request

HUB = os.environ.get("HA_URL", "http://homeassistant.local")

# (mode, from_mode, expected level). An empty from_mode means no mode was
# left: the voice assistant came back from being unreachable.
CASES = [
    ("Morning", "Night", ""),          # quiet to quiet
    ("Day", "Morning", "normal"),
    ("Evening", "Day", ""),            # normal to normal: a hand-set volume holds
    ("Night", "Evening", "quiet"),
    ("Night", "Day", "quiet"),         # midsummer: Night before sunset
    ("Evening", "Morning", "normal"),  # a restart that spans Day
    ("Away", "Day", ""),
    ("Movie", "Evening", ""),
    ("Day", "Away", "normal"),         # home again
    ("Night", "Movie", "quiet"),
    ("Night", "", "quiet"),            # device came back
    ("Day", "", "normal"),
    ("Away", "", ""),
    ("", "", ""),                      # mode unknown
    ("unavailable", "Day", ""),
]


def level(mode, from_mode):
    req = urllib.request.Request(
        f"{HUB}/api/services/script/voice_volume_level?return_response",
        data=json.dumps({"mode": mode, "from_mode": from_mode}).encode(),
        headers={"Authorization": f"Bearer {os.environ['HA_TOKEN']}",
                 "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)["service_response"]


def main() -> int:
    bad = 0
    for mode, from_mode, want in CASES:
        try:
            got = level(mode, from_mode)
        except Exception as err:  # noqa: BLE001 - report and count
            got = {"error": str(err)}
        ok = got.get("level") == want
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {from_mode or '-'} -> {mode or '-'}: {got} (want {want!r})")
    print(f"{len(CASES)} cases, {bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
