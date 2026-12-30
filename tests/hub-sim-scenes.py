"""The light scene engine in a real Home Assistant core, with made-up bulbs.

    python tests/hub-sim-scenes.py            (needs the homeassistant package)
    python tests/hub-sim-scenes.py by-hand    only the changes made by hand
    python tests/hub-sim-scenes.py scenes     only the rest; the two can run
                                              at the same time

Loads the real packages (light_scenes, light_scene_rooms, scene_<id>, daylight,
goodnight, late_night). The bulbs and groups are simulated, and so is daylight
following: what matters of it is that it repaints a light that comes on and
lets go of one that goes off. Touches no network and no real light.
tests/test-hub-sim-scenes.sh runs this; takes about five minutes.
"""
import asyncio
import importlib.util
import os
import shutil
import sys
import tempfile
import time

import yaml
from homeassistant import bootstrap, config_entries, loader
from homeassistant.config import async_hass_config_yaml
from homeassistant.core import Context, HomeAssistant, callback
from homeassistant.setup import async_setup_component

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
PACKAGES = os.path.join(REPO, "homeassistant", "packages")
FAILED = []

BULBS = '''
from homeassistant.components.light import ColorMode, LightEntity, LightEntityFeature
class Sim(LightEntity):
    _attr_should_poll = False
    _attr_supported_color_modes = {ColorMode.HS, ColorMode.COLOR_TEMP}
    _attr_supported_features = LightEntityFeature.TRANSITION
    _attr_min_color_temp_kelvin = 2202
    _attr_max_color_temp_kelvin = 7042
    def __init__(self, name, members=()):
        self.entity_id = "light." + name
        self._attr_name, self._attr_unique_id = name, name
        self.members, self.parent, self.dead, self.commands = members, None, False, 0
        self._attr_is_on, self._attr_brightness = False, 200
        self._attr_color_mode, self._attr_color_temp_kelvin = ColorMode.COLOR_TEMP, 4000
        for m in members: m.parent = self
    def put(self, on, kw):
        if self.dead: return
        self._attr_is_on = on
        if "brightness" in kw: self._attr_brightness = kw["brightness"]
        if "hs_color" in kw:
            self._attr_color_mode, self._attr_hs_color = ColorMode.HS, kw["hs_color"]
            self._attr_color_temp_kelvin = None
        if "color_temp_kelvin" in kw:
            self._attr_color_mode, self._attr_color_temp_kelvin = ColorMode.COLOR_TEMP, kw["color_temp_kelvin"]
            self._attr_hs_color = None
        self.async_write_ha_state()
    def spread(self, on, kw):
        self.commands += 1
        for m in self.members: m.put(on, kw)
        self.put(on, kw)
        if self.parent: self.parent.gather()
    def gather(self):
        lit = [m for m in self.members if m._attr_is_on]
        self._attr_is_on = bool(lit)
        if lit: self._attr_brightness = round(sum(m._attr_brightness for m in lit) / len(lit))
        self.async_write_ha_state()
    async def async_turn_on(self, **kw): self.spread(True, kw)
    async def async_turn_off(self, **kw): self.spread(False, kw)
async def async_setup_platform(hass, config, add, info=None):
    out = []
    for group, count in hass.data["sim_layout"].items():
        bulbs = [Sim(f"{group}_{n + 1}") for n in range(count)] if count > 1 else []
        out += bulbs + [Sim(group, bulbs)]
    hass.data["sim"] = {e.entity_id: e for e in out}
    add(out)
'''


def check(what, ok, seen=""):
    print(("ok   - " if ok else "FAIL - ") + what + ("" if ok else f"   {seen}"), flush=True)
    if not ok:
        FAILED.append(what)


def packages():
    spec = importlib.util.spec_from_file_location("ls", os.path.join(REPO, "scripts", "light-scene.py"))
    ls = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ls)
    return ls


