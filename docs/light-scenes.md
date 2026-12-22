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
| Saved scenes | `homeassistant/packages/scene_<id>.yaml` | Written by `build`. Never edited by hand. `script.<id>` on the hub, so it is in Apple Home. |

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
6. **`build SCENE`**, or `build all` when this one is new (each scene stops
   the others by name), add voice names in
   `homeassistant/aliases.yaml`, and send the scene file and the built package
   through a pull request. After the deploy, run `script.<id>` once on the hub and read the lights back.

Add the scene's script to the `script.turn_off` step in
`homeassistant/packages/goodnight.yaml` and in
`homeassistant/packages/daylight.yaml`, so going to bed and "Daylight" both
stop it. A test fails if a scene is missing from either.

To end a scene and keep the lights on, run Daylight (`script.daylight`, in
Apple Home): it stops every scene and hands the lights back to daylight
following.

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
  every step, and it looks like the wrong colours. A scene that starts stops
  every other scene, and takes the lights from the late night lights'
  morning turn-off. `play` does the same.
- **A light switched off at the wall is not the end of a scene.** Only a light
  turned off after the scene started ends it. One with no power is skipped,
  and joins in at a later step once it has power. But a command to one bulb
  with no power waits about six seconds (a command to its group does not), so
  a pattern across a fixture that is off at the wall slows the scene down.
- **Read the lights back when the colours are not what you asked for.** The
  first frame can be right and another scene or routine paint over it later.
- **A new colour goes in the palette only after it was seen in the room**,
  with a note. Rejected colours are listed there too.

## When the layout changes

Bulbs swapped, re-paired or added change which bulb is where. After any layout
change, run `scripts/light-scene.py build all` and send the differences through
a pull request.

To add a light to a room that is already set up: put its bulbs in the layout
with their positions, add the light to `homeassistant/packages/lighting.yaml`,
and `build all`. The scene files stay as they are. A test fails if a saved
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
