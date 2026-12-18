# Now-playing wall display

Status: parts list settled, nothing bought. Dated 2026-12-18.

A 2×2 grid of 64×64 LED matrix panels (128×128 pixels) on the wall by the
turntable. Shows album art, title and artist from the house's now-playing
record, and a large volume number while the knob is being turned.

## Parts

From Apollo's store, prices read on 2026-12-18, before shipping and tax.

| Item (store name) | Qty | Each | Total |
|---|---|---|---|
| M-1 LED Matrix (controller plus one 64×64 panel) | 1 | $64.99 | $64.99 |
| M-1 LED Matrix Panel Only (2.5 mm pitch, 160 mm square) | 3 | $36.99 | $110.97 |
| M-1 LED Matrix Data Cable Only | 3 | $1.99 | $5.97 |
| M-1 LED Matrix Power Module Only, no add-ons | 3 | $5.99 | $17.97 |
| | | | **$199.90** |

Apollo also sells a "(North America) 4 Panel Full Kit" add-on at $162.85: three
panels, stands, data cables, power modules, four USB-C cables and two dual-port
wall chargers. Decided 2026-12-18 not to use it. The same three panels, data
cables and power modules cost $134.91 as the individual lines above; the extra
buys desk stands, 1.5 m cables and two wall plugs, none of which suit a framed
wall mount fed by one mains lead.

Still to pick: the exact four-port charger model.

Bought elsewhere:

| Item | Qty | Why |
|---|---|---|
| Desktop USB-C charger: four USB-C ports, each able to give 5 V 3 A at the same time, with a detachable mains lead | 1 | Lives inside the frame, so one mains lead is the only cable down the wall. |
| USB-C to USB-C cable, 30 cm | 4 | Charger to the controller and to each power module. |
| Frame, backplate and diffuser | 1 | See below. |

Not buying: Apollo's wall plugs and 1.5 m cables (the charger replaces four of
each).

### Microphone add-on

The owner is adding Apollo's microphone add-on to the order (decided
2026-12-18). It may go unused. If it is used, these rules hold:

- Sound is processed on the display itself. No audio, and no fingerprint of
  audio, leaves the device: not to the hub, not to any cloud.
- The only thing the firmware may publish is a loudness or frequency-band
  level, for a visualiser. No recording, no wake word, no speech or music
  recognition.
- The firmware does not set up the microphone at all unless a feature needs
  it, and that firmware lives in this repo so the rule can be checked.
- Turntable recognition stays as designed: from the WiiM's line-in state and
  record tags, never from listening to the room.

## Size

Apollo's panels are 2.5 mm pitch and 160 mm square, so the lit area is
32 × 32 cm.

## Wiring

Data snakes through the grid: top-left → top-right → bottom-right →
bottom-left. The bottom two panels are mounted rotated 180° so the ribbon
cables stay short.

## Frame

- Backplate: 6 mm plywood or 3 mm aluminium composite, with holes for the
  panels' M3 mounting posts, ribbon cables and power leads. All four panels
  screw to one plate so they sit flat and tight, which is what hides the seams.
- Diffuser: 3 mm smoked or "black LED" acrylic, held 5-8 mm in front of the
  LEDs. Closer gives sharper pixels, further gives softer round dots.
- Surround: a simple wooden frame about 50 mm deep to hide the controller,
  power modules, charger and cables, with slots top and bottom so the charger
  has airflow.
- Hanging: about 1.5 kg. One picture hook or heavy-duty removable strips, so
  it leaves with the tenants.
- Cables: one mains lead down the wall. Everything else is inside the frame.

## Firmware

- ESPHome `hub75` display, board `apollo-automation-m1-rev6`, 64×64 panels,
  2 rows × 2 columns, zigzag layout, drawn with LVGL like the knob.
- Reads `sensor.now_playing` (build plan, Task 10). Artwork is fetched from
  the hub and scaled to the panel.
- Layouts: artwork full-frame with title and artist scrolling along the
  bottom; a large volume number for three seconds when the volume changes;
  dark when nothing is playing.
- Brightness capped at about 30% in firmware, lower in the evening, off in
  Night and Movie modes.

## Not yet proven

1. **128×128 under ESPHome on this controller.** ESPHome documents multi-panel
   grids and supports this board, and Apollo documents 2×2 at 128×128, but
   Apollo's guide is for the WLED firmware the board ships with. No source
   shows the two together. First test on arrival, with one extra panel before
   building the frame.
2. **Fetching and scaling album art on the device.** If it is too heavy, the
   hub scales the artwork and the display fetches the small version.
3. Fallback if either fails: a Raspberry Pi Zero 2 W with an RGB matrix
   adapter driving the same panels. Panels, power and frame are unchanged.

## Order of work

1. Buy the Apollo parts and the charger.
2. Prove 128×64 with two panels under ESPHome on the bench, then 128×128 and
   artwork with all four.
3. Build the frame around the working grid.
