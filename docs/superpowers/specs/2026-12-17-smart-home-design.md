# Smart home design

Date: 2026-12-17 · Status: awaiting owner approval

## Intent

A rented two-storey house that mostly runs itself and keeps getting better at it.
Lights come first: they follow daylight, respond to where people actually are, and
react to what is playing. The house learns from how it is used, but never changes
its own behaviour without the owner approving the change.

Two adults live here and both must be able to use everything from Apple Home and
Siri without ever learning how the system works. There is a toddler in the house.

## Goals

1. Every first-floor fixture is controllable for brightness, colour temperature and colour.
2. Lights track the sun through the day (cool and bright at midday, warm and dim at night).
3. Rooms with radar respond to presence and to position within the room, including
   people sitting still.
4. Lights respond to media: playback state and album art.
5. A weekly review finds patterns and friction in real usage and proposes changes.
6. All configuration lives in a public Git repository and is deployed from it.

## Non-goals

- Matching light colour to on-screen video. A TV backlight kit can be added separately.
- Replacing or rewiring wall switches. The owner is not concerned about switches.
- Cameras, object detection, local LLMs or fully local speech recognition.
- Other bedrooms and the rest of the second floor, until the first floor is working
  well. The child's bedroom is the exception.

## Anti-goals

These make the project a failure even if it technically works:

- Either adult has to open Home Assistant to do an everyday thing.
- Lights fight people: turning off on someone sitting still, or undoing a manual change.
- An automation written by an AI agent goes live without the owner approving it.
- A secret, the street address, a resident's name or location data lands in the public repo.
- Lights stop working when the internet is down.

## Constraints

- Renting: everything must plug in or screw in and leave with the tenants.
- Home Assistant Green (4 GB RAM, no GPU). Heavy analysis runs off the box.
- One Connect ZBT-2, which runs one protocol at a time. It runs Zigbee.
- The repository is public.
- All 20+ first-floor BR30 fixtures are on plain on/off switches (no dimmers).
- Wall switches stay on. The owner has said switches are not a concern, so no
  switch guards or remotes are planned. A bulb that has been switched off simply
  rejoins when power returns.
- Home Assistant Link is the paid cloud subscription. It is used for remote
  access, for agent sign-in from outside the house, and for speech recognition
  and speech output on the voice satellite, which the Green is too slow to do
  well locally. Nothing in the lighting, presence or media paths depends on it,
  and the weekly job reaches the Green over the local network.

## Hardware on hand

See [inventory](../../inventory.md). In short: Green, ZBT-2, Voice Preview Edition,
two MTR-1 radar multisensors with CO2, one PLT-1 plant sensor with temperature probe,
an M5Stack Dial, a few spare Hue bulbs, Govee outdoor lights, smart plugs, Apple TVs,
KEF LSX II LT speakers, a WiiM Pro with turntable, and a Nest doorbell.

## Approaches considered

### Hub

| Option | Trade-off | Decision |
|---|---|---|
| Home Assistant Green | Open, scriptable, config as files, official MCP server. Modest CPU. | **Chosen.** Already owned. |
| Homey Pro | More polished, less open. No Apple Home bridge, weaker fit for agent-written config. | Rejected |
| N100 mini PC | More power for cameras or local voice, neither of which is in scope. | Deferred. Migration is a backup and restore. |

### Bulbs for 20+ BR30 fixtures

| Option | Approx. per bulb | Trade-off | Decision |
|---|---|---|---|
| Third Reality ZB3 (Zigbee, colour) | $10 | Room-wide group commands, each bulb extends the mesh, pairs to the ZBT-2. 650 lm. | **Chosen.** 20 ordered. |
| WiZ BR30 colour (Wi-Fi) | $11 | Local control, but 20+ Wi-Fi clients and no true groups, so bulbs update one by one. | Fallback if the test pack disappoints |
| IKEA Kajplats (Thread) | $6–13 | No BR30 shape exists. | Rejected |
| Philips Hue BR30 colour | $20–30+ | Best quality, far over budget. | Rejected |

The owner picked Zigbee Third Reality after seeing this comparison.

### Where the learning happens

