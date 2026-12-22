#!/usr/bin/env bash
# scripts/light-scene.py: a scene file becomes the right frames and a hub
# script, mistakes are reported, and every saved scene is up to date with its
# scene file. Uses the example layout; no hub needed.
set -eu
cd "$(dirname "$0")/.."

python3 - <<'PY'
import importlib.util
import json

import yaml

spec = importlib.util.spec_from_file_location("ls", "scripts/light-scene.py")
ls = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ls)

layout = yaml.safe_load(open("homeassistant/light_layout.example.yaml"))
palette = yaml.safe_load(open("homeassistant/light_scenes/palette.yaml"))

scene = yaml.safe_load("""
name: Test
step: 10
fade: 5
levels: {default: 2, violet: 5}
layers:
  - where: {room: [entryway, dining_room, kitchen]}
    colour: "off"
  - where: {fixture: dining_chandelier}
    pattern: [red, violet, violet]
    shift: 1
  - where: {fixture: kitchen_peninsula}
    order: -x
    sequence: [amber, candle]
    hold: 2
  - where: {room: kitchen, nearest: {to: dining_table, count: 1}}
    colour: cyan
    level: 9
""")
frames, problems, waiting = ls.compile_scene(scene, layout, palette)
assert problems == [] and waiting == [], (problems, waiting)
# The ring repeats every 3 steps, the pendants every 4: 12 steps in all.
assert len(frames) == 12, len(frames)
ring = [f"light.dining_chandelier_{n}" for n in range(1, 7)]
assert [frames[0][e]["name"] for e in ring] == ["red", "violet", "violet"] * 2
assert [frames[1][e]["name"] for e in ring] == ["violet", "red", "violet"] * 2
assert frames[0][ring[1]]["b"] == 5 and frames[0][ring[0]]["b"] == 2
# A later layer repaints an earlier one; untouched bulbs of the first stay off.
assert frames[0]["light.entryway_1"] == {"b": 0}
assert frames[0]["light.kitchen_sink"] == {"b": 0}
# Nearest the dining table in the kitchen is a peninsula pendant: cyan wins.
near = [e for e, p in frames[0].items() if p.get("name") == "cyan"]
assert len(near) == 1 and "kitchen_peninsula" in near[0] and frames[0][near[0]]["b"] == 9
other = "light.kitchen_peninsula_2" if near[0].endswith("_1") else "light.kitchen_peninsula_1"
assert frames[0][other]["hs"] == [28, 100] and frames[2][other]["k"] == 2200
assert frames[0][other] == frames[1][other]

# Calls: a fixture all one paint is addressed as one light; off comes last.
calls = ls.calls(frames[0], layout)
assert {"e": ["light.entryway"], "b": 0} in calls or any(
    "light.entryway" in c["e"] and c["b"] == 0 for c in calls), calls
assert calls[-1]["b"] == 0 and all("name" not in c for c in calls)
# Only lights lit in every step keep the scene alive.
assert [w["e"] for w in ls.lit_fixtures(frames, layout)] == [
    "light.dining_chandelier", "light.kitchen_peninsula"]
# Daylight following is held off every light the scene touches.
held = ls.holds(frames, layout)
assert held["switch.adaptive_lighting_kitchen"] == [
    "light.kitchen_peninsula", "light.kitchen_sink", "light.dining_chandelier"], held
assert held["switch.adaptive_lighting_entryway"] == ["light.entryway"]

# For the hub, the scene is cut up by room, and a room repeats after its own
# number of steps: the ring every 3, the kitchen (pendants) every 4.
ls.stamp = lambda path=None: "test"
parts = ls.by_room(frames, layout)
assert list(parts) == ["kitchen", "dining_room", "entryway"], list(parts)
assert [len(p["frames"]) for p in parts.values()] == [4, 3, 1]
assert parts["dining_room"]["avg"] == {"light.dining_chandelier": 4.0}  # 2, 5, 5
assert parts["entryway"] == {"avg": {"light.entryway": 0.0},
                             "frames": [[{"l": "light.entryway", "e": ["light.entryway"], "b": 0}]]}
built = yaml.safe_load(ls.build("test.yaml", scene, frames, layout))["script"]
assert built["scene_data_test"]["sequence"][0]["variables"]["data"] == {"fade": 5, "rooms": parts}
assert built["test"]["sequence"] == [{"action": "script.light_scene_set", "data": {
    "rooms": list(parts), "scene": "test"}}]