async def start(config_dir, lights, following):
    hass = HomeAssistant(config_dir)
    loader.async_setup(hass)
    hass.config.skip_pip = True
    hass.config_entries = config_entries.ConfigEntries(hass, {})
    await bootstrap.async_load_base_functionality(hass)
    hass.data["sim_layout"] = lights
    held = {switch: set() for switch in following.values()}

    def show(switch):
        hass.states.async_set(switch, "on", {"manual_control": sorted(held[switch])})

    for switch in held:
        show(switch)

    async def daylight(light):
        await hass.services.async_call(
            "light", "turn_on", {"entity_id": light, "brightness": 200, "color_temp_kelvin": 4000},
            blocking=True, context=Context(id=f"0:al:{light[-8:]}"))

    async def manual(call):
        for light in call.data.get("lights") or [l for l, s in following.items() if s == call.data["entity_id"]]:
            (held[call.data["entity_id"]].add if call.data["manual_control"]
             else held[call.data["entity_id"]].discard)(light)
        show(call.data["entity_id"])

    async def apply(call):
        for light in call.data.get("lights") or [l for l, s in following.items() if s == call.data["entity_id"]]:
            if hass.states.get(light) and hass.states.get(light).state == "on":
                await daylight(light)

    hass.services.async_register("adaptive_lighting", "set_manual_control", manual)
    hass.services.async_register("adaptive_lighting", "apply", apply)

    @callback
    def switched(event):
        light, old, new = event.data["entity_id"], event.data["old_state"], event.data["new_state"]
        if light in following and old and new and old.state != new.state:
            if new.state == "off":
                held[following[light]].discard(light)
                show(following[light])
            elif new.state == "on":
                hass.async_create_task(daylight(light))

    hass.bus.async_listen("state_changed", switched)
    config = await async_hass_config_yaml(hass)
    for domain in ("light", "input_text", "input_number", "input_boolean", "input_select",
                   "input_datetime", "script", "automation", "template"):
        assert await async_setup_component(hass, domain, config), domain
    await hass.async_start()
    await asyncio.sleep(1)
    return hass