| Option | Trade-off | Decision |
|---|---|---|
| Statistical models on the Green | Runs locally, but the Green is underpowered and results are opaque. | Rejected |
| Fully autonomous agent that edits live config | Fast, but violates the approval rule. | Rejected |
| Off-box weekly review by Claude that opens pull requests | Explainable, reviewable, reversible. Depends on the owner merging. | **Chosen** |

### Where configuration lives

| Option | Trade-off | Decision |
|---|---|---|
| Home Assistant UI only | Easiest, but not reviewable and agents cannot propose diffs. | Rejected |
| YAML packages in Git, pulled onto the Green | Reviewable history and rollback. Slightly more setup. | **Chosen** |

## Design

### Layers

1. **Foundation.** Green on the router. ZBT-2 in Zigbee mode on its extension cable,
   away from the router. Existing devices added through their integrations.
   HomeKit Bridge exposes everything to Apple Home.
2. **Sensing.** MTR-1 radars give per-zone occupancy, target count, CO2 and light
   level. PLT-1 gives soil moisture and temperature. Phones give home or away.
3. **House state.** A single house mode (Morning, Day, Evening, Night, Away, Movie)
   derived from time, sun, presence and media. Automations read the mode instead of
   each re-deriving it.
4. **Behaviour.** Lighting, media reactions, air and plant alerts.
5. **Learning.** Weekly review and proposals.
6. **Voice.** Siri from day one. Voice Preview Edition with Claude as its
   conversation agent afterwards.

### Lighting

- **Grouping.** Each room's bulbs form a Zigbee group, so one command changes the
  whole room at once. Rooms may also have sub-groups (for example, cans over the
  couch) where radar zones make that useful.
- **Daylight following.** Colour temperature and brightness follow the sun's
  elevation per room group, with a warm, dim sleep profile at night.
- **Manual changes win.** If a person changes a light by any means (Apple Home, Siri,
  a remote, the dashboard), daylight following and presence rules leave that light
  alone until the room next becomes empty or the house mode changes.
- **Presence.** In radar rooms, lights come on when a zone is occupied and the room
  is dark enough, and stay on for as long as the radar sees someone, moving or not.
  They fade out after the room has been empty for a short delay.
- **Night.** In Night mode, presence triggers only a dim, warm path light. Bedrooms
  never turn on automatically at night.
- **Fail-safe.** A bulb that loses and regains power comes on at a usable warm white,
  so the wall switch always works as a plain light switch.