rooms = yaml.safe_load(ls.build_rooms({"test": ({**scene, "look": "X"}, ["kitchen"])}, layout))
index = rooms["script"]["scene_data_rooms"]["sequence"][0]["variables"]["data"]
assert index["scenes"] == {"test": {"step": 10, "rooms": ["kitchen"]}}
assert index["rooms"]["dining_room"]["following"] == {
    "light.dining_chandelier": "switch.adaptive_lighting_kitchen"}
# A room only offers the scenes that reach it.
selects = {s["name"]: s for s in rooms["template"][0]["select"]}
assert "Test X" in selects["Kitchen Scene"]["options"]
assert "Test X" not in selects["Entryway Scene"]["options"]
assert "light.kitchen_sink" in rooms["light"][0]["entities"]

# A scene that does not move has one frame and no loop.
still = {"name": "Still", "rest": "leave", "layers": [{"where": {"fixture": "entryway"}, "colour": "amber"}]}
frames, problems, _ = ls.compile_scene(still, layout, palette)
assert problems == [] and len(frames) == 1

# A light no layer names, in a room scenes cover, goes with the lights around
# it: the nearest painted bulb of its own room, its own kind first; failing
# that, of the other rooms. So a light added to the house is in every scene.
import copy
grown = copy.deepcopy(layout)
grown["rooms"]["office"] = {"outline": []}
def can(name, room, *spots):
    return {"light": f"light.{name}", "room": room, "kind": "can", "bulbs": [
        {"entity": f"light.{name}_{n}", "x": x, "y": y, "z": 9} for n, (x, y) in enumerate(spots, 1)]}
grown["fixtures"]["kitchen_ceiling"] = can("kitchen_ceiling", "kitchen", (8, 20), (16, 20))
grown["fixtures"]["kitchen_cabinets"] = can("kitchen_cabinets", "kitchen", (10, 14.5), (15, 14.5))
grown["fixtures"]["downstairs_hallway"] = can("downstairs_hallway", "downstairs_hallway", (5, 20))
grown["fixtures"]["office_ceiling"] = can("office_ceiling", "office", (5, 19))
named = {"name": "Named", "step": 10, "layers": [
    {"where": {"fixture": "kitchen_ceiling"}, "pattern": ["red", "cyan"], "shift": 1},
    {"where": {"fixture": ["kitchen_peninsula", "kitchen_sink", "dining_chandelier"]}, "colour": "violet"},
    {"where": {"fixture": "entryway"}, "colour": "off"}]}
frames, problems, waiting = ls.compile_scene(named, grown, palette)
assert problems == [] and waiting == [], (problems, waiting)
for frame in frames:  # and it moves with them
    assert frame["light.kitchen_cabinets_1"] == frame["light.kitchen_ceiling_2"]
    assert frame["light.kitchen_cabinets_2"] == frame["light.kitchen_ceiling_2"]
    # As one light: a bulb with no power holds up a command of its own for
    # seconds, but not one to its group.
    sent = [e for call in ls.calls(frame, grown) for e in call["e"]]
    assert "light.kitchen_cabinets" in sent and "light.kitchen_cabinets_1" not in sent
    assert frame["light.downstairs_hallway_1"] == frame["light.kitchen_ceiling_1"]
    assert "light.office_ceiling_1" not in frame, "not a room scenes cover"
assert "light.kitchen_cabinets" in ls.holds(frames, grown)["switch.adaptive_lighting_kitchen"]
# Unless the scene says to leave the rest alone.
frames, problems, _ = ls.compile_scene({**named, "rest": "leave"}, grown, palette)
assert problems == [] and "light.kitchen_cabinets_1" not in frames[0]
assert "`rest`" in ls.compile_scene({**named, "rest": "red"}, grown, palette)[1][0]
# A new bulb with no position cannot join in: that is said, not passed over.
grown["fixtures"]["kitchen_cabinets"]["bulbs"][0]["x"] = None
_, problems, waiting = ls.compile_scene(named, grown, palette)
assert problems == [] and waiting == ["light.kitchen_cabinets_1 has no position in the layout"], waiting

# A light a scene turns off would stay off: that is said.
dark = {"name": "Dark", "step": 5, "rest": "leave", "layers": [
    {"where": {"fixture": "kitchen_sink"}, "sequence": ["red", "off"]}]}
assert "kitchen_sink goes dark in some steps" in ls.compile_scene(dark, layout, palette)[1][0]

