#!/usr/bin/env python3
"""Checks script.tree_jingle_route on the live hub (not run in CI).

    set -a && . ./.env && set +a && python3 tests/hub-christmas-trees.py

Deploy the branch to the hub first (shell_command.config_branch). The route
script only reads its fields, so this plays nothing.
"""
import json
import os
import sys
import urllib.request

HUB = os.environ.get("HA_URL", "http://homeassistant.local")
IN_SEASON = "2026-12-20"

# (fields, expected play, expected restore)
CASES = [
    # Season edges
    ({"kef_state": "off", "kef_source": "", "ma_state": "idle", "today": "2026-11-30"}, "none", "none"),
    ({"kef_state": "off", "kef_source": "", "ma_state": "idle", "today": "2026-12-01"}, "kef", "off"),
    ({"kef_state": "off", "kef_source": "", "ma_state": "idle", "today": "2027-01-06"}, "kef", "off"),
    ({"kef_state": "off", "kef_source": "", "ma_state": "idle", "today": "2027-01-07"}, "none", "none"),
    ({"kef_state": "off", "kef_source": "", "ma_state": "idle", "today": "2027-02-01"}, "none", "none"),
    # KEF in standby
    ({"kef_state": "off", "kef_source": "wifi", "ma_state": "idle"}, "kef", "off"),
    # TV and record player inputs, playing or not
    ({"kef_state": "on", "kef_source": "tv", "ma_state": "idle"}, "kef", "input"),
    ({"kef_state": "playing", "kef_source": "optical", "ma_state": "idle"}, "kef", "input"),
    # Music Assistant's own queue on the KEF
    ({"kef_state": "playing", "kef_source": "wifi", "ma_state": "playing"}, "kef", "queue"),
    ({"kef_state": "paused", "kef_source": "wifi", "ma_state": "paused"}, "kef", "queue"),
    # KEF on Wi-Fi with nothing playing
    ({"kef_state": "on", "kef_source": "wifi", "ma_state": "idle"}, "kef", "none"),
    ({"kef_state": "idle", "kef_source": "wifi", "ma_state": "off"}, "kef", "none"),
    # A phone streaming to the KEF, Bluetooth, USB
    ({"kef_state": "playing", "kef_source": "wifi", "ma_state": "idle"}, "voice", "none"),
    # A phone streaming while Music Assistant sits paused from earlier.
    ({"kef_state": "playing", "kef_source": "wifi", "ma_state": "paused"}, "voice", "none"),
    ({"kef_state": "playing", "kef_source": "bluetooth", "ma_state": "idle"}, "voice", "none"),
    ({"kef_state": "on", "kef_source": "usb", "ma_state": "idle"}, "voice", "none"),
    # KEF unreachable
    ({"kef_state": "unavailable", "kef_source": "", "ma_state": "unavailable"}, "voice", "none"),
]


def route(fields):
    data = json.dumps({"today": IN_SEASON, **fields}).encode()
    req = urllib.request.Request(
        f"{HUB}/api/services/script/tree_jingle_route?return_response",
        data=data,
        headers={"Authorization": f"Bearer {os.environ['HA_TOKEN']}",
                 "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)["service_response"]


def main() -> int:
    bad = 0
    for fields, play, restore in CASES:
        try:
            got = route(fields)
        except Exception as err:  # noqa: BLE001 - report and count
            got = {"error": str(err)}
        ok = got.get("play") == play and got.get("restore") == restore
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {fields} -> {got} (want {play}/{restore})")
    print(f"{len(CASES)} cases, {bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