- **Accent and path lights (designer's call).** The spare Hue bulbs go in living
  room lamps and are the accent lights. The night path light is the room's own
  ceiling group at its lowest warm setting.
- **Rooms without radar** get daylight following and scenes only, until more
  sensors are added.

### Home and away (designer's call)

The house is Away when both adults' phones are away. Entering Away turns
everything off once and pauses daylight scenes. Presence lighting in radar rooms
keeps working while Away, so a sitter at home with the children still gets light.
Radar is deliberately not used to decide Away, because the dog would keep the
house permanently "occupied". Both adults use the Home Assistant app for location.

### A busy floor: more occupants than the radar can track

The first floor can hold two adults, a toddler, an infant and a dog. The zoned
radar tracks three moving targets at most and cannot tell a dog from a child.

- **Saturation rule.** While the zoned radar is tracking its maximum of three
  targets, no zone in that space may be turned off, because an untracked person
  may be standing in it.
- **Presence-only radars for coverage.** Areas where the question is only "is
  anyone here" use a presence-only radar (Apollo MSR-2). It measures presence
  rather than counting targets, so a crowd cannot overwhelm it, and it is better
  than the zoned radar at seeing someone sitting still. The kitchen gets one, so
  the living room radar no longer has to cover both spaces.
- **Off needs agreement.** Where two sensors cover a space, lights turn off only
  when both report it empty. Either one can turn lights on.
- **The dog.** The dog will trigger presence lighting. This is accepted: lights
  come on and fade out again. Rules that must not react to the dog (the child's
  room, notifications) are scoped to rooms or times where the dog is not present.

### Day-one starters

Carried over from the owner's notes: outdoor Govee lights on at sunset, the Nest
doorbell announces on the speakers, and a Goodnight scene. Smart plugs are exposed
to Apple Home with no automation until a use is named.

### Radar placement

Decided by the owner:

- **Living room** (zoned MTR-1). It may also see into the open-plan kitchen, but
  the kitchen has its own presence-only sensor, so living room zones stop at the
  kitchen boundary.
- **Child's bedroom** (tentative). The child is moving from a crib to a bed.

Zones are named and drawn after mounting.

### Sensor map

First floor: living room and kitchen (mostly open to each other), office, full
bathroom. Second floor: primary bedroom with bathroom and walk-in closet, two
smaller bedrooms (toddler, infant), one more bathroom.

| Space | Sensor | Status |
|---|---|---|
| Living room | MTR-1 zoned radar | Owned |
| Kitchen | MSR-2 presence radar, outlet mount at counter height | To buy |
| Office | MSR-2 presence radar | To buy |
| First-floor bathroom | Zigbee battery motion sensor | To buy |
| Toddler's bedroom | MTR-1 zoned radar | Owned |
| Primary walk-in closet | Zigbee battery motion sensor | To buy |
| Infant's bedroom | None yet. Revisit when the infant moves in, in a couple of months. | Later |
| Primary bedroom and bathrooms upstairs | None yet | Later |

A sensor only helps where the light it controls is smart. The bathroom and the
closet each need a smart bulb; the spare Hue bulbs cover these if the sockets
are standard. Motion sensors in the closet and bathroom hold the light for
several minutes after the last movement, since they cannot see someone
standing still.

### Child's room

This room is in scope even though the rest of the bedrooms are not.

- **Out of bed.** During the sleep window, a target appearing in a floor zone turns
  on a dim red nightlight and notifies the adults' phones. The rule triggers on
  someone appearing on the floor, not on the bed zone becoming empty, because this
  radar can lose a small child who is lying still.
- **Games.** Red light, green light: the light turns green or red and the radar
  catches movement during red. The floor is lava: floor zones are lava and the
  light reacts when one is entered. Games are started deliberately by an adult
  (button, voice or Apple Home), never automatically, and are blocked during the
  sleep window.
- **Light.** The room needs one colour-capable light. A spare Hue bulb in a lamp
  or the ceiling fixture covers it (designer's call).
- **Night.** No automatic lights other than the red nightlight. The sensor's own
  status LED is turned off.
- **Air.** The CO2 reading is logged; a sustained high reading notifies the adults.
- **Limits.** This is a convenience, not a safety monitor. It does not replace a
  baby monitor and nothing here should be relied on to detect an emergency.
- **Privacy.** The radar is not a camera. The child's name and this room's history
  never appear in the repo or in pull requests.

### Media

- Apple TV starts playing in the evening: living room switches to a Movie scene.
  Pause raises the lights slightly. Stop restores the previous state.
- Music on the KEF or WiiM: accent lights take their colour from the album art.
  Opt-in per room, off by default in Night mode.

### Volume knob (first thing to ship)

The M5Stack Dial, mounted and USB-powered, is the KEF volume knob and display.

- Turning changes KEF volume. The screen shows the level as a large number and a
  ring. Pressing toggles play and pause (mute when the turntable is the source).
- When idle the screen dims and shows the current track and source.
- Volume is capped because the knob is at toddler height. The KEF has its own
  maximum-volume setting, exposed by the KEF integration; set the cap there so
  it also limits the remote and the KEF app. The cap in Home Assistant stays as
  a second limit on the knob alone.
- It runs ESPHome and talks to the speakers through Home Assistant rather than
  to the speakers directly (designer's call). That costs a few milliseconds but
  means the cap, the track info and every later feature come from one place. It
  needs only the Green and the KEF integration, so it ships before any lighting.

### Now playing

One "now playing" record for the house, whatever the source. Everything that
cares about music reads it: the display, the Dial, album-art lighting.

| Source | Where title, artist and artwork come from |
|---|---|
| Streaming on the KEF | The KEF reports it |
| Streaming through the WiiM | The WiiM reports it |
| Apple TV | The Apple TV reports it |
| Turntable | Nothing reports it. See below. |

**Turntable.** Wiring is turntable to external preamp to WiiM line-in (RCA), then
optical to the KEF (confirmed). The TV uses the KEF's HDMI input. The preamp moves
with the turntable. The WiiM is left on its line input all the time, so its
source does not say whether a record is playing. With the CAST PRO-1 (below),
its signal detection says when a record starts and stops.

Goal set by the owner: turn the turntable on, drop the needle, and music plays
with nothing else to touch.

Privacy rule set by the owner: nothing that can hear the room may send audio or
fingerprints to the cloud. So there is no microphone anywhere in this feature.

How a record is identified:

1. *Which album and side: an NFC tag.* Each sleeve carries a sticker per side.
   Tapping it on the volume knob, which has a tag reader built in, sets the album
   and side. The first tap of an unknown tag asks which album it is and remembers
   the answer. Tracklists and artwork come from a public music database.
2. *Which track: a tap on the cable.* A splitter on the turntable's line-level
   output feeds a small audio input. This hears only what is in the groove and
   cannot hear the room. It detects the needle drop and the silences between
   tracks, and combines that with the known track lengths to follow along.
   All of this is local.
3. *Untagged records (optional, off by default).* The same cable tap can
   fingerprint a few seconds of the record and look it up online. Only a
   fingerprint of the record itself is sent, never room audio.

If nothing identifies the record, the display shows "Vinyl" and a generic image.
Identified plays can be scrobbled to Last.fm.

Considered and set aside: a camera reading tonearm position. It can estimate how
far into a side the needle is, but groove spacing varies so the estimate is
rough, it still needs the album from somewhere, and a camera in the living room
is a larger privacy cost than a cable tap. It remains a possible side project.

**Layout and signal path.** The turntable is moving to the side of the room, 12
to 15 feet from the speakers. The speakers are the KEF LSX II LT, which has HDMI,
optical and USB-C inputs but no analogue input, and accepts AirPlay 2, Google
Cast and UPnP over the network.

Chosen direction (designer's call, pending a listening test): replace the long
cable with an Apollo CAST PRO-1 at the turntable.

- Preamp line-out goes into the CAST PRO-1's line input. It appears in Music
  Assistant as a source, and Music Assistant plays it to the KEF over the
  network. No cable crosses the room.
- Sound starts a moment after the needle drops. That is acceptable for records.
- The CAST PRO-1 runs open ESPHome firmware. Apollo documents built-in signal
  detection for its line input (firmware 26.12.5.4 or newer): it tells Music
  Assistant when the source starts and stops, Music Assistant plays it on the
  player set in "Automatically play line-in on", and stops it about a minute
  after the sound ends. That covers needle drop to music with no Home Assistant
  automation. The threshold (default -50 dBFS) is tuned against a "Line In
  Level" reading. Limits: it listens only while nothing else plays on it, and
  only one player plays the source at a time.
- To be confirmed on the device: that playing to the KEF over the network wakes
  it from standby, that quiet lead-ins trigger it, and that track gaps do not
  stop it. Also whether "Line In Level" updates often enough to follow track
  gaps, which would remove the need for a separate cable-tap board.
- The CAST PRO-1 also has an optical output, so it can feed the KEF by cable
  if streaming over the network is not good enough.
- Fallback, and the arrangement until the above is proven: the current chain
  (preamp to WiiM line-in, optical to the KEF) with a longer optical cable. On
  this chain the KEF is turned on and set to optical by hand. A power-monitoring
  plug on the turntable could automate that, but it was set aside because the
  CAST PRO-1 is already ordered.
- The Dial lives at the turntable, since that is where sleeves get tapped and
  where volume is adjusted when a record goes on.
- The now-playing display sits under the TV by the speakers and briefly shows
  the volume level whenever it changes, so there is still a volume readout there.

**Display.** Two candidates: a 64x64 LED pixel matrix showing album art as pixel
art with scrolling title, or a small colour screen showing full artwork. The
owner has not chosen. Both read the same "now playing" record, so the choice
does not affect anything else.

### Air and plants

- CO2 above a threshold for a sustained period sends a notification suggesting
  fresh air. No light effects for this unless the owner asks.
- PLT-1 sends a notification when the plant needs water.

### Learning loop

1. Home Assistant records state history and who or what caused each change.
2. A weekly job on the owner's Mac asks Claude to read the last week through the
   Home Assistant API and look for:
   - manual actions repeated at similar times or in similar situations,
   - automations that were overridden shortly after they ran,
   - lights left on in empty rooms, and rooms where presence delays feel wrong.
3. Claude writes a short report and opens pull requests against this repo, one per
   proposed change, each explaining the evidence.
4. Each one is merged or closed. Since 2026-12-18 the owner lets Claude merge its
   own pull requests (auto-merge once checks pass); the owner can still close or
   revert any of them. Merged changes deploy to the Green.
5. Closed proposals are recorded so the same idea is not suggested again.

Usage reports contain presence patterns, so they stay on the owner's machine and
are never committed. Pull requests describe the evidence in general terms only.

### Agents

- Claude connects through the Home Assistant MCP server and can control only
  entities exposed to assistants.
- Muse is a second household AI assistant. It gets its own read-only user: it can
  see state and history but has no tools that change anything.
- Neither agent can enable an automation directly. Changes arrive as pull requests.
- This applies to the initial build too (designer's call, following the owner's
  rule that agent-written automations are shown before they turn on): every package
  arrives as a pull request, and merging is the approval. A merged change goes live
  once it passes validation on the Green.

### Repository and deployment

```
homeassistant/packages/   one YAML package per feature (lighting, presence, media, modes)
esphome/                  device configs for MTR-1, PLT-1 and the Dial
learning/                 the weekly review job and its prompts
docs/                     plan, inventory, design
```

- Secrets live in `secrets.yaml` on the Green and are never committed. A committed
  example file lists the keys with placeholder values.
- Rooms are named by function (living room, kitchen). People are referred to by
  role, never by name. No address, coordinates, network details or device serials.
- The Green pulls from the public repo, validates the configuration, and reloads
  only if validation passes.
- A pre-commit check blocks common secret patterns.

## Phases

| Phase | Outcome | Depends on |
|---|---|---|
| 0. Foundation | Green set up, both adults have accounts, existing devices added, Apple Home working | Nothing |
| 0b. Volume knob | Dial mounted, controlling and showing KEF volume, capped | Phase 0 (Green and KEF only) |
| 1. Bulb check | First bulbs paired and judged in a real room while the rest are still returnable | Phase 0 |
| 2. First-floor lighting | All BR30s replaced, grouped per room, daylight following live | Phase 1 |
| 3. Presence | Living room radar mounted, zoned and driving lights | Phase 2 |
| 3b. Child's room | Radar mounted, out-of-bed nightlight, then games | Phase 0 and one colour light |
| 4. Media | Movie scene, album-art accents | Phase 2 and 4a |
| 4a. Now playing | Unified record for KEF, WiiM and Apple TV, then a display | Phase 0b |
| 4b. Turntable: tags | Tap a sleeve on the knob to set album and side | Phase 0b, 4a |
| 4c. Turntable: track following | Cable tap follows tracks locally | Phase 4b |
| 5. Learning loop | Weekly review producing pull requests | Phases 2–3 running for two weeks |
| 6. Voice | Voice Preview Edition with Claude | Phase 0 |
| Later | Second floor, more radars, TV backlight | Owner's call |

## Budget for new purchases

| Item | Qty | Approx. cost |
|---|---|---|
| Third Reality BR30 colour bulbs | 20 | Ordered by the owner |
| Apollo MSR-2 presence radar, base, outlet mount and plug | 2 | about $106. Kitchen and office |
| Zigbee battery motion sensor | 2 | about $30-50. First-floor bathroom and primary closet |
| Home Assistant Link (yearly) | 1 | $65 |
| Google Device Access (one time) | 1 | $5 |

Prices are from buying guides in December 2026 and should be confirmed at purchase.

## Left to the builder

- Zigbee stack choice (the built-in integration or Zigbee2MQTT).
- Which daylight-following and album-art components to use.
- How the Green pulls and validates the repo.
- Exact thresholds, delays and brightness curves, which will be tuned in use.
- How the weekly job is scheduled on the Mac.

## Open questions for the owner

1. Sleep window times for the child's room, and whether the out-of-bed alert
   should also make a sound.
2. Exact count of first-floor BR30 fixtures, by room.
3. ~~Which Govee models are outdoors~~ Answered: one H8025 string, local control works.
4. Now-playing display: LED pixel matrix or a screen, and where it sits.
5. Does the toddler's nap or bedtime need its own quiet mode downstairs (volume
   cap, no light changes)? Bedrooms are upstairs and out of scope for now; the
   "never auto-on at night" rule is recorded for when they are added.
