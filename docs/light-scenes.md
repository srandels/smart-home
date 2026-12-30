# Designing light scenes

Scenes are designed with the person in the room, by eye, and saved once they
look right. `scripts/light-scene.py` is the one way to do it, so that every
session works the same way and the picture, the live run and the saved scene
cannot differ.

## What is where

| Thing | Where | Notes |
|---|---|---|
| Light layout | on the hub | Every bulb's position, the rooms, anchors such as `sofa` and `tv`. A floor plan, so never in the repo. `scripts/light-layout.py`. |
| Palette | `homeassistant/light_scenes/palette.yaml` | Colours judged by eye on the real bulbs, and the ones that were rejected. |
| Scene files | `homeassistant/light_scenes/<id>.yaml` | What you write. Aimed by fixture, room and position; no bulb names. |
| Saved scenes | `homeassistant/packages/scene_<id>.yaml` | Written by `build`. Never edited by hand. What the scene paints, by room, and `script.<id>` for voice. |
| Selectors | `homeassistant/packages/light_scene_rooms.yaml` | Written by `build`. One per room and one for downstairs, in Apple Home; and `light.downstairs_lights`. |
| The engine | `homeassistant/packages/light_scenes.yaml` | By hand. Paints each room and notices what people change. `tests/hub-sim-scenes.py` runs it on made-up bulbs. |

A scene covers every light in the shared rooms (`SCENE_ROOMS` in the tool). A
light no layer names copies, as a whole, the bulb nearest to it, in its own
room and of its own kind where it can, so a new light needs no change to any scene file. Name
its fixture in a layer to choose for it. `rest: leave` in a scene file leaves
unnamed lights as they are.

The format of a scene file is at the top of `scripts/light-scene.py`.
`berlin.yaml` is a worked example with every kind of layer.

## The loop

Load the hub's address and token first: `set -a && . ./.env && set +a`. Work
in a worktree as for any change.

1. **Look at the space.** `scripts/light-layout.py pull FILE` (outside the
   repo) and read it: fixture IDs, which way x and y run, the anchors. Pass it
   with `--layout FILE` to save a trip to the hub on each command.
2. **Write the scene file.** Start from the palette. Think in places: over
   the sofa, around the chandelier, nearest the TV.
3. **`check`**, then **`frames`** to read every step as a table.
4. **`preview SCENE OUT.html`** and look at it before touching the lights. To
   see it yourself, take a picture with headless Chrome
   (`--headless=new --screenshot=OUT.png --virtual-time-budget=4000`). To show
   the person, send them the file. It shows the floor plan: write it outside
   the repo.
5. **`play SCENE`** to put it on the real lights. It reads the first frame
   back and says which bulbs are not as asked. Run it in the background for a
   moving scene; it stops when one of its lights is turned off. Change the
   file and play again until the person says it looks right.
6. **`build`**, which writes every scene and the selectors. Give the scene a
   `look` (coloured dots that go after its name in Apple Home), add voice names
   in `homeassistant/aliases.yaml` and its script to `exclude_entities` in
   `homeassistant/packages/apple_home.yaml`, and send it all through a pull
   request. After the deploy, set it in a room and read the lights back.

## How a scene behaves on the hub

A room keeps its scene until someone picks another, Daylight or Custom, or
says good night. There is no time limit.

- A light turned off stays off, and the others go on. Turned on, it is back.
- A light dimmed or brightened goes on with the scene at that brightness,
  `light.downstairs_lights` included.
- A change made to a light's bulbs one by one, as the voice assistant does,
  counts as a change to the light.
- A light given a colour keeps it until a scene is picked again, or it is
  turned off and on.
- A room shows its part of the scene. Rooms on one scene move together.
- Custom is what a selector shows when the lights were changed by hand, or
  when rooms differ. Picking it keeps a room as it is now.
- The automatic late night lights leave the house alone while a room has a
  scene.

## What the bulbs taught us

The tool takes care of the first three; the rest are judgement.

- **2 of 255 is the lowest level that holds.** At 1 the bulbs turn off.
  `check` refuses it.
- **Daylight following repaints lights it is not told to leave alone**, and
  it can only be told about a light that is on. `play` and the built script
  turn a dark light on in the scene's colour first, then hold, then paint.
- **A Zigbee bulb sometimes does not answer**, most often when a scene starts
  from bright lights. The first frame is painted twice, commands from `play`
  are retried, and a moving scene repaints every bulb each step.
- **Blues and violets read dimmer than reds at the same level.** Give them a
  notch more (Berlin: reds at 2, magenta and cyan at 3, violet and indigo
  at 5).
- **Late at night, dim.** A scene that looked fine at 8 pm was "a little too
  much" at 11:40.
- **An "off" scene turns nothing on.** Do not add a helpful light nobody
  asked for.
- **`play` turns lights on.** Only run it when the person is expecting it.
  A test run once fought someone switching the lights off for the night.
- **Tune by halving.** Too red at hue 24, too yellow at 31, right at 28.
- **Two scenes on the same lights fight.** Each repaints over the other
  every step, and it looks like the wrong colours. A room has one scene;
  `play` first ends the scenes on the hub.
- **A light switched off at the wall joins in once it has power.** A command to one bulb
  with no power waits about six seconds (a command to its group does not), so
  a pattern across a fixture that is off at the wall slows the scene down.
- **The radio takes only so many commands at once.** Each one to a light is a
  broadcast, and a brightness slider sends several a second to every light.
  With scene repaints on top it answered BUSY and the Home app's slider jumped
  back (2026-12-30). Do not add a repaint the lights do not need;
  `tests/hub-sim-scenes.py` counts them.
- **Read the lights back when the colours are not what you asked for.** The
  first frame can be right and another scene or routine paint over it later.
- **A new colour goes in the palette only after it was seen in the room**,
  with a note. Rejected colours are listed there too.

## When the layout changes

Bulbs swapped, re-paired or added change which bulb is where. After any layout
change, run `scripts/light-scene.py build` and send the differences through
a pull request.

To add a light to a room that is already set up: put its bulbs in the layout
with their positions, add the light to `homeassistant/packages/lighting.yaml`,
and `build`. The scene files stay as they are. A test fails if a saved
scene misses a light that daylight following runs in the shared rooms, so a
forgotten rebuild cannot be merged. Swapped bulbs no test can see: the layout
is not in the repo.

## Not covered yet

- Effects faster than a few seconds a step. Each step is a set of commands
  from the hub; strobes and music sync would need something on the bulbs.
- Scenes with a schedule or a morning clean-up of their own, such as the late
  night lights (`late_night.yaml`), which is still written by hand.
- Strings and strips (the patio lights), which have a path, not bulbs.
- Bulb height: aiming is by position on the plan only.
