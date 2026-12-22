#!/usr/bin/env python3
"""Light scenes: designed by where the bulbs are, previewed, played, saved.

A scene is one file in homeassistant/light_scenes/. It says what each part of
the space looks like (colours from the shared palette, aimed by fixture, room
and position) and how it moves. It never names a bulb: which bulb is where
comes from the light layout on the hub (scripts/light-layout.py), so the same
scene file is the picture, the live run and the saved hub config.

    light-scene.py check   SCENE            mistakes, and spots still waiting
    light-scene.py frames  SCENE            every step as a table, to read
    light-scene.py preview SCENE OUT.html   the scene moving on the floor plan.
                                            OUT shows the floor plan: keep it
                                            out of the repo.
    light-scene.py play    SCENE [--once]   run it on the real lights, from
                                            here. Reads the first frame back
                                            and reports any bulb that is not
                                            as asked. Runs until its lights
                                            are turned off, or its time is up.
                                            --once sets the first frame only.
    light-scene.py build   SCENE            write homeassistant/packages/
                                            scene_<id>.yaml: a script for the
                                            hub, so the scene is in Apple Home.
                                            SCENE `all`: every scene file
    light-scene.py stale                    exit 1 if a scene file or the
                                            palette changed since its build

SCENE is a file, or a name in homeassistant/light_scenes/. The layout is read
from the hub (set -a && . ./.env && set +a first), or from --layout FILE.
play talks to the hub too. A changed layout (bulbs added, swapped or re-paired)
needs `build all`: look at the diff.

Scene file:

    name: Berlin                 what people call it; the script's name
    description: ...
    icon: mdi:disco-ball
    step: 14                     seconds between steps. Leave out for a scene
                                 that does not move.
    fade: 10                     seconds each step takes to fade in
    lasts: 180                   minutes a moving scene runs (default 180)
    levels:                      brightness, 2 to 255, by colour. 2 is the
      default: 2                 lowest that holds; at 1 the bulbs turn off.
      violet: 5
    rest: nearest                bulbs no layer mentions (below); or `leave`
    layers:                      in order; a later layer repaints an earlier
      - where: ...               which bulbs (below)
        order: ring              the order patterns run in (below)
        colour: red              one colour, or
        pattern: [a, b, c]       colours repeated along the order, or
        sequence: [a, b]         one colour for all of them, changing in time
        shift: 1                 pattern: places it moves each time (-1: back)
        hold: 4                  steps between moves or changes (default 1)
        level: 3                 overrides `levels` for this layer

A colour is a name from homeassistant/light_scenes/palette.yaml, or `off`.

A fixture no layer mentions, in the rooms scenes cover (SCENE_ROOMS), does what
the bulb nearest to it does, as one light, so a light added to the house is in every scene
without changing one. Nearest means in its own room if a layer paints anything
there, and of its own kind (can, pendant) if it can. Name the fixture in a
layer to choose for it, or say `rest: leave` to leave such bulbs as they are.

where (all given must hold):
    fixture: NAME or [NAMES]     fixture IDs from the layout
    room: NAME or [NAMES]
    x_min, x_max, y_min, y_max   a number in feet, or an anchor's name (sofa)
    nearest: {to: ANCHOR, count: N}
    except: WHERE                not these

order:
    listed    as the layout lists them: around a ring, along a row (default)
    x, y      across or down the plan; -x, -y the other way
    ring      around the middle of the selected bulbs
    from:ANCHOR   nearest the anchor first
"""
import colorsys
import hashlib
import importlib.util
import json
import math
import os
import sys
import time
import urllib.request

import yaml

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
SCENES = os.path.join(REPO, "homeassistant", "light_scenes")
PALETTE = os.path.join(SCENES, "palette.yaml")
PACKAGES = os.path.join(REPO, "homeassistant", "packages")
LIGHTING = os.path.join(PACKAGES, "lighting.yaml")

# Changing what build writes makes every saved scene stale until rebuilt.
GENERATOR = 4
LOWEST = 2
# The rooms a scene covers unless it says `rest: leave`: the shared ones, open to
# each other. Not the office or the bathroom, where someone may be busy.
SCENE_ROOMS = ["living_room", "kitchen", "dining_room", "downstairs_hallway", "entryway"]
SCENE_KEYS = {"name", "description", "icon", "step", "fade", "lasts", "levels", "rest", "layers"}
LAYER_KEYS = {"where", "order", "colour", "pattern", "sequence", "shift", "hold", "level"}
WHERE_KEYS = {"fixture", "room", "x_min", "x_max", "y_min", "y_max", "nearest", "except"}


# ---- Reading -------------------------------------------------------------