# Every saved scene covers every light daylight following runs in the rooms
# scenes cover. If this fails after adding a light: put it in the layout, then
# `scripts/light-scene.py build`. The scene files need no change.
no_scenes = {"office", "downstairs_bathroom"}
zones = yaml.safe_load(open("homeassistant/packages/lighting.yaml"))["adaptive_lighting"]
for zone in zones:
    assert (zone["name"] in ls.SCENE_ROOMS) != (zone["name"] in no_scenes), (
        f"{zone['name']}: add it to SCENE_ROOMS in light-scene.py, or to no_scenes here")
expected = {l for z in zones if z["name"] in ls.SCENE_ROOMS for l in z["lights"]}
for sid in ls.scene_ids():
    if ls.load_yaml(ls.scene_path(sid)).get("rest") == "leave":
        continue
    saved = ls.load_yaml(ls.package_path(sid))["script"][f"scene_data_{sid}"]
    covered = {l for room in saved["sequence"][0]["variables"]["data"]["rooms"].values()
               for l in room["avg"]}
    assert covered == expected, f"{sid} misses {sorted(expected - covered)}: run `scripts/light-scene.py build`"

# The preview is one page with every placed bulb.
page = ls.preview(scene, ls.compile_scene(scene, layout, palette)[0], layout)
assert page.count('"x"') >= 12 and "__DATA__" not in page

# Mistakes are said plainly.
def wrong(text):
    return ls.compile_scene(yaml.safe_load(text), layout, palette)[1]

assert "no colour called 'pink'" in wrong(
    "{name: X, layers: [{where: {fixture: entryway}, colour: pink}]}")[0]
assert "at 1 the bulbs turn off" in wrong(
    "{name: X, layers: [{where: {fixture: entryway}, colour: red, level: 1}]}")[0]
assert "no fixture called 'den'" in wrong(
    "{name: X, layers: [{where: {fixture: den}, colour: red}]}")[0]
assert "no anchor called 'sofa'" in " ".join(wrong(
    "{name: X, layers: [{where: {room: kitchen, y_max: sofa}, colour: red}]}"))
assert "moves, but the scene has no `step`" in wrong(
    "{name: X, layers: [{where: {fixture: entryway}, sequence: [red, cyan]}]}")[0]
assert "has no 'colours'" in " ".join(wrong(
    "{name: X, layers: [{where: {fixture: entryway}, colours: red, colour: red}]}"))

saved = ls.load_yaml(ls.ROOMS_PACKAGE)
assert set(saved["light"][0]["entities"]) == expected
room_ids = list(saved["script"]["scene_data_rooms"]["sequence"][0]["variables"]["data"]["rooms"])

# Goodnight, Daylight and the late night lights end the scene in every room.
def steps_of(package, script):
    return yaml.safe_load(open(f"homeassistant/packages/{package}.yaml"))["script"][script]["sequence"]
for package, script in (("goodnight", "goodnight"), ("daylight", "daylight"),
                        ("late_night", "late_night_lights")):
    ended = [s["data"] for s in steps_of(package, script) if s.get("action") == "script.light_scene_set"]
    assert ended == [{"rooms": room_ids, "scene": "daylight", "leave_lights": True}], (package, ended)

# Apple Home has every selector, and no button per scene.
bridge = yaml.safe_load(open("homeassistant/packages/apple_home.yaml"))["homekit"][0]["filter"]
for room in [*room_ids, "downstairs"]:
    assert f"select.{room}_scene" in bridge["include_entities"], room
for sid in ls.scene_ids():
    assert f"script.{sid}" in bridge["exclude_entities"], f"{sid}: add it to exclude_entities in apple_home.yaml"

# Daylight hands back every room daylight following runs, and only those.
rooms = [r["name"] for r in yaml.safe_load(
    open("homeassistant/packages/lighting.yaml"))["adaptive_lighting"]]
daylight = yaml.safe_load(open("homeassistant/packages/daylight.yaml"))["script"]["daylight"]["sequence"]
assert daylight[0]["variables"]["following"] == [f"switch.adaptive_lighting_{r}" for r in rooms]
assert "light.turn_on" not in json.dumps(daylight), "Daylight turns nothing on"

# A spot with no bulb matched yet is waited for, not a mistake.
layout["fixtures"]["entryway"]["bulbs"][0]["entity"] = None
frames, problems, waiting = ls.compile_scene(still, layout, palette)
assert problems == [] and len(waiting) == 1 and len(frames[0]) == 2
PY

# Every scene file has a saved hub script built from it as it is now.
python3 scripts/light-scene.py stale

echo "ok   - light scenes"