async def main():
    ls = packages()
    rooms = ls.load_yaml(ls.ROOMS_PACKAGE)
    index = rooms["script"]["scene_data_rooms"]["sequence"][0]["variables"]["data"]
    counts = {"living_room_ceiling": 7, "kitchen_ceiling": 6, "kitchen_cabinets": 2,
              "kitchen_peninsula": 2, "kitchen_sink": 1, "dining_chandelier": 6,
              "entryway": 3, "downstairs_hallway": 3}
    following = ls.following()
    data = {sid: ls.load_yaml(ls.package_path(sid))["script"][f"scene_data_{sid}"]
            ["sequence"][0]["variables"]["data"] for sid in ls.scene_ids()}
    names = {sid: ls.label(ls.load_yaml(ls.scene_path(sid))) for sid in ls.scene_ids()}

    tmp = tempfile.mkdtemp()
    os.makedirs(f"{tmp}/packages")
    os.makedirs(f"{tmp}/custom_components/sim")
    for name in os.listdir(PACKAGES):
        if name.startswith("scene_") or name in (
                "light_scenes.yaml", "light_scene_rooms.yaml", "daylight.yaml",
                "goodnight.yaml", "late_night.yaml"):
            shutil.copy(os.path.join(PACKAGES, name), f"{tmp}/packages/{name}")
    with open(f"{tmp}/custom_components/sim/light.py", "w") as handle:
        handle.write(BULBS)
    open(f"{tmp}/custom_components/sim/__init__.py", "w").close()
    with open(f"{tmp}/custom_components/sim/manifest.json", "w") as handle:
        handle.write('{"domain": "sim", "name": "Sim", "version": "1", "documentation": "",'
                     ' "codeowners": [], "requirements": [], "dependencies": [], "iot_class": "calculated"}')
    with open(f"{tmp}/configuration.yaml", "w") as handle:
        handle.write("homeassistant:\n  packages: !include_dir_named packages\n"
                     "light:\n  - platform: sim\n"
                     "input_select:\n  house_mode:\n    options: [Day, Night]\n")
    hass = await start(tmp, counts, following)
    sim = hass.data["sim"]
    state = lambda e: hass.states.get(e).state  # noqa: E731

    async def call(name, context=None, **data):
        await hass.services.async_call(*name.split("."), data, blocking=True, context=context)

    async def pick(room, option):
        await call("select.select_option", entity_id=f"select.{room}_scene", option=option)

    def wanted(sid, room, light, level=None):
        """bulb -> (brightness, colour) now, as the scene has it."""
        part, step = data[sid]["rooms"][room], index["scenes"][sid]["step"]
        n = int((time.time() + 0.5) // step) if step else 0
        frame = part["frames"][n % len(part["frames"])]
        out = {}
        for c in frame:
            if c["l"] == light:
                b = c["b"] if not level else max(2, min(255, round(c["b"] * level / part["avg"][light])))
                for e in c["e"]:
                    for bulb in [m.entity_id for m in sim[e].members] or [e]:
                        out[bulb] = (b, c.get("hs") or c.get("k"))
        return out

    def shown(light):
        return {b: (sim[b]._attr_brightness,
                    list(sim[b]._attr_hs_color) if sim[b]._attr_hs_color else sim[b]._attr_color_temp_kelvin)
                for b in [m.entity_id for m in sim[light].members] or [light]}

    async def is_painted(what, sid, room, light, level=None):
        # Not around a step: the scene is between two frames then.
        step = index["scenes"][sid]["step"]
        if step:
            at = time.time() % step
            if at < 2:
                await asyncio.sleep(2 - at)
            elif at > step - 1:
                await asyncio.sleep(step - at + 2)
        want, now = wanted(sid, room, light, level), shown(light)
        same = all(now[b][0] == w[0] and (now[b][1] == w[1] or
                   isinstance(w[1], list) and [round(v) for v in now[b][1]] == w[1])
                   for b, w in want.items())
        check(what, same, (want, now))

    async def by_hand():
        """What the Home app and the voice assistant really send."""
        lit = [l for l in every if "hallway" not in l]
        warm = names["warm_white"]

        def sent():
            return sum(sim[e].commands for l in lit for e in [l, *(m.entity_id for m in sim[l].members)])

        async def slide(*levels):
            for pct in levels:
                await call("light.turn_on", entity_id="light.downstairs_lights", brightness_pct=pct)
                await asyncio.sleep(0.25)

        # Every command to a light is a broadcast on the Zigbee network. Too
        # many at once and the radio answers BUSY, which makes the Home app
        # put its slider back (2026-12-30).
        await call("light.turn_on", entity_id=lit)
        await pick("downstairs", warm)
        await asyncio.sleep(9)
        before = sent()
        await slide(39, 18, 17)
        await asyncio.sleep(7)
        check("a slider drag sends nothing but the drag itself", sent() - before == 3 * len(lit), sent() - before)
        await is_painted("and the light is where the slider was left", "warm_white", "kitchen", "light.kitchen_ceiling", 43)

        await call("light.turn_off", entity_id="light.downstairs_lights")
        await asyncio.sleep(1)
        before = sent()
        await slide(1, 57, 100)
        await asyncio.sleep(8)
        # The drag, daylight following once, and the scene's colour twice.
        check("from off, each light is painted twice and no more", sent() - before <= 6 * len(lit), sent() - before)
        for room, r in index["rooms"].items():
            for light in r["lights"]:
                if light in lit:
                    await is_painted(f"from off, in the scene at full: {light}", "warm_white", room, light, 255)

        # "Set the lights to 3500 K" by voice names every single bulb, not the
        # light they make up.
        await pick("downstairs", names["valor"])
        await asyncio.sleep(9)
        for bulb in sim["light.living_room_ceiling"].members:
            await call("light.turn_on", entity_id=bulb.entity_id, color_temp_kelvin=3500, brightness=255)
        for bulb in sim["light.dining_chandelier"].members:
            await call("light.turn_on", entity_id=bulb.entity_id, brightness=128)
        # Past the next step, and well clear of the one after it.
        step = index["scenes"]["valor"]["step"]
        await asyncio.sleep(step - time.time() % step + step / 2)
        check("bulbs given a colour one by one keep it at the next step",
              all(v == (255, 3500) for v in shown("light.living_room_ceiling").values()), shown("light.living_room_ceiling"))
        check("and the room shows Custom", state("select.living_room_scene") == ls.CUSTOM)
        await is_painted("bulbs dimmed one by one stay dimmed", "valor", "dining_room", "light.dining_chandelier", 128)

    async def finish():
        await hass.async_stop(force=True)
        shutil.rmtree(tmp, ignore_errors=True)
        print(f"{len(FAILED)} failed" if FAILED else "all passed")
        return 1 if FAILED else 0

    # Start: everything is on, except the hallway, whose bulbs have no power.
    for bulb in ["light.downstairs_hallway", *(f"light.downstairs_hallway_{n}" for n in (1, 2, 3))]:
        sim[bulb].dead = True
    every = [l for r in index["rooms"].values() for l in r["lights"]]
    await call("light.turn_on", entity_id=[l for l in every if "hallway" not in l])
    await asyncio.sleep(1)
    if "by-hand" in sys.argv:
        await by_hand()
        return await finish()
    check("a room with no scene shows Daylight", state("select.kitchen_scene") == ls.DAYLIGHT,
          state("select.kitchen_scene"))

    # One room.
    await pick("kitchen", names["berlin"])
    await asyncio.sleep(8)
    for light in index["rooms"]["kitchen"]["lights"]:
        await is_painted(f"Berlin in the kitchen: {light}", "berlin", "kitchen", light)
    check("the kitchen shows Berlin", state("select.kitchen_scene") == names["berlin"])
    check("the living room is not touched", shown("light.living_room_ceiling")
          ["light.living_room_ceiling_1"] == (200, 4000))
    check("downstairs shows Custom when rooms differ", state("select.downstairs_scene") == ls.CUSTOM)

    # Off stays off, the others go on, and on again is back in the scene.
    await call("light.turn_off", entity_id="light.kitchen_cabinets")
    before = sim["light.kitchen_ceiling"].commands + sum(m.commands for m in sim["light.kitchen_ceiling"].members)
    await asyncio.sleep(16)
    after = sim["light.kitchen_ceiling"].commands + sum(m.commands for m in sim["light.kitchen_ceiling"].members)
    check("a light turned off stays off at the next step", state("light.kitchen_cabinets") == "off")
    check("and the others go on moving", after > before)
    await is_painted("still Berlin", "berlin", "kitchen", "light.kitchen_ceiling")
    await call("light.turn_on", entity_id="light.kitchen_cabinets")
    await asyncio.sleep(6)
    await is_painted("turned on again, it is back in the scene", "berlin", "kitchen", "light.kitchen_cabinets")

    # Brightness.
    await call("light.turn_on", entity_id="light.kitchen_ceiling", brightness_pct=40)
    await asyncio.sleep(7)
    await is_painted("dimmed, the scene goes on at that level", "berlin", "kitchen", "light.kitchen_ceiling", 102)
    await asyncio.sleep(15)
    await is_painted("and keeps it at the next step", "berlin", "kitchen", "light.kitchen_ceiling", 102)
    await is_painted("other lights keep theirs", "berlin", "kitchen", "light.kitchen_peninsula")
    check("dimming keeps the selector on Berlin", state("select.kitchen_scene") == names["berlin"])

    # Colour.
    await call("light.turn_on", entity_id="light.kitchen_sink", hs_color=[120, 100], brightness=90)
    await asyncio.sleep(16)
    check("a light given a colour keeps it", shown("light.kitchen_sink")["light.kitchen_sink"] == (90, [120, 100]),
          shown("light.kitchen_sink"))
    await is_painted("and the rest stay in the scene", "berlin", "kitchen", "light.kitchen_peninsula")
    await call("light.turn_off", entity_id="light.kitchen_sink")
    await asyncio.sleep(1)
    await call("light.turn_on", entity_id="light.kitchen_sink")
    await asyncio.sleep(6)
    await is_painted("off and on again, it is back too", "berlin", "kitchen", "light.kitchen_sink")

    # Everywhere, with the hallway dead and a light off.
    await call("light.turn_off", entity_id="light.entryway")
    await pick("downstairs", names["sunset"])
    await asyncio.sleep(9)
    for room, r in index["rooms"].items():
        for light in r["lights"]:
            if "hallway" not in light:
                await is_painted(f"Sunset everywhere: {light}", "sunset", room, light)
    check("every selector shows Sunset", {state(f"select.{r}_scene") for r in [*index["rooms"], "downstairs"]}
          == {names["sunset"]})
    await call("light.turn_on", entity_id="light.downstairs_lights", brightness_pct=50)
    await asyncio.sleep(8)
    for room in ("living_room", "dining_room", "kitchen"):
        light = index["rooms"][room]["lights"][0]
        await is_painted(f"dimmed together: {light}", "sunset", room, light, 128)
    check("still Sunset", state("select.downstairs_scene") == names["sunset"])

    # The player stops (a deploy) and is started again.
    await call("script.turn_off", entity_id="script.light_scenes_run")
    await asyncio.sleep(61)
    check("a stopped player is started again", state("script.light_scenes_run") == "on")

    # Picking what is already picked, then Custom, then Daylight.
    seen = []
    hass.bus.async_listen("state_changed", callback(lambda e: seen.append(e.data["new_state"].state)
                          if e.data["entity_id"] == "select.kitchen_scene" else None))
    await pick("kitchen", names["sunset"])
    await asyncio.sleep(8)
    check("picking it again answers with a change, and undoes the dimming",
          len(seen) >= 2 and seen[-1] == names["sunset"], seen)
    await is_painted("as the scene has it", "sunset", "kitchen", "light.kitchen_ceiling")
    before = shown("light.living_room_ceiling")
    await pick("living_room", ls.CUSTOM)
    await asyncio.sleep(1)
    check("Custom shows Custom", state("select.living_room_scene") == ls.CUSTOM)
    await pick("kitchen", ls.DAYLIGHT)
    await asyncio.sleep(32)
    check("Custom leaves the lights as they were", shown("light.living_room_ceiling") == before)
    check("Daylight in the kitchen", set(shown("light.kitchen_ceiling").values()) == {(200, 4000)}
          and state("select.kitchen_scene") == ls.DAYLIGHT, shown("light.kitchen_ceiling"))
    await is_painted("the entryway is still in Sunset, dimmed", "sunset", "entryway", "light.entryway", 128)

    # Late night takes over from a scene; Daylight ends it; Goodnight ends all.
    await pick("downstairs", ls.LATE_NIGHT)
    await asyncio.sleep(9)
    check("Late Night shows, and has the lights", state("select.downstairs_scene") == ls.LATE_NIGHT
          and state("light.entryway") == "off" and state("light.kitchen_sink") == "on",
          state("select.downstairs_scene"))
    await pick("downstairs", names["valor"])
    await asyncio.sleep(9)
    check("a scene everywhere ends Late Night", state("input_boolean.late_night_lights_set") == "off"
          and state("select.downstairs_scene") == names["valor"], state("select.downstairs_scene"))
    await pick("downstairs", ls.DAYLIGHT)
    await asyncio.sleep(10)
    check("Daylight everywhere", state("select.downstairs_scene") == ls.DAYLIGHT
          and shown("light.dining_chandelier")["light.dining_chandelier_1"] == (200, 4000),
          state("select.downstairs_scene"))
    await asyncio.sleep(index["scenes"]["valor"]["step"])  # at its next step
    check("and the player stops", state("script.light_scenes_run") == "off")
    await call("script.berlin")
    await asyncio.sleep(8)
    check("by voice: Berlin everywhere", state("select.downstairs_scene") == names["berlin"])
    await call("script.goodnight")
    await asyncio.sleep(20)
    check("Goodnight: all off, and it stays off", all(state(l) == "off" for l in every if "hallway" not in l)
          and state("input_text.scene_in_kitchen") == "daylight")

    if "scenes" not in sys.argv:
        await by_hand()
    return await finish()


sys.exit(asyncio.run(main()))
