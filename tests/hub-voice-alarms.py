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
import datetime
import sys
import time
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


def alarms():
    """The alarm list on the hub, or None if the sensor is not there."""
    req = urllib.request.Request(
        f"{HUB}/api/states/sensor.voice_alarms",
        headers={"Authorization": f"Bearer {os.environ['HA_TOKEN']}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.load(resp)["attributes"].get("alarms") or []
    except Exception:  # noqa: BLE001 - a missing sensor fails the checks that read it
        return None


def settled(count):
    """Waits up to 5 s for the list to hold that many alarms, then returns it."""
    for _ in range(25):
        got = alarms()
        if got is not None and len(got) == count:
            return got
        time.sleep(0.2)
    return alarms()


def store(op, **fields):
    return script("voice_alarm_store", {"op": op, **fields})


def restore(saved):
    store("clear")
    for item in saved or []:
        store("add", at=item["at"], name=item["name"], clock=item["clock"])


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


def store_cases(t):
    day = "2031-03-04T"  # far ahead, so nothing here ever comes due
    got = store("clear")
    t.check(got.get("ok") is True and settled(0) == [], f"store clear -> {got}")
    store("add", at=f"{day}16:00:00-05:00", name="Pickup ", clock="4:00")
    store("add", at=f"{day}14:00:00-05:00", name="", clock="2:00")
    got = settled(2) or []
    t.check([a.get("clock") for a in got] == ["2:00", "4:00"], f"store add keeps them in time order -> {got}")
    t.check([a.get("name") for a in got] == ["", "pickup"], "store add tidies the name")
    t.check(len({a.get("id") for a in got}) == 2 and all(a.get("id") for a in got), "store add gives each an id")
    store("remove", ids=[got[0]["id"]] if got else [])
    got = settled(1) or []
    t.check([a.get("clock") for a in got] == ["4:00"], f"store remove takes only that one -> {got}")
    for n in range(9):
        store("add", at=f"{day}17:{n:02d}:00-05:00", name="", clock=f"5:{n:02d}")
    t.check(len(settled(10) or []) == 10, "store holds 10")
    got = store("add", at=f"{day}18:00:00-05:00", name="", clock="6:00")
    t.check(got.get("ok") is False and got.get("reason") == "full" and len(settled(10) or []) == 10,
            f"store refuses an 11th -> ok {got.get('ok')}, reason {got.get('reason')}")
    store("clear")
    t.check(settled(0) == [], "store clear empties it")


def say(text):
    """What the assistant answers to a typed sentence."""
    try:
        got = call("conversation/process", {"text": text, "language": "en"})
        return got["response"]["speech"]["plain"]["speech"]
    except Exception as err:  # noqa: BLE001 - report and count
        return f"error: {err}"


def label(at, now):
    """How an alarm at that moment is said back."""
    if at.minute == 0 and at.hour in (0, 12):
        said = "noon" if at.hour else "midnight"
    else:
        said = f"{at.hour % 12 or 12}" + (f":{at.minute:02d}" if at.minute else "") + (" am" if at.hour < 12 else " pm")
    return said + (" today" if at.date() == now.date() else " tomorrow")


def phrase_cases(t):
    """Typed sentences, through the same assistant the voice unit uses."""
    now = datetime.datetime.now()
    first = now.replace(minute=0, second=0, microsecond=0) + datetime.timedelta(hours=3)
    second = first + datetime.timedelta(hours=1)
    words = {"T1": f"{first.hour:02d}:00", "T2": f"{second.hour:02d}:00",
             "L1": label(first, now), "L2": label(second, now)}
    store("clear")
    settled(0)
    steps = [
        ("set an alarm for {T1}", "Alarm set for {L1}."),
        ("set a pickup alarm for {T2}", "Pickup alarm set for {L2}."),
        ("what alarms are set", "2 alarms: {L1}; {L2}, pickup."),
        ("cancel my alarm", "You have 2 alarms: {L1}; {L2}, pickup. Say which one."),
        ("cancel the dentist alarm", "There's no dentist alarm."),
        ("cancel the pickup alarm", "Cancelled the {L2} alarm."),
        ("what alarms are set", "One alarm: {L1}."),
        ("cancel my alarm", "Cancelled the {L1} alarm."),
        ("what alarms are set", "No alarms are set."),
        ("set an alarm for banana", "I didn't catch the time."),
        ("cancel all alarms", "No alarms are set."),
        ("cancel my alarm", "No alarms are set."),
        # By the time, and all at once
        ("set an alarm for {T1}", "Alarm set for {L1}."),
        ("set an alarm at {T2}", "Alarm set for {L2}."),
        ("cancel the alarm for {T1}", "Cancelled the {L1} alarm."),
        ("cancel all alarms", "Cancelled the {L2} alarm."),
        ("set an alarm for {T1}", "Alarm set for {L1}."),
        ("set a nap alarm for {T2}", "Nap alarm set for {L2}."),
        ("cancel all my alarms", "Cancelled 2 alarms."),
    ]
    for text, want in steps:
        got = say(text.format(**words))
        t.check(got == want.format(**words), f"say {text.format(**words)!r} -> {got!r} (want {want.format(**words)!r})")
    t.check(settled(0) == [], "say: the list ends empty")
    # A time counted from now
    got = say("set an alarm in 90 minutes")
    t.check(got.startswith("Alarm set for ") and len(settled(1) or []) == 1, f"say 'set an alarm in 90 minutes' -> {got!r}")
    store("clear")
    settled(0)
    # Timers stay the assistant's own
    got = say("set a timer for 5 minutes")
    t.check("alarm" not in got.lower() and settled(0) == [], f"say 'set a timer for 5 minutes' is not ours -> {got!r}")


def due_cases(t):
    """What the due check would do at a given moment. dry_run: nothing rings or leaves."""
    day = "2031-03-04T"
    store("clear")
    store("add", at=f"{day}14:00:00-05:00", name="", clock="2:00")
    store("add", at=f"{day}14:00:00-05:00", name="pickup", clock="2:00")
    store("add", at=f"{day}15:00:00-05:00", name="", clock="3:00")
    settled(3)
    for now, ring, late in [("13:59:59", 0, 0), ("14:00:00", 2, 0), ("14:04:59", 2, 0),
                            ("14:05:01", 0, 2), ("15:00:30", 1, 2)]:
        got = script("voice_alarm_due", {"now": f"{day}{now}", "dry_run": True})
        ok = len(got.get("ring", "x")) == ring and len(got.get("late", "x")) == late
        t.check(ok, f"due at {now} -> rings {got.get('ring')}, late {got.get('late')} (want {ring} and {late})")
    got = script("voice_alarm_due", {"now": f"{day}14:00:00", "dry_run": True})
    t.check(sorted(a.get("name") for a in got.get("ring", [])) == ["", "pickup"], "due hands over the alarms themselves")
    t.check(len(settled(3) or []) == 3, "due with dry_run leaves the list alone")
    store("clear")
    settled(0)


def main() -> int:
    t = Tally()
    time_cases(t)
    saved = alarms()
    try:
        store_cases(t)
        phrase_cases(t)
        due_cases(t)
    finally:
        restore(saved)
    print(f"{t.count} checks, {t.bad} failed")
    return 1 if t.bad else 0


if __name__ == "__main__":
    sys.exit(main())
