# Now-playing wall display

Status: proposed, nothing bought. Dated 2026-12-18.

A 2×2 grid of 64×64 LED matrix panels (128×128 pixels) on the wall by the
turntable. Shows album art, title and artist from the house's now-playing
record, and a large volume number while the knob is being turned.

## Parts

| Part | Qty | Why | Confirmed? |
|---|---|---|---|
| Apollo M-1 controller, Rev 6, with its 64×64 panel | 1 | ESP32-S3 built for these panels. ESPHome has a ready-made board setting for it. Four panels is its stated limit. | Board setting and four-panel limit confirmed. Price and exact kit contents to check on the product page. |
| Matching 64×64 panel, same pixel pitch as the M-1's | 3 | The rest of the grid. Must be 1/32 scan ("half scan") indoor panels. | Pitch of the M-1's own panel not confirmed. Buy the extras from Apollo if offered so they match; otherwise match pitch and scan type exactly. |
| Apollo Matrix Power Module | 3 | Apollo requires one for every panel after the first. Each panel gets its own USB-C feed. | Confirmed in Apollo's multi-panel guide. |
| USB-C charger with four ports, each 5 V 3 A, and four USB-C cables | 1 | One feed per panel. | Sizing from Apollo's figure of about 3 A per panel at full white. |
| Frame, backplate and diffuser | 1 | See below. | Dimensions depend on pitch. |

Not buying: the M-1 microphone add-on. The display must not be able to hear
the room.

Rough total: $120-180, to be firmed up once the prices above are checked.

## Size

- 2.5 mm pitch: 32 × 32 cm lit area.
- 3 mm pitch: 38 × 38 cm.
- 2 mm pitch: about 26 × 26 cm.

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
- Surround: a simple wooden frame about 40 mm deep to hide the controller,
  power modules and cables.
- Hanging: about 1.5 kg. One picture hook or heavy-duty removable strips, so
  it leaves with the tenants.
- Cables: four USB-C leads run down the wall in one sleeve to the charger.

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

1. Confirm prices, the M-1's panel pitch and whether Apollo sells matching
   panels and how many power modules a 2×2 needs.
2. Buy the M-1 and one extra panel. Prove 128×64 under ESPHome on the bench.
3. Buy the other two panels and power modules. Prove 128×128 and artwork.
4. Build the frame around the working grid.
