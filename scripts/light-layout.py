#!/usr/bin/env python3
"""The light layout: where every bulb physically is, for scenes to use.

The real layout is a floor plan of the house, so it is never committed. It
lives on the hub; homeassistant/light_layout.example.yaml shows the format
with made-up positions.

    light-layout.py inventory [old.yaml]   every light on the hub as a layout
                                           with no positions yet. Given an
                                           existing layout, keeps what it has
                                           and adds what is new.
    light-layout.py check layout.yaml      report mistakes and what is unplaced
    light-layout.py render layout.yaml out.svg
                                           draw it, to check against the house

    light-layout.py pull layout.yaml       fetch the layout from the hub
    light-layout.py push layout.yaml       replace the hub's layout. Refused
                                           if check finds a mistake. The hub
                                           keeps the one it replaces.

inventory, pull and push talk to the hub: set -a && . ./.env && set +a first.
Keep the fetched file out of the repo.

Format. Distances are feet. x runs left to right and y top to bottom on the
drawing; z is height above the floor. `origin` says in words where 0,0 is.

    rooms:      area ID -> outline (corner points, in order) and ceiling height
    fixtures:   fixture ID -> light (the entity people switch), room, kind,
                optional shade, and bulbs. Each bulb is an entity and x, y, z.
                entity is null for a spot whose position is known but whose
                bulb has not been matched to it yet.
                A fixture's bulbs are listed in physical order: around a ring,
                or along a row. A strip or string has `path` points instead of
                bulbs.
    anchors:    things scenes are aimed at (sofa, tv, dining_table): x, y
"""
import base64
import json
import os
import re
import sys
import urllib.request

import yaml

KINDS = ["can", "pendant", "chandelier", "flush", "lamp", "string"]

# Lights that are not room lighting.
NOT_ROOM_LIGHTS = re.compile(r"_led_ring$|_radar_|_rgb_light$|^light\.downstairs_lights$")