def load_yaml(path):
    with open(path) as handle:
        return yaml.safe_load(handle) or {}


def scene_path(name):
    if os.path.exists(name):
        return name
    return os.path.join(SCENES, name.removesuffix(".yaml") + ".yaml")


def scene_id(path):
    return os.path.basename(path).removesuffix(".yaml")


def scene_scripts(but=None):
    """The hub script of every scene file, but one. Starting a scene stops the
    others: two scenes painting the same lights fight."""
    return sorted(
        "script." + scene_id(name) for name in os.listdir(SCENES)
        if name.endswith(".yaml") and name != "palette.yaml" and scene_id(name) != but)


# Set while the late night lights (late_night.yaml) are as that script left
# them. Their clean-up when Night ends turns off the lights that are still
# held off daylight following, and a scene holds the same lights: a scene
# that starts takes the lights over, so it clears this.
LATE_NIGHT_SET = "input_boolean.late_night_lights_set"


def hub_layout():
    spec = importlib.util.spec_from_file_location(
        "light_layout", os.path.join(REPO, "scripts", "light-layout.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    answer = module.hub_action("light_layout_read")
    if answer["returncode"] != 0:
        sys.exit("The hub has no layout yet.")
    return yaml.safe_load(answer["stdout"])


def bulbs_of(layout):
    """Every placed bulb, in layout order."""
    out = []
    for fixture_id, fixture in (layout.get("fixtures") or {}).items():
        for index, bulb in enumerate(fixture.get("bulbs") or []):
            if bulb.get("x") is None or bulb.get("y") is None:
                continue
            out.append({
                "entity": bulb.get("entity"),
                "fixture": fixture_id,
                "light": fixture.get("light"),
                "room": fixture.get("room"),
                "kind": fixture.get("kind"),
                "index": index,
                "x": float(bulb["x"]),
                "y": float(bulb["y"]),
            })
    return out


# ---- Scene to frames -----------------------------------------------------

def as_list(value):
    return value if isinstance(value, list) else [value]


def coordinate(value, axis, layout, problems, what):
    if isinstance(value, (int, float)):
        return float(value)
    anchor = (layout.get("anchors") or {}).get(value)
    if not anchor:
        problems.append(f"{what}: no anchor called {value!r} in the layout")
        return 0.0
    return float(anchor[axis])


def select(where, layout, bulbs, problems, what):
    if not isinstance(where, dict) or not where:
        problems.append(f"{what}: `where` must say which bulbs")
        return []
    for key in set(where) - WHERE_KEYS:
        problems.append(f"{what}: `where` has no {key!r}")
    chosen = list(bulbs)
    if "fixture" in where:
        names = as_list(where["fixture"])
        for name in names:
            if name not in (layout.get("fixtures") or {}):
                problems.append(f"{what}: no fixture called {name!r} in the layout")
        chosen = [b for b in chosen if b["fixture"] in names]
    if "room" in where:
        names = as_list(where["room"])
        for name in names:
            if name not in (layout.get("rooms") or {}):
                problems.append(f"{what}: no room called {name!r} in the layout")
        chosen = [b for b in chosen if b["room"] in names]
    for key, axis, keep in (
        ("x_min", "x", lambda v, limit: v >= limit),
        ("x_max", "x", lambda v, limit: v <= limit),
        ("y_min", "y", lambda v, limit: v >= limit),
        ("y_max", "y", lambda v, limit: v <= limit),
    ):
        if key in where:
            limit = coordinate(where[key], axis, layout, problems, what)
            chosen = [b for b in chosen if keep(b[axis], limit)]
    if "nearest" in where:
        near = where["nearest"] or {}
        x = coordinate(near.get("to"), "x", layout, problems, what)
        y = coordinate(near.get("to"), "y", layout, [], what)
        chosen = sorted(chosen, key=lambda b: math.hypot(b["x"] - x, b["y"] - y))
        chosen = chosen[: int(near.get("count", 1))]
        chosen.sort(key=lambda b: bulbs.index(b))
    if "except" in where:
        dropped = select(where["except"], layout, bulbs, problems, what)
        chosen = [b for b in chosen if b not in dropped]
    return chosen


def ordered(chosen, order, layout, problems, what):
    order = order or "listed"
    if order == "listed" or not chosen:
        return chosen
    if order in ("x", "y", "-x", "-y"):
        axis = order[-1]
        return sorted(chosen, key=lambda b: b[axis], reverse=order.startswith("-"))
    if order == "ring":
        cx = sum(b["x"] for b in chosen) / len(chosen)
        cy = sum(b["y"] for b in chosen) / len(chosen)
        return sorted(chosen, key=lambda b: math.atan2(b["y"] - cy, b["x"] - cx))
    if isinstance(order, str) and order.startswith("from:"):
        x = coordinate(order[5:], "x", layout, problems, what)
        y = coordinate(order[5:], "y", layout, [], what)
        return sorted(chosen, key=lambda b: math.hypot(b["x"] - x, b["y"] - y))
    problems.append(f"{what}: no order called {order!r}")
    return chosen


def followers(bulbs, painted):
    """Bulbs no layer paints, in the rooms scenes cover -> the painted bulb
    each one copies. The bulbs of a fixture copy the same one, so that they are
    sent one command as a group: a bulb with no power at the wall holds up a
    command of its own for about six seconds, every step."""
    donors = [b for b in bulbs if b["entity"] in painted]
    fixtures = {}
    for bulb in bulbs:
        if bulb["entity"] and bulb["entity"] not in painted and bulb["room"] in SCENE_ROOMS:
            fixtures.setdefault(bulb["fixture"], []).append(bulb)
    out = {}
    for members in fixtures.values() if donors else []:
        x = sum(b["x"] for b in members) / len(members)
        y = sum(b["y"] for b in members) / len(members)
        source = min(donors, key=lambda d: (
            d["room"] != members[0]["room"], d["kind"] != members[0]["kind"],
            math.hypot(d["x"] - x, d["y"] - y)))
        out.update({b["entity"]: source["entity"] for b in members})
    return out


def compile_scene(scene, layout, palette):
    """-> (frames, problems, waiting). A frame is {entity: paint}; a paint is
    {"b": level} with "hs" or "k", or {"b": 0} for off."""
    problems, waiting = [], []
    for key in set(scene) - SCENE_KEYS:
        problems.append(f"the scene has no {key!r}")
    if not scene.get("name"):
        problems.append("the scene needs a name")
    rest = scene.get("rest", "nearest")
    if rest not in ("nearest", "leave"):
        problems.append(f"`rest` is nearest or leave, not {rest!r}")
    levels = scene.get("levels") or {}
    bulbs = bulbs_of(layout)
    layers = scene.get("layers") or []
    if not layers:
        problems.append("the scene has no layers")

    def paint(colour, layer, what):
        if colour == "off":
            return {"b": 0}
        entry = palette.get(colour)
        if not entry:
            problems.append(f"{what}: no colour called {colour!r} in the palette")
            return {"b": 0}
        level = layer.get("level", levels.get(colour, levels.get("default", LOWEST)))
        if not isinstance(level, int) or not LOWEST <= level <= 255:
            problems.append(
                f"{what}: level {level!r} for {colour}: must be {LOWEST} to 255 "
                f"(at 1 the bulbs turn off)")
            level = LOWEST
        out = {"b": level, "name": colour}
        if "kelvin" in entry:
            out["k"] = entry["kelvin"]
        else:
            out["hs"] = list(entry["hs"])
        return out

    plans, period = [], 1
    for number, layer in enumerate(layers, 1):
        what = f"layer {number}"
        if not isinstance(layer, dict):
            problems.append(f"{what}: not a mapping")
            continue
        for key in set(layer) - LAYER_KEYS:
            problems.append(f"{what}: has no {key!r}")
        kinds = [k for k in ("colour", "pattern", "sequence") if k in layer]
        if len(kinds) != 1:
            problems.append(f"{what}: needs one of colour, pattern, sequence")
            continue
        chosen = select(layer.get("where"), layout, bulbs, problems, what)
        chosen = ordered(chosen, layer.get("order"), layout, problems, what)
        for bulb in chosen:
            if not bulb["entity"]:
                waiting.append(
                    f"{what}: a spot in {bulb['fixture']} has no bulb matched yet")
        chosen = [b for b in chosen if b["entity"]]
        if not chosen:
            problems.append(f"{what}: selects no bulbs")
            continue
        hold = layer.get("hold", 1)
        shift = layer.get("shift", 0)
        if not isinstance(hold, int) or hold < 1 or not isinstance(shift, int):
            problems.append(f"{what}: hold and shift are whole numbers, hold 1 or more")
            continue
        colours = as_list(layer[kinds[0]])
        paints = [paint(c, layer, what) for c in colours]
        moves = kinds[0] == "sequence" or (kinds[0] == "pattern" and shift)
        if moves:
            if not scene.get("step"):
                problems.append(f"{what}: moves, but the scene has no `step`")
            period = math.lcm(period, hold * len(paints))
        plans.append((kinds[0], chosen, paints, shift, hold))

    copies = {}
    if rest == "nearest":
        copies = followers(bulbs, {b["entity"] for plan in plans for b in plan[1]})
        for fixture_id, fixture in (layout.get("fixtures") or {}).items():
            if fixture.get("room") not in SCENE_ROOMS:
                continue
            for bulb in fixture.get("bulbs") or []:
                if bulb.get("x") is None or bulb.get("y") is None:
                    waiting.append(f"{bulb.get('entity') or 'a spot in ' + fixture_id}"
                                   " has no position in the layout")
                elif not bulb.get("entity"):
                    waiting.append(f"a spot in {fixture_id} has no bulb matched yet")

    frames = []
    for step in range(period if not problems else 0):
        frame = {}
        for kind, chosen, paints, shift, hold in plans:
            turn = step // hold
            for place, bulb in enumerate(chosen):
                if kind == "colour":
                    frame[bulb["entity"]] = paints[0]
                elif kind == "sequence":
                    frame[bulb["entity"]] = paints[turn % len(paints)]
                else:
                    frame[bulb["entity"]] = paints[(place - shift * turn) % len(paints)]
        frame.update({entity: frame[source] for entity, source in copies.items()})
        frames.append(frame)
    return frames, problems, sorted(set(waiting))


# ---- What gets sent ------------------------------------------------------

def fixtures_of(layout):
    """fixture light -> its matched bulb entities."""
    out = {}
    for fixture in (layout.get("fixtures") or {}).values():
        members = [b.get("entity") for b in fixture.get("bulbs") or []]
        if fixture.get("light") and members and all(members):
            out[fixture["light"]] = members
    return out


def calls(frame, layout):
    """A frame as the fewest light calls: [{"e": [entities], "b":, "hs"|"k":}].
    A fixture whose bulbs all get the same paint is addressed as one light."""
    remaining = dict(frame)
    groups = {}
    for light, members in fixtures_of(layout).items():
        if len(members) > 1 and all(m in remaining for m in members):
            first = remaining[members[0]]
            if all(remaining[m] == first for m in members):
                groups.setdefault(json.dumps(first, sort_keys=True), []).append(light)
                for member in members:
                    del remaining[member]
    for entity, paint in remaining.items():
        groups.setdefault(json.dumps(paint, sort_keys=True), []).append(entity)
    out = []
    for key in sorted(groups, key=lambda k: (json.loads(k)["b"] == 0, groups[k])):
        paint = json.loads(key)
        paint.pop("name", None)
        out.append({"e": groups[key], **paint})
    return out


def lit_fixtures(frames, layout):
    """Fixture lights with a bulb lit in every frame: while these are on, the
    scene is on. With each, the paint to turn it on with when it is off."""
    out = []
    for fixture in (layout.get("fixtures") or {}).values():
        members = [b.get("entity") for b in fixture.get("bulbs") or [] if b.get("entity")]
        firsts = [frames[0][m] for m in members if frames[0].get(m, {"b": 0})["b"]]
        if firsts and all(
            any(frame.get(m, {"b": 0})["b"] for m in members) for frame in frames
        ):
            paint = {k: v for k, v in firsts[0].items() if k != "name"}
            out.append({"e": fixture["light"], **paint})
    return out


def holds(frames, layout):
    """Daylight following switch -> the lights of the scene it must leave alone."""
    touched = set()
    for fixture in (layout.get("fixtures") or {}).values():
        members = [b.get("entity") for b in fixture.get("bulbs") or []]
        if any(m in frame for m in members for frame in frames):
            touched.add(fixture.get("light"))
    out = {}
    for entry in load_yaml(LIGHTING).get("adaptive_lighting") or []:
        lights = [light for light in entry.get("lights") or [] if light in touched]
        if lights:
            out["switch.adaptive_lighting_" + entry["name"]] = lights
    return out


# ---- check, frames -------------------------------------------------------

def table(frames, layout):
    names = {}
    for fixture_id, fixture in (layout.get("fixtures") or {}).items():
        for bulb in fixture.get("bulbs") or []:
            if bulb.get("entity"):
                names[bulb["entity"]] = fixture_id
    lines = []
    for number, frame in enumerate(frames):
        by_fixture = {}
        for entity, paint in frame.items():
            label = "off" if not paint["b"] else f"{paint['name']}@{paint['b']}"
            by_fixture.setdefault(names[entity], []).append(label)
        lines.append(f"step {number}")
        for fixture_id, labels in by_fixture.items():
            same = len(set(labels)) == 1
            lines.append(f"  {fixture_id:24} " + (
                f"all {labels[0]}" if same and len(labels) > 1 else "  ".join(labels)))
    return "\n".join(lines)


# ---- preview -------------------------------------------------------------

def rgb(paint):
    if not paint["b"]:
        return [0, 0, 0]
    if "k" in paint:
        # Warm to cool white, near enough for a picture.
        t = (min(max(paint["k"], 2000), 6500) - 2000) / 4500
        return [255, round(140 + 100 * t), round(40 + 215 * t)]
    r, g, b = colorsys.hsv_to_rgb(paint["hs"][0] / 360, paint["hs"][1] / 100, 1)
    return [round(r * 255), round(g * 255), round(b * 255)]


PREVIEW = """<!doctype html>
<meta charset="utf-8">
<title>__NAME__</title>
<style>
  body { margin: 0; background: #0b0b0d; color: #bbb; font: 14px system-ui, sans-serif; }
  header { padding: 12px 16px; display: flex; gap: 18px; align-items: center; flex-wrap: wrap; }
  h1 { font-size: 16px; margin: 0; color: #eee; }
  canvas { display: block; margin: 0 auto; max-width: 100%; }
  button { background: #222; color: #ddd; border: 1px solid #444; border-radius: 6px; padding: 4px 10px; }
  button.on { background: #555; }
</style>
<header>
  <h1>__NAME__</h1>
  <span id="clock"></span>
  <span>Speed <button data-speed="1" class="on">1x</button> <button data-speed="4">4x</button>
    <button data-speed="12">12x</button></span>
  <label>Exposure <input id="gain" type="range" min="0.5" max="3" step="0.1" value="1"></label>
  <span>Drawn brighter than life, so that dim scenes show. The real levels are in the scene file.</span>
</header>
<canvas id="c"></canvas>
<script>
const D = __DATA__;
const c = document.getElementById('c'), g = c.getContext('2d');
let speed = 1, t = 0, last = performance.now();
document.querySelectorAll('button').forEach(b => b.onclick = () => {
  speed = +b.dataset.speed;
  document.querySelectorAll('button').forEach(x => x.classList.toggle('on', x === b));
});
const xs = D.rooms.flatMap(r => r.map(p => p[0])).concat(D.bulbs.map(b => b.x));
const ys = D.rooms.flatMap(r => r.map(p => p[1])).concat(D.bulbs.map(b => b.y));
const x0 = Math.min(...xs) - 2, y0 = Math.min(...ys) - 2;
const w = Math.max(...xs) + 2 - x0, h = Math.max(...ys) + 2 - y0;
const S = Math.min(900 / w, 900 / h);
c.width = w * S; c.height = h * S;
const P = (x, y) => [(x - x0) * S, (y - y0) * S];
function paintAt(bulb, time) {
  if (D.frames.length === 1 || !D.step) return D.frames[0][bulb] || [0, 0, 0, 0];
  const n = Math.floor(time / D.step), into = time - n * D.step;
  const a = D.frames[((n - 1) % D.frames.length + D.frames.length) % D.frames.length][bulb] || [0, 0, 0, 0];
  const b = D.frames[n % D.frames.length][bulb] || [0, 0, 0, 0];
  const k = n === 0 ? 1 : Math.min(1, into / D.fade);
  return a.map((v, i) => v + (b[i] - v) * k);
}
function draw(now) {
  t += (now - last) / 1000 * speed; last = now;
  const gain = +document.getElementById('gain').value;
  g.globalCompositeOperation = 'source-over';
  g.fillStyle = '#0b0b0d'; g.fillRect(0, 0, c.width, c.height);
  g.strokeStyle = '#3a3a40'; g.lineWidth = 2;
  for (const room of D.rooms) {
    g.beginPath(); room.forEach((p, i) => { const [x, y] = P(p[0], p[1]); i ? g.lineTo(x, y) : g.moveTo(x, y); });
    g.closePath(); g.stroke();
  }
  g.globalCompositeOperation = 'lighter';
  D.bulbs.forEach((bulb, i) => {
    const [r, gr, b, level] = paintAt(i, t);
    if (level < 0.5) return;
    const a = Math.min(1, Math.pow(level / 255, 0.35) * gain);
    const [x, y] = P(bulb.x, bulb.y), R = S * (1.6 + 3.2 * a);
    const glow = g.createRadialGradient(x, y, 0, x, y, R);
    glow.addColorStop(0, `rgba(${r|0},${gr|0},${b|0},${a})`);
    glow.addColorStop(0.25, `rgba(${r|0},${gr|0},${b|0},${a * 0.45})`);
    glow.addColorStop(1, 'rgba(0,0,0,0)');
    g.fillStyle = glow; g.beginPath(); g.arc(x, y, R, 0, 7); g.fill();
  });
  g.globalCompositeOperation = 'source-over';
  D.bulbs.forEach((bulb, i) => {
    const [x, y] = P(bulb.x, bulb.y), lit = paintAt(i, t)[3] >= 0.5;
    g.strokeStyle = lit ? '#fff8' : '#555'; g.lineWidth = 1;
    g.beginPath(); g.arc(x, y, 4, 0, 7); g.stroke();
  });
  g.fillStyle = '#777'; g.font = '12px system-ui'; g.textAlign = 'center';
  for (const a of D.anchors) { const [x, y] = P(a.x, a.y); g.fillText(a.name, x, y); }
  document.getElementById('clock').textContent = D.step
    ? `step ${Math.floor(t / D.step) % D.frames.length + 1} of ${D.frames.length}` : 'does not move';
  requestAnimationFrame(draw);
}
requestAnimationFrame(draw);
</script>
"""


def preview(scene, frames, layout):
    bulbs = [b for b in bulbs_of(layout) if b["entity"]]
    data = {
        "step": scene.get("step") or 0,
        "fade": scene.get("fade", 2),
        "rooms": [room["outline"] for room in (layout.get("rooms") or {}).values()
                  if room.get("outline")],
        "anchors": [{"name": name.replace("_", " "), "x": a["x"], "y": a["y"]}
                    for name, a in (layout.get("anchors") or {}).items()],
        "bulbs": [{"x": b["x"], "y": b["y"]} for b in bulbs],
        "frames": [
            [(rgb(frame[b["entity"]]) + [frame[b["entity"]]["b"]])
             if b["entity"] in frame else None for b in bulbs]
            for frame in frames
        ],
    }
    return PREVIEW.replace("__NAME__", scene["name"]).replace("__DATA__", json.dumps(data))


# ---- build ---------------------------------------------------------------

def stamp(path):
    digest = hashlib.sha256()
    digest.update(str(GENERATOR).encode())
    # Each scene stops the others by name, so a scene added or removed
    # changes them all.
    digest.update(" ".join(scene_scripts() + SCENE_ROOMS).encode())
    for source in (path, PALETTE):
        with open(source, "rb") as handle:
            digest.update(handle.read())
    return digest.hexdigest()


def package_path(path):
    return os.path.join(PACKAGES, f"scene_{scene_id(path)}.yaml")


def comment(text, width=76):
    out, line = [], "#"
    for word in " ".join(str(text).split()).split(" "):
        if len(line) + 1 + len(word) > width:
            out.append(line)
            line = "#"
        line += " " + word
    return "\n".join(out + [line])


def build(path, scene, frames, layout):
    sid = scene_id(path)
    moving = bool(scene.get("step")) and len(frames) > 1
    watch = lit_fixtures(frames, layout)
    steps = int(scene.get("lasts", 180) * 60 / scene["step"]) if moving else 1
    q = json.dumps
    lines = [
        f"# {scene['name']}: a light scene. Written by scripts/light-scene.py from",
        f"# homeassistant/light_scenes/{sid}.yaml. Do not edit: change that file and",
        f"# run `scripts/light-scene.py build {sid}`. How scenes work: docs/light-scenes.md.",
        "#",
        comment(scene.get("description", "")),
        "#",
        f"# source: {stamp(path)}",
        "",
        "script:",
        f"  {sid}:",
        f"    alias: {q(scene['name'])}",
        f"    description: {q(' '.join(str(scene.get('description', '')).split()))}",
        f"    icon: {scene.get('icon', 'mdi:lightbulb-group')}",
        "    mode: restart",
        "    sequence:",
        "      - variables:",
        "          started: \"{{ now().timestamp() }}\"",
        "          # Lights with a bulb lit in every step, and what to turn each on",
        "          # with if it is off. Turning one of them off ends the scene.",
        "          wake:",
        *[f"            - {q(item)}" for item in watch],
        "          # Each step: who gets what. b is brightness of 255; 0 is off.",
        "          frames:",
    ]
    for frame in frames:
        frame_calls = calls(frame, layout)
        lines.append(f"            - - {q(frame_calls[0])}")
        lines += [f"              - {q(item)}" for item in frame_calls[1:]]
    lines += [
        "      # This scene has the lights now: stop any other scene, which would",
        "      # keep repainting them, and keep the late night lights' clean-up when",
        "      # Night ends (late_night.yaml) from turning them off.",
        "      - action: script.turn_off",
        "        continue_on_error: true",
        "        target:",
        "          entity_id:",
        *[f"            - {other}" for other in scene_scripts(but=sid)],
        "      - action: input_boolean.turn_off",
        "        continue_on_error: true",
        "        target:",
        f"          entity_id: {LATE_NIGHT_SET}",
    ]
    lines += [
        "      # Daylight following only leaves a light alone if it is on, so a light",
        "      # that is off comes on first, already in the scene's colour.",
        "      - repeat:",
        "          for_each: \"{{ wake | selectattr('e', 'is_state', 'off') | list }}\"",
        "          sequence:",
        "            - action: light.turn_on",
        "              continue_on_error: true",
        "              target:",
        "                entity_id: \"{{ repeat.item.e }}\"",
        "              data: >-",
        "                {{ {'brightness': repeat.item.b, 'transition': 0}",
        "                   | combine({'color_temp_kelvin': repeat.item.k} if 'k' in repeat.item",
        "                             else {'hs_color': repeat.item.hs}) }}",
        "      - delay: 2",
    ]
    for switch, lights in holds(frames, layout).items():
        lines += [
            "      - action: adaptive_lighting.set_manual_control",
            "        continue_on_error: true",
            "        data:",
            f"          entity_id: {switch}",
            f"          lights: {q(lights)}",
            "          manual_control: true",
        ]
    paint_step = [
        "- repeat:",
        "    for_each: \"{{ frame }}\"",
        "    sequence:",
        "      - if:",
        "          - condition: template",
        "            value_template: \"{{ repeat.item.b == 0 }}\"",
        "        then:",
        "          - action: light.turn_off",
        "            continue_on_error: true",
        "            target:",
        "              entity_id: \"{{ repeat.item.e }}\"",
        "            data:",
        "              transition: \"{{ fade }}\"",
        "        else:",
        "          - action: light.turn_on",
        "            continue_on_error: true",
        "            target:",
        "              entity_id: \"{{ repeat.item.e }}\"",
        "            data: >-",
        "              {{ {'brightness': repeat.item.b, 'transition': fade}",
        "                 | combine({'color_temp_kelvin': repeat.item.k} if 'k' in repeat.item",
        "                           else {'hs_color': repeat.item.hs}) }}",
    ]
    if moving:
        lines += [
            f"      # {steps} steps of {scene['step']} seconds, or until one of its lights is",
            "      # turned off. One that was off before and did not come on (no power",
            "      # at the wall switch) does not count.",
            "      - repeat:",
            "          while:",
            "            - condition: template",
            "              value_template: >-",
            f"                {{{{ repeat.index <= {steps}",
            "                   and (repeat.index == 1",
            "                        or states.light",
            "                           | selectattr('entity_id', 'in', wake | map(attribute='e') | list)",
            "                           | selectattr('state', 'eq', 'off')",
            "                           | selectattr('last_changed', 'gt', started | as_datetime)",
            "                           | list | count == 0) }}",
            "          sequence:",
            "            - variables:",
            "                # The first frame is painted twice: coming from bright lights,",
            "                # some bulbs miss the first command.",
            "                frame: \"{{ frames[([repeat.index - 2, 0] | max) % (frames | count)] }}\"",
            f"                fade: \"{{{{ 2 if repeat.index == 1 else 1 if repeat.index == 2 else {scene.get('fade', 2)} }}}}\"",
            *["            " + line for line in paint_step],
            f"            - delay: \"{{{{ 4 if repeat.index == 1 else {scene['step']} }}}}\"",
        ]
    else:
        lines += [
            "      - variables:",
            "          frame: \"{{ frames[0] }}\"",
            f"          fade: {scene.get('fade', 2)}",
            *["      " + line for line in paint_step],
            "      # Again: coming from bright lights, some bulbs miss the first command.",
            "      - delay: 4",
            *["      " + line for line in paint_step],
        ]
    return "\n".join(lines) + "\n"


def stale():
    wrong = []
    for name in sorted(os.listdir(SCENES)):
        if not name.endswith(".yaml") or name == "palette.yaml":
            continue
        path = os.path.join(SCENES, name)
        package = package_path(path)
        if not os.path.exists(package):
            wrong.append(f"{name}: not built yet")
        elif f"# source: {stamp(path)}\n" not in open(package).read():
            wrong.append(f"{name}: changed since it was built")
    return wrong


# ---- play ----------------------------------------------------------------

def hub(path, data=None):
    url = os.environ.get("HA_URL", "http://homeassistant.local")
    request = urllib.request.Request(
        url + path,
        data=json.dumps(data).encode() if data is not None else None,
        headers={
            "Authorization": "Bearer " + os.environ["HA_TOKEN"],
            "Content-Type": "application/json",
        },
    )
    error = None
    for _ in range(3):  # a Zigbee bulb sometimes does not answer the first time
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.loads(response.read())
        except OSError as caught:
            error = caught
            time.sleep(1.5)
    print("no answer:", data, error, file=sys.stderr)
    return None


def send(call, fade):
    if not call["b"]:
        hub("/api/services/light/turn_off", {"entity_id": call["e"], "transition": fade})
        return
    data = {"entity_id": call["e"], "brightness": call["b"], "transition": fade}
    data.update({"color_temp_kelvin": call["k"]} if "k" in call else {"hs_color": call["hs"]})
    hub("/api/services/light/turn_on", data)


def states():
    return {s["entity_id"]: s for s in hub("/api/states") or []}


def not_as_asked(frame, now):
    out = []
    for entity, paint in frame.items():
        state = now.get(entity, {})
        level = state.get("attributes", {}).get("brightness") or 0
        if not paint["b"]:
            if state.get("state") == "on":
                out.append(f"{entity}: should be off, is on")
        elif state.get("state") != "on":
            out.append(f"{entity}: should be on, is {state.get('state')}")
        elif abs(level - paint["b"]) > 1:
            out.append(f"{entity}: should be at {paint['b']}, is at {level}")
    return out


def play(scene, frames, layout, once):
    watch = lit_fixtures(frames, layout)
    switches = holds(frames, layout)
    # As the saved script does: stop every scene running on the hub (this one
    # too), and take the lights from the late night lights' clean-up.
    hub("/api/services/script/turn_off", {"entity_id": scene_scripts()})
    hub("/api/services/input_boolean/turn_off", {"entity_id": LATE_NIGHT_SET})
    now = states()
    for item in watch:
        if now.get(item["e"], {}).get("state") == "off":
            send(item, 0)
    time.sleep(2)

    def hold():
        for switch, lights in switches.items():
            hub("/api/services/adaptive_lighting/set_manual_control",
                {"entity_id": switch, "lights": lights, "manual_control": True})

    def paint(frame, fade):
        for call in calls(frame, layout):
            send(call, fade)

    hold()
    paint(frames[0], 2)
    time.sleep(5)
    wrong = not_as_asked(frames[0], states())
    if wrong:  # usually daylight following got in first: hold again, repaint
        hold()
        paint(frames[0], 1)
        time.sleep(5)
        wrong = not_as_asked(frames[0], states())
    held = {switch: (states().get(switch, {}).get("attributes", {}).get("manual_control") or [])
            for switch in switches}
    for switch, lights in switches.items():
        wrong += [f"{light}: daylight following is not holding off it"
                  for light in lights if light not in held[switch]]
    print(f"{scene['name']}: {len(frames[0])} bulbs set." if not wrong else
          f"{scene['name']}: not as asked:\n  " + "\n  ".join(wrong), flush=True)
    if once or not scene.get("step") or len(frames) == 1:
        return 1 if wrong else 0
    end = time.time() + scene.get("lasts", 180) * 60
    step = 1
    # Lights seen on: one with no power at the wall never is, and does not count.
    lit = set()
    while time.time() < end:
        now = states()
        lit |= {item["e"] for item in watch if now.get(item["e"], {}).get("state") == "on"}
        time.sleep(scene["step"])
        now = states()
        if any(now.get(light, {}).get("state") == "off" for light in lit):
            print("A light was turned off: stopped.")
            return 0
        paint(frames[step % len(frames)], scene.get("fade", 2))
        step += 1
    return 0


# ---- main ----------------------------------------------------------------

def main(argv):
    args = argv[1:]
    layout = None
    if "--layout" in args:
        at = args.index("--layout")
        layout = load_yaml(args[at + 1])
        del args[at:at + 2]
    once = "--once" in args
    args = [a for a in args if a != "--once"]
    if args == ["stale"]:
        wrong = stale()
        print("\n".join(wrong))
        return 1 if wrong else 0
    if len(args) < 2 or args[0] not in ("check", "frames", "preview", "play", "build"):
        print(__doc__, file=sys.stderr)
        return 2
    if args == ["build", "all"]:
        layout = layout or hub_layout()
        return max([run("build", s.split(".")[1], None, layout, once) for s in scene_scripts()])
    return run(args[0], args[1], args[2] if len(args) > 2 else None, layout or hub_layout(), once)


def run(command, name, out, layout, once):
    path = scene_path(name)
    scene = load_yaml(path)
    frames, problems, waiting = compile_scene(scene, layout, load_yaml(PALETTE))
    for line in problems:
        print("WRONG  ", line)
    for line in waiting:
        print("WAITING", line)
    if problems:
        return 1
    if command == "frames":
        print(table(frames, layout))
    elif command == "preview":
        with open(out, "w") as handle:
            handle.write(preview(scene, frames, layout))
    elif command == "play":
        return play(scene, frames, layout, once)
    elif command == "build":
        with open(package_path(path), "w") as handle:
            handle.write(build(path, scene, frames, layout))
        print(os.path.relpath(package_path(path), REPO))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
