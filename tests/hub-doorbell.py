#!/usr/bin/env python3
"""Checks script.doorbell_route on the live hub (not run in CI).

    set -a && . ./.env && set +a && python3 tests/hub-doorbell.py

Deploy the branch to the hub first (shell_command.config_branch). The route
script only reads its fields and the two time helpers, so this says nothing.
The quiet-hours cases are built from the Night and Morning start times on the
hub, and assume Night starts in the evening and Morning after midnight.
"""
import json
import os
import sys
import urllib.request

HUB = os.environ.get("HA_URL", "http://homeassistant.local")
OFF = {"kef_state": "off", "kef_source": "", "ma_state": "idle"}
NOON = {"mode": "Day", "time": "12:00"}

def cases(night, morning):
    """(fields, expected announce, expected kef)"""
    return [
        # Quiet hours, by the clock and by the mode
        ({**OFF, "mode": "Day", "time": before(night)}, True, "no"),
        ({**OFF, "mode": "Evening", "time": night}, False, "no"),
        ({**OFF, "mode": "Movie", "time": "23:59"}, False, "no"),
        ({**OFF, "mode": "Away", "time": "03:00"}, False, "no"),
        ({**OFF, "mode": "Night", "time": before(morning)}, False, "no"),
        ({**OFF, "mode": "Morning", "time": morning}, True, "no"),
        # Night mode outside the usual hours still keeps quiet
        ({**OFF, "mode": "Night", "time": "12:00"}, False, "no"),
        # Away in the daytime still announces
        ({**OFF, "mode": "Away", "time": "12:00"}, True, "no"),
        # KEF in standby or unreachable: kitchen only
        ({**NOON, "kef_state": "off", "kef_source": "wifi", "ma_state": "idle"}, True, "no"),
        ({**NOON, "kef_state": "unavailable", "kef_source": "", "ma_state": "unavailable"}, True, "no"),
        # TV and record player inputs
        ({**NOON, "kef_state": "on", "kef_source": "tv", "ma_state": "idle"}, True, "input"),
        ({**NOON, "kef_state": "playing", "kef_source": "optical", "ma_state": "idle"}, True, "input"),
        # Music Assistant's own queue on the KEF
        ({**NOON, "kef_state": "playing", "kef_source": "wifi", "ma_state": "playing"}, True, "queue"),
        ({**NOON, "kef_state": "paused", "kef_source": "wifi", "ma_state": "paused"}, True, "queue"),
        # KEF on Wi-Fi with nothing playing
        ({**NOON, "kef_state": "on", "kef_source": "wifi", "ma_state": "idle"}, True, "idle"),
        # A phone streaming to the KEF, Bluetooth, USB: KEF untouched
        ({**NOON, "kef_state": "playing", "kef_source": "wifi", "ma_state": "idle"}, True, "no"),
        ({**NOON, "kef_state": "playing", "kef_source": "wifi", "ma_state": "paused"}, True, "no"),
        ({**NOON, "kef_state": "playing", "kef_source": "bluetooth", "ma_state": "idle"}, True, "no"),
        ({**NOON, "kef_state": "on", "kef_source": "usb", "ma_state": "idle"}, True, "no"),
        # KEF on the TV input in quiet hours: nothing anywhere
        ({"mode": "Night", "time": "23:00", "kef_state": "on", "kef_source": "tv", "ma_state": "idle"}, False, "no"),
    ]


def state(entity_id):
    req = urllib.request.Request(
        f"{HUB}/api/states/{entity_id}",
        headers={"Authorization": f"Bearer {os.environ['HA_TOKEN']}"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)["state"]


def before(hhmm):
    """One minute earlier, as HH:MM."""
    minutes = (int(hhmm[:2]) * 60 + int(hhmm[3:]) - 1) % 1440
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def route(fields):
    req = urllib.request.Request(
        f"{HUB}/api/services/script/doorbell_route?return_response",
        data=json.dumps(fields).encode(),
        headers={"Authorization": f"Bearer {os.environ['HA_TOKEN']}",
                 "Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.load(resp)["service_response"]


def main() -> int:
    bad = 0
    all_cases = cases(state("input_datetime.night_starts")[:5],
                      state("input_datetime.morning_starts")[:5])
    for fields, announce, kef in all_cases:
        try:
            got = route(fields)
        except Exception as err:  # noqa: BLE001 - report and count
            got = {"error": str(err)}
        ok = got.get("announce") is announce and got.get("kef") == kef
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {fields} -> {got} (want {announce}/{kef})")
    print(f"{len(all_cases)} cases, {bad} failed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
