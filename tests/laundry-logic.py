#!/usr/bin/env python3
"""Runs the templates in homeassistant/packages/laundry.yaml with a fake clock.

The templates are read from the package itself, so this checks what the hub
runs. Needs pyyaml and jinja2. Run through tests/test-laundry.sh.
"""
import sys
from datetime import datetime, timedelta
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import yaml
from jinja2 import Environment, StrictUndefined

PACKAGE = Path(__file__).parent.parent / "homeassistant/packages/laundry.yaml"
TZ = ZoneInfo("America/New_York")
pkg = yaml.safe_load(PACKAGE.read_text())
autos = {a["id"]: a for a in pkg["automation"]}
due_template = pkg["template"][0]["binary_sensor"][0]["state"]
fails = 0


def check(name, got, want):
    global fails
    if got == want:
        print(f"ok   - {name}")
    else:
        fails += 1
        print(f"FAIL - {name}: got {got!r}, want {want!r}")


env = Environment(undefined=StrictUndefined)
env.tests["gt"] = lambda a, b: a > b
compiled = lru_cache(env.from_string)


def render(template, states, at, **variables):
    """Render like Home Assistant: states are strings, datetimes have a timestamp."""
    def state(entity):
        return states.get(entity, "unknown")

    def attr(entity, name):
        value = states.get(entity)
        return value.timestamp() if name == "timestamp" and value else None

    context = dict(
        states=state, state_attr=attr, is_state=lambda e, s: state(e) == s,
        now=lambda: at, timedelta=timedelta,
        as_datetime=lambda v: datetime.fromtimestamp(v, ZoneInfo("UTC"))
        if isinstance(v, (int, float)) else datetime.fromisoformat(v),
        as_local=lambda v: v.astimezone(TZ),
    )
    out = compiled(str(template)).render(**context, **variables).strip()
    return {"True": True, "False": False}.get(out, out)


def when(text):
    return datetime.fromisoformat(text).replace(tzinfo=TZ)


def track(trigger, load, dryer="power_off"):
    states = {"input_select.laundry_load": load, "sensor.dryer_current_status": dryer}
    done = {}
    for name, template in autos["laundry_track"]["variables"].items():
        done[name] = render(template, states, when("2026-12-21T12:00"),
                            trigger=SimpleNamespace(id=trigger), **done)
    return done["next"]


def reminders(ready, until, load="ready", away=None):
    """Step a minute at a time, noting each reminder, as the hub would.

    away is (left, back): nobody home between those times.
    """
    at, end, said = when(ready), when(until), []
    states = {"input_select.laundry_load": load,
              "input_datetime.laundry_ready": at,
              "input_datetime.laundry_reminded": at - timedelta(days=2)}
    left, back = (when(t) for t in away) if away else (end, end)
    while at <= end:
        states["zone.home"] = "0" if left <= at < back else "1"
        if render(due_template, states, at) is True:
            said.append(at.strftime("%a %H:%M"))
            states["input_datetime.laundry_reminded"] = at
        at = (at.astimezone(ZoneInfo("UTC")) + timedelta(minutes=1)).astimezone(TZ)
    return said


# Where the load is
check("wash ends, dryer free", track("washed", "empty"), "ready")
check("wash ends, dryer running", track("washed", "empty", "running"), "waiting_for_dryer")
check("wash ends, dryer cooling", track("washed", "empty", "cooling"), "waiting_for_dryer")
check("washed again while waiting", track("washed", "ready"), "ready")
check("that dryer load carries on", track("dryer", "waiting_for_dryer", "cooling"), "waiting_for_dryer")
check("that dryer load is paused", track("dryer", "waiting_for_dryer", "pause"), "waiting_for_dryer")
check("that dryer load ends", track("dryer", "waiting_for_dryer", "end"), "ready")
check("it ends in wrinkle care", track("dryer", "waiting_for_dryer", "wrinkle_care"), "ready")
check("the dryer starts: load moved", track("dryer", "ready", "running"), "empty")
check("wrinkle care is not a start", track("dryer", "ready", "wrinkle_care"), "ready")
check("dryer switched on, not started", track("dryer", "ready", "initial"), "ready")
for gone in ("unavailable", "unknown"):
    check(f"dryer {gone}, waiting for it", track("dryer", "waiting_for_dryer", gone), "waiting_for_dryer")
    check(f"dryer {gone}, load ready", track("dryer", "ready", gone), "ready")
