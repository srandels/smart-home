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

# The hub script parses and carries every frame.
ls.stamp = lambda path: "test"
built = yaml.safe_load(ls.build("test.yaml", scene, frames, layout))
sequence = built["script"]["test"]["sequence"]
assert len(sequence[0]["variables"]["frames"]) == 12
assert "repeat" in sequence[-1] and "771" not in json.dumps(sequence)
assert "repeat.index <= 1080" in sequence[-1]["repeat"]["while"][0]["value_template"]
# Starting a scene takes the lights over: every other saved scene is stopped,
# and the late night lights are no longer "set", so that their morning
# clean-up does not turn this scene's lights off.
import os
others = sorted("script." + n[:-5] for n in os.listdir("homeassistant/light_scenes")
                if n.endswith(".yaml") and n != "palette.yaml")
assert len(others) >= 3 and "script.test" not in others
stop = [s for s in sequence if s.get("action") == "script.turn_off"]
assert len(stop) == 1 and stop[0]["target"]["entity_id"] == others, stop
assert sequence.index(stop[0]) == 1, "other scenes stop before anything is painted"
unset = [s for s in sequence if s.get("action") == "input_boolean.turn_off"]
assert unset and unset[0]["target"]["entity_id"] == "input_boolean.late_night_lights_set"
# A scene never stops itself.
own = yaml.safe_load(ls.build("berlin.yaml", scene, frames, layout))["script"]["berlin"]["sequence"]
assert own[1]["target"]["entity_id"] == [o for o in others if o != "script.berlin"]

# A scene that does not move has one frame and no loop.
still = {"name": "Still", "layers": [{"where": {"fixture": "entryway"}, "colour": "amber"}]}
frames, problems, _ = ls.compile_scene(still, layout, palette)
assert problems == [] and len(frames) == 1
built = yaml.safe_load(ls.build("still.yaml", still, frames, layout))
assert "while" not in json.dumps(built)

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

# Goodnight and Daylight stop every saved scene: a new scene must be added to
# both, or it keeps repainting the lights after them.
for package, script in (("goodnight", "goodnight"), ("daylight", "daylight")):
    steps = yaml.safe_load(open(f"homeassistant/packages/{package}.yaml"))["script"][script]["sequence"]
    stopped = [s["target"]["entity_id"] for s in steps if s.get("action") == "script.turn_off"]
    assert stopped and sorted(stopped[0]) == ls.scene_scripts(), (package, stopped)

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
