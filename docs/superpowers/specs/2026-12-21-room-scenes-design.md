# Scenes room by room: design and plan (2026-12-21)

Approved in conversation on 2026-12-21. Design and build steps in one file.

## Why

Scenes covered all of downstairs at once, one Apple Home button each, and
turning any light off ended the whole scene. Dimming everything needed someone
at a computer.

## What people get

- One button per room in Apple Home that opens to a list, like House Mode:
  Living Room, Kitchen, Chandelier, Entryway and Hallway Scene. Each lists
  Daylight, every scene, and Custom. **Downstairs Scene** sets every room and
  also has Late Night; it shows Custom when rooms differ.
- **Downstairs Lights**: one light for all of them.
- Scene names carry coloured dots that look like the scene.
- A room shows its part of the whole scene. Rooms on the same scene stay in
  step with each other.
- A light keeps its scene until it is changed:
  - off: it stays off, the others go on; on again, it is back in the scene;
  - brightness: the scene goes on at the new brightness;
  - colour: the light keeps that colour until a scene is picked again, or it
    is turned off and on.
- No time limit. Goodnight, Daylight and Late Night (when picked by hand) end
  scenes. The automatic late night start leaves a running scene alone.
- Custom means "as the lights are now". Picking it freezes the room. It exists
  because HomeKit ignores a selection with no state, so "none" must be a toggle.
- The old scene buttons leave Apple Home. Voice names keep working.

## Approaches

1. **One player for all rooms, driven by the clock (chosen).** Each room
   remembers its scene. The step is worked out from the time of day, so rooms
   agree, and a restart or a reload picks up where it was.
2. A generated script per scene and room: 20 or more long scripts, each with
   its own loop to stop and restart.
3. Lightstage: has a player, but no rooms or Apple Home side, and has not
   driven real bulbs yet.

## Parts

| File | What |
|---|---|
| `packages/scene_<id>.yaml` (generated) | `script.scene_data_<id>` answers with the frames by room; `script.<id>` sets it everywhere, for voice |
| `packages/light_scene_rooms.yaml` (generated) | the selectors, what each room remembers, the group, `script.scene_data_rooms` |
| `packages/light_scenes.yaml` (by hand) | the engine: set, paint, run, and the automation that notices changes |

- `input_text.scene_in_<room>`: scene ID or `daylight`.
- `input_number.scene_level_<light>`: 0 as designed, 2 to 255 the average
  brightness someone asked for, 256 someone chose a colour.
- The engine marks its own commands with a transition ending in .03 seconds
  (too fine for a bulb to notice), so that it can tell them from a person's.
  Daylight following marks its own (`:al:` in the context).

## Steps

- [ ] Generator: frames by room, `look`, rooms file; `lasts` goes. Tests in `tests/test-light-scenes.sh`.
- [ ] Engine, tested in a real Home Assistant with made-up bulbs (`tests/hub-sim-scenes.py`), run by CI in the official image.
- [ ] Daylight, Goodnight, late night, light recovery, Apple Home, docs.
- [ ] On the hub: the cabinet lights only.

## Review focus

A bulb with no power; a light turned on while off in its scene; dimming all of
downstairs at once; a hub restart or a deploy in mid-scene; picking the
selection that is already lit.