check("hub starts with the dryer running", track("start", "ready", "running"), "empty")
check("hub starts, nothing changed", track("start", "ready"), "ready")
check("a new wash starts", track("washer_started", "ready"), "empty")
check("someone says it is moved", track("said", "waiting_for_dryer", "running"), "empty")
check("dryer runs with no wet load", track("dryer", "empty", "running"), "empty")

# When reminders come
DAYS = "2026-12-24T23:00"
check("midday load", reminders("2026-12-21T10:00", DAYS), ["Mon 10:45", "Mon 12:00", "Tue 07:00"])
check("evening load", reminders("2026-12-21T18:13", DAYS), ["Mon 18:58", "Mon 20:13", "Tue 07:00"])
check("late load: held ones become one", reminders("2026-12-21T22:46", DAYS), ["Mon 23:31", "Tue 07:00"])
check("overnight load: one at 7", reminders("2026-12-21T02:00", DAYS), ["Mon 07:00"])
check("load just before 7", reminders("2026-12-21T06:30", DAYS), ["Mon 07:15", "Mon 08:30"])
check("nothing while the dryer is busy", reminders("2026-12-21T10:00", DAYS, "waiting_for_dryer"), [])
check("nothing with no load", reminders("2026-12-21T10:00", DAYS, "empty"), [])
check("out for both: one on return", reminders("2026-12-21T10:00", "2026-12-21T23:00", away=("2026-12-21T10:30", "2026-12-21T15:20")),
      ["Mon 15:20"])
check("out for the first only", reminders("2026-12-21T10:00", "2026-12-21T23:00", away=("2026-12-21T10:30", "2026-12-21T11:10")),
      ["Mon 11:10", "Mon 12:00"])
check("back before any was due", reminders("2026-12-21T10:00", "2026-12-21T23:00", away=("2026-12-21T10:10", "2026-12-21T10:40")),
      ["Mon 10:45", "Mon 12:00"])
check("back in the night: waits for 7", reminders("2026-12-21T19:00", DAYS, away=("2026-12-21T19:10", "2026-12-22T01:00")),
      ["Tue 07:00"])
check("away overnight: one on return", reminders("2026-12-21T19:00", DAYS, away=("2026-12-21T19:10", "2026-12-22T11:00")),
      ["Tue 11:00"])
check("already reminded, then out: nothing on return", reminders("2026-12-21T10:00", "2026-12-21T23:00", away=("2026-12-21T12:30", "2026-12-21T15:00")),
      ["Mon 10:45", "Mon 12:00"])
check("clocks go back overnight", reminders("2026-10-31T20:00", "2026-11-02T12:00"),
      ["Sat 20:45", "Sat 22:00", "Sun 07:00"])

# What is said
def said(minutes):
    at = when("2026-12-21T20:00")
    states = {"input_datetime.laundry_washed": at - timedelta(minutes=minutes)}
    return render(autos["laundry_reminder"]["variables"]["message"], states, at)


check("45 minutes", said(45.5), "The washer finished 45 minutes ago and still needs moving.")
check("an hour", said(70), "The washer finished about an hour ago and still needs moving.")
check("2 hours", said(120), "The washer finished about 2 hours ago and still needs moving.")
check("overnight", said(494), "The washer finished about 8 hours ago and still needs moving.")


def done(machine, load):
    states = {"input_select.laundry_load": load}
    return render(autos["laundry_load_done"]["variables"]["message"], states,
                  when("2026-12-21T12:00"), trigger=SimpleNamespace(id=machine))


WET = "The dryer is done, and there's a wet load waiting in the washer."
check("washer done", done("washer", "ready"), "The washer is done.")
check("dryer done", done("dryer", "empty"), "The dryer is done.")
check("dryer done, wet load waiting", done("dryer", "waiting_for_dryer"), WET)
check("same, load already marked ready", done("dryer", "ready"), WET)


def fault(machine, kind):
    trigger = SimpleNamespace(id=machine, to_state=SimpleNamespace(attributes=SimpleNamespace(event_type=kind)))
    return render(autos["laundry_fault"]["variables"]["message"], {}, when("2026-12-21T12:00"), trigger=trigger)


check("washer cannot drain", fault("washer", "water_drain_error"), "The washer needs attention: it can't drain.")
check("dryer failed", fault("dryer", "drying_failed"), "The dryer needs attention: the cycle didn't finish.")
check("a fault not listed", fault("washer", "some_new_error"), "The washer needs attention: some new error.")

print("all passed" if not fails else f"{fails} failed")
sys.exit(1 if fails else 0)