def hub_lights():
    """[(entity_id, area_id, colour?)] for every light on the hub."""
    url = os.environ.get("HA_URL", "http://homeassistant.local")
    template = (
        "{% set ns = namespace(out=[]) %}"
        "{% for s in states.light %}"
        "{% set modes = s.attributes.supported_color_modes or [] %}"
        "{% set ns.out = ns.out + [[s.entity_id, area_id(s.entity_id) or '',"
        " 'xy' in modes or 'rgb' in modes or 'hs' in modes]] %}"
        "{% endfor %}{{ ns.out | to_json }}"
    )
    request = urllib.request.Request(
        url + "/api/template",
        data=json.dumps({"template": template}).encode(),
        headers={
            "Authorization": "Bearer " + os.environ["HA_TOKEN"],
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        return [tuple(row) for row in json.loads(response.read())]


def hub_action(name, data=None):
    """Run one of the hub's light_layout actions; returns what it printed."""
    url = os.environ.get("HA_URL", "http://homeassistant.local")
    request = urllib.request.Request(
        f"{url}/api/services/shell_command/{name}?return_response",
        data=json.dumps(data or {}).encode(),
        headers={
            "Authorization": "Bearer " + os.environ["HA_TOKEN"],
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.loads(response.read())["service_response"]


def inventory(lights, old=None):
    """A layout holding every light, keeping whatever `old` already knows.

    The bulbs of a Zigbee group are light.<group>_<n>; the group is the
    fixture. A light with no numbered bulbs is a fixture of one bulb.
    """
    layout = {
        "units": "ft",
        "origin": (old or {}).get("origin"),
        "rooms": dict((old or {}).get("rooms") or {}),
        "fixtures": dict((old or {}).get("fixtures") or {}),
        "anchors": dict((old or {}).get("anchors") or {}),
    }
    lights = [l for l in lights if not NOT_ROOM_LIGHTS.search(l[0])]
    ids = {l[0] for l in lights}
    members = {}
    for entity, _, _ in lights:
        match = re.fullmatch(r"(light\..+)_(\d+)", entity)
        if match and match.group(1) in ids:
            members.setdefault(match.group(1), []).append((int(match.group(2)), entity))
    in_a_group = {e for group in members.values() for _, e in group}
    areas = {entity: area for entity, area, _ in lights}
    for entity, area, colour in sorted(lights):
        if entity in in_a_group:
            continue
        name = entity.split(".", 1)[1]
        # A Zigbee group has no room of its own on the hub: use its bulbs'.
        area = area or next(
            (areas[b] for _, b in sorted(members.get(entity, [])) if areas[b]), "")
        fixture = layout["fixtures"].setdefault(
            name, {"light": entity, "room": area or None, "kind": None}
        )
        fixture["colour"] = bool(colour)
        if fixture.get("room") is None and area:
            fixture["room"] = area
        if "path" in fixture:
            continue
        bulbs = fixture.setdefault("bulbs", [])
        known = {b["entity"] for b in bulbs}
        # Spots placed from a scan before their bulbs were matched (entity
        # null) are left for the matching step; no blank entries are added
        # next to them.
        if any(b.get("entity") is None for b in bulbs):
            continue
        for _, bulb in sorted(members.get(entity, [(0, entity)])):
            if bulb not in known:
                bulbs.append({"entity": bulb, "x": None, "y": None, "z": None})
        if fixture.get("room"):
            layout["rooms"].setdefault(fixture["room"], {"outline": [], "ceiling": None})
    return layout


def check(layout):
    """(mistakes, unplaced): two lists of sentences."""
    mistakes, unplaced, seen = [], [], set()
    rooms = layout.get("rooms") or {}
    for name, room in rooms.items():
        outline = room.get("outline") or []
        if not outline:
            unplaced.append(f"room {name} has no outline")
        elif len(outline) < 3 or any(len(p) != 2 for p in outline):
            mistakes.append(f"room {name}: outline needs three or more [x, y] points")
    for name, fixture in (layout.get("fixtures") or {}).items():
        if not fixture.get("light"):
            mistakes.append(f"fixture {name}: no light")
        if fixture.get("room") not in rooms:
            mistakes.append(f"fixture {name}: room {fixture.get('room')!r} is not under rooms")
        if fixture.get("kind") is None:
            unplaced.append(f"fixture {name} has no kind")
        elif fixture["kind"] not in KINDS:
            mistakes.append(f"fixture {name}: kind must be one of {', '.join(KINDS)}")
        if "path" in fixture:
            if len(fixture["path"]) < 2:
                mistakes.append(f"fixture {name}: path needs two or more points")
            continue
        if not fixture.get("bulbs"):
            mistakes.append(f"fixture {name}: no bulbs and no path")
        for n, bulb in enumerate(fixture.get("bulbs") or [], 1):
            entity = bulb.get("entity")
            if entity is None:
                unplaced.append(f"fixture {name}: spot {n} has no bulb matched to it")
                if any(bulb.get(k) is None for k in "xy"):
                    mistakes.append(f"fixture {name}: spot {n} has neither a bulb nor a position")
                continue
            if entity in seen:
                mistakes.append(f"{entity} is listed twice")
            seen.add(entity)
            if any(bulb.get(k) is None for k in "xyz"):
                unplaced.append(f"{entity} has no position")
    for name, anchor in (layout.get("anchors") or {}).items():
        if anchor.get("x") is None or anchor.get("y") is None:
            mistakes.append(f"anchor {name}: needs x and y")
    return mistakes, unplaced


def render(layout):
    """The layout as an SVG drawing. Unplaced bulbs are listed down the side."""
    scale, margin = 28, 40  # pixels per foot
    points = []
    for room in (layout.get("rooms") or {}).values():
        points += [tuple(p) for p in room.get("outline") or []]
    placed, waiting = [], []
    for name, fixture in (layout.get("fixtures") or {}).items():
        points += [tuple(p) for p in fixture.get("path") or []]
        for bulb in fixture.get("bulbs") or []:
            if bulb.get("x") is None or bulb.get("y") is None:
                waiting.append(bulb.get("entity") or f"{name}: unmatched spot")
            else:
                placed.append((name, fixture, bulb))
                points.append((bulb["x"], bulb["y"]))
    for anchor in (layout.get("anchors") or {}).values():
        points.append((anchor["x"], anchor["y"]))
    min_x = min((p[0] for p in points), default=0)
    min_y = min((p[1] for p in points), default=0)
    max_x = max((p[0] for p in points), default=10)
    max_y = max((p[1] for p in points), default=10)

    def px(x, y):
        return (margin + (x - min_x) * scale, margin + (y - min_y) * scale)

    plan_w = (max_x - min_x) * scale + 2 * margin
    width = plan_w + (300 if waiting else 0)
    height = max((max_y - min_y) * scale + 2 * margin, 60 + 16 * len(waiting))
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}"'
        f' viewBox="0 0 {width:.0f} {height:.0f}" font-family="sans-serif" font-size="11">',
        '<rect width="100%" height="100%" fill="#fafafa"/>',
    ]
    for name, room in (layout.get("rooms") or {}).items():
        outline = room.get("outline") or []
        if len(outline) < 3:
            continue
        pts = " ".join("%.1f,%.1f" % px(*p) for p in outline)
        out.append(f'<polygon points="{pts}" fill="#fff" stroke="#333" stroke-width="2"/>')
        cx = sum(p[0] for p in outline) / len(outline)
        cy = sum(p[1] for p in outline) / len(outline)
        out.append('<text x="%.1f" y="%.1f" fill="#999" text-anchor="middle">%s</text>'
                   % (*px(cx, cy), name))
    for name, anchor in (layout.get("anchors") or {}).items():
        x, y = px(anchor["x"], anchor["y"])
        out.append(f'<rect x="{x - 5:.1f}" y="{y - 5:.1f}" width="10" height="10" fill="#bbb"/>')
        out.append(f'<text x="{x + 8:.1f}" y="{y + 4:.1f}" fill="#777">{name}</text>')
    for name, fixture in (layout.get("fixtures") or {}).items():
        if fixture.get("path"):
            pts = " ".join("%.1f,%.1f" % px(*p) for p in fixture["path"])
            out.append(f'<polyline points="{pts}" fill="none" stroke="#e8a200"'
                       ' stroke-width="3" stroke-dasharray="2 5" stroke-linecap="round"/>')
            x, y = px(*fixture["path"][0])
            out.append(f'<text x="{x + 6:.1f}" y="{y - 6:.1f}">{name}</text>')
    labelled = set()
    for name, fixture, bulb in placed:
        x, y = px(bulb["x"], bulb["y"])
        fill = "#e8a200" if fixture.get("colour", True) else "#fff"
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{fill}" stroke="#333"/>')
        number = re.search(r"_(\d+)$", bulb.get("entity") or "")
        mark = number.group(1) if number else "" if bulb.get("entity") else "?"
        if mark and len(fixture.get("bulbs") or []) > 1:
            out.append(f'<text x="{x:.1f}" y="{y + 3.5:.1f}" text-anchor="middle"'
                       f' font-size="8">{mark}</text>')
        if name not in labelled:
            labelled.add(name)
            out.append(f'<text x="{x + 9:.1f}" y="{y - 8:.1f}">{name}</text>')
    if waiting:
        out.append(f'<text x="{plan_w + 10:.0f}" y="30" font-weight="bold">No position yet</text>')
        for i, entity in enumerate(waiting):
            out.append(f'<text x="{plan_w + 10:.0f}" y="{50 + 16 * i}">{entity}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def load(path):
    with open(path) as handle:
        return yaml.safe_load(handle) or {}


def main(argv):
    if len(argv) >= 2 and argv[1] == "inventory":
        old = load(argv[2]) if len(argv) > 2 else None
        yaml.safe_dump(inventory(hub_lights(), old), sys.stdout, sort_keys=False)
        return 0
    if len(argv) == 3 and argv[1] == "check":
        mistakes, unplaced = check(load(argv[2]))
        for line in mistakes:
            print("WRONG  ", line)
        for line in unplaced:
            print("WAITING", line)
        return 1 if mistakes else 0
    if len(argv) == 3 and argv[1] == "pull":
        answer = hub_action("light_layout_read")
        if answer["returncode"] != 0:
            print("The hub has no layout yet.", file=sys.stderr)
            return 1
        with open(argv[2], "w") as handle:
            handle.write(answer["stdout"] + "\n")
        return 0
    if len(argv) == 3 and argv[1] == "push":
        mistakes, _ = check(load(argv[2]))
        if mistakes:
            print("Not sent:", *mistakes, sep="\n  ", file=sys.stderr)
            return 1
        with open(argv[2], "rb") as handle:
            content = base64.b64encode(handle.read()).decode()
        answer = hub_action("light_layout_write", {"content": content})
        print(answer["stdout"] or answer["stderr"])
        return 0 if answer["returncode"] == 0 else 1
    if len(argv) == 4 and argv[1] == "render":
        with open(argv[3], "w") as handle:
            handle.write(render(load(argv[2])))
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
