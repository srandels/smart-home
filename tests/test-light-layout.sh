#!/usr/bin/env bash
# scripts/light-layout.py: the example layout is valid, and the inventory,
# check and drawing do what they say. No hub needed.
set -eu
cd "$(dirname "$0")/.."

python3 - <<'EOF'
import importlib.util
import xml.dom.minidom

import yaml

spec = importlib.util.spec_from_file_location("ll", "scripts/light-layout.py")
ll = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ll)

example = yaml.safe_load(open("homeassistant/light_layout.example.yaml"))
assert ll.check(example) == ([], []), ll.check(example)

# The drawing is well-formed and has every bulb and the string.
svg = ll.render(example)
xml.dom.minidom.parseString(svg)
assert svg.count("<circle") == 12, svg.count("<circle")
assert "<polyline" in svg and "No position yet" not in svg

# Inventory: a group's numbered bulbs become one fixture, in number order.
# Status lights are left out.
lights = [
    ("light.den_ceiling_2", "den", True),
    ("light.den_ceiling", "", True),  # a group has no room on the hub
    ("light.den_ceiling_10", "den", True),
    ("light.den_ceiling_1", "den", True),
    ("light.office_ceiling", "office", False),
    ("light.living_room_radar_rgb_light", "", True),
    ("light.voice_abc_led_ring", "", True),
]
fresh = ll.inventory(lights)
assert list(fresh["fixtures"]) == ["den_ceiling", "office_ceiling"], fresh["fixtures"]
assert [b["entity"] for b in fresh["fixtures"]["den_ceiling"]["bulbs"]] == [
    "light.den_ceiling_1", "light.den_ceiling_2", "light.den_ceiling_10"]
assert fresh["fixtures"]["office_ceiling"]["bulbs"][0]["entity"] == "light.office_ceiling"
assert fresh["fixtures"]["office_ceiling"]["colour"] is False
assert set(fresh["rooms"]) == {"den", "office"}

# Nothing is placed yet: all of it is waiting, none of it is wrong.
mistakes, waiting = ll.check(fresh)
assert mistakes == [], mistakes
assert sum("has no position" in w for w in waiting) == 4, waiting
assert "No position yet" in ll.render(fresh)

# Running it again over a layout keeps positions and adds only what is new.
fresh["fixtures"]["den_ceiling"]["bulbs"][0].update(x=1.0, y=2.0, z=8.0)
fresh["fixtures"]["den_ceiling"]["kind"] = "can"
again = ll.inventory(lights + [("light.den_ceiling_11", "den", True)], fresh)
bulbs = again["fixtures"]["den_ceiling"]["bulbs"]
assert bulbs[0] == {"entity": "light.den_ceiling_1", "x": 1.0, "y": 2.0, "z": 8.0}
assert [b["entity"] for b in bulbs][-1] == "light.den_ceiling_11"
assert again["fixtures"]["den_ceiling"]["kind"] == "can"

# Spots placed from a scan before their bulbs are matched: waiting, drawn
# with a question mark, and the inventory adds no blank bulbs next to them.
scan = {"rooms": {"den": {"outline": [[0, 0], [9, 0], [9, 9]], "ceiling": 9}},
        "fixtures": {"den_ceiling": {
            "light": "light.den_ceiling", "room": "den", "kind": "can",
            "bulbs": [{"entity": None, "x": 2.0, "y": 2.0, "z": 9.0},
                      {"entity": None, "x": 6.0, "y": 2.0, "z": 9.0}]}}}
mistakes, waiting = ll.check(scan)
assert mistakes == [] and len(waiting) == 2, (mistakes, waiting)
assert ll.render(scan).count(">?<") == 2
assert len(ll.inventory(lights, scan)["fixtures"]["den_ceiling"]["bulbs"]) == 2
scan["fixtures"]["den_ceiling"]["bulbs"][0]["x"] = None
assert len(ll.check(scan)[0]) == 1

# Mistakes are caught.
bad = yaml.safe_load(open("homeassistant/light_layout.example.yaml"))
bad["fixtures"]["kitchen_sink"]["room"] = "garage"
bad["fixtures"]["kitchen_peninsula"]["kind"] = "disco ball"
bad["fixtures"]["kitchen_peninsula"]["bulbs"][1]["entity"] = "light.kitchen_peninsula_1"
mistakes, _ = ll.check(bad)
assert len(mistakes) == 3, mistakes
print("ok")
EOF
