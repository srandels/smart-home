# As built

What is actually set up on the hub. Updated as things change. Dated 2026-12-18.

## Hub

- Home Assistant Green on Home Assistant OS 18.4, core 2026.12.2.
- The web interface is on port 80, not 8123.
- Signed in to Home Assistant Link.
- No backups configured yet.

## Radios

- Connect ZBT-2 runs Zigbee firmware with a new network formed (ZHA). See
  "Zigbee bulbs" below.

## Floors and rooms

| Floor | Area IDs |
|---|---|
| Downstairs | `living_room`, `kitchen`, `dining_room`, `office`, `downstairs_hallway`, `entryway`, `downstairs_bathroom` |
| Upstairs | `bedroom` (primary bedroom), `primary_bathroom`, `primary_closet`, `upstairs_bathroom`, `toddler_room`, `infant_room` |
| Outside | `back_patio` (more outdoor areas to come) |

Display names on the hub differ from the IDs for the children's rooms. Config in
this repo uses the IDs.

## Integrations

| Device | Integration | Entity used by config |
|---|---|---|
| KEF LSX II LT | KEF Connector 1.0.1 (store) | `media_player.kef` |
| KEF LSX II LT | Google Cast (built in) | `media_player.kef_cast` |
| WiiM Pro | WiiM (built in) | `media_player.wiim_pro` |
| WiiM Pro | Google Cast (built in) | `media_player.wiim_pro_cast` |
| Both, plus the voice satellite | Music Assistant 2.11.0 add-on | `media_player.kef_music_assistant`, `media_player.wiim_pro_music_assistant` |
| Voice Preview Edition | ESPHome | In `kitchen`. Wake word "Okay Nabu". Uses the Home Assistant Link pipeline |
| M5Stack Dial V1.1 | ESPHome (`esphome/dial.yaml`) | Volume knob in `living_room`. Allowed to call hub actions. Updates over Wi-Fi |
| Apollo MTR-1 (living room radar) | ESPHome (`esphome/living_room_radar.yaml`, Apollo 26.3.2.1) | `binary_sensor.living_room_presence`, `sensor.living_room_target_count`, `sensor.living_room_illuminance`, `sensor.living_room_co2`. See below |
| Kasa EP25 smart plugs (3) | TP-Link Smart Home (built in), local control. Needs "Third-Party Compatibility" on in the Kasa app | `switch.kasa_plug_1`, `switch.kasa_plug_2`, `switch.kasa_plug_3`, grouped as `switch.christmas_trees`. Each plug also reports power and energy. See "Christmas trees" below |
| Govee H8025 outdoor string lights | Govee Light Local (built in), LAN Control on in the Govee app | `light.outdoor_string_lights`, in `back_patio`. Its Matter code is not used |
| HomeKit Bridge | HomeKit Bridge (built in), `homeassistant/packages/apple_home.yaml` | See "Apple Home" below |
| HP printer | IPP (built in) | Status and ink levels only |
| LG washer (F3L2CYU) and dryer (RV13B6BSD) | LG ThinQ (built in, through LG's cloud; both machines are on the guest Wi-Fi) | `event.washer_notification`, `event.dryer_notification`, plus status and remaining-time sensors for each, in `upstairs_hallway`. `homeassistant/packages/laundry.yaml` tells both phones (`notify.adult_phone_1`, `notify.adult_phone_2`) and the voice satellite when a load finishes, when a wet load has been left in the washer (45 minutes, 2 hours and the next 7 am, until the dryer starts or someone says "the laundry is moved"; held while nobody is home), and when a machine reports a fault. Neither machine reports its door |
| Hatch sound machine | Hatch 2.0.6 (store) | Installed, waiting for the owner to sign in |

Checked on the KEF: volume set and read-back within a second, mute state and
track title, artist and album are all reported while streaming. Not yet checked
on the TV input.

The WiiM reports the turntable input as source `Line In`. It is left on that
input, so nothing switches the KEF on or to optical when a record starts. That
is done by hand until the CAST PRO-1 is set up.

Spotify is linked as a Music Assistant provider. A search from the hub returns
Spotify results. Playback through Music Assistant not yet checked.

Music Assistant creates its own device for each player. On 2026-12-18 the KEF's
and the WiiM's were put in `living_room` and the voice satellite's in `kitchen`
(hub settings, not files).

The voice assistant sees one player per device: `media_player.kef`,
`media_player.apple_tv` and the satellite's own speaker. The Cast and Music
Assistant duplicates, the WiiM and Music Assistant's Apple TV player
(`media_player.living_room`) are hidden from it (hub settings).

Voice music commands (play, pause, resume, skip, volume) are handled by
`homeassistant/packages/voice_music.yaml`, which picks the room (named, or a
default per satellite) and the player. "Play ..." by voice was checked
end to end on 2026-12-18: Spotify through Music Assistant to the KEF. Pause,
skip and volume were checked on the hub with the actions left out.

What "play ..." means is decided by `script.voice_music_pick`: genres and
moods go to a Spotify-made playlist, "my ..." to library playlists, "... like
X" and "X radio" to Music Assistant radio, and names are ranked by the artist
most of the top tracks agree on. Checked on 2026-12-18 against 32 phrases with
playback left out. A playlist in the library with exactly the spoken name wins
over everything (so "play Adele" plays the library's "Adele" playlist; "play
the artist Adele" plays the artist).

A title heard slightly wrong still finds the song: when most of the top results
are by one artist and that artist has a track whose words start the same as
what was heard, it plays that ("Gangsters Paradise" plays Coolio's "Gangsta's
Paradise", not a stranger's playlist with the misspelt name, which is what
happened on 2026-12-19).

Other people's playlists rank below songs: a playlist somebody else made is
only picked for a plain name when no song fits at all. Saying "the playlist X"
or "X playlist" still finds it, and genres and moods still go to playlists.
Spotify's own playlists and the library's keep their place.

"My ..." and "our ..." mean the library only when a playlist there is called
that or starts with it ("my liked songs", "my Discover Weekly"). Otherwise the
words are part of a title: "play My Way" plays the song. Before 2026-12-19 it
searched the library for "way" and played a playlist with "Wayne" in its name.

A name that is both a song and an album by the same artist plays the song
("play Thriller"). "The album Thriller" or "Thriller album" plays the album.
An album with exactly the name still beats a song that only nearly matches
("play Rumours" is the album).
`tests/hub-voice-pick.py` checks 33 phrases on the hub.

"What's playing", "what song is this", "who sings this" and the like are
answered from `sensor.now_playing` for the room (title and artist, "a record on
the turntable", "the TV"). Paused counts as nothing playing.
`tests/hub-whats-playing.py` checks the wording and the phrases on the hub.

Timers on the satellite are Home Assistant's own. Out of the box nearly every
timer phrase needs the word "timer"; `homeassistant/packages/voice_timers.yaml`
adds the ways people ask without it: "how much time is left", "how much
longer", "how many minutes are left", "when does it go off", "add 5 minutes",
"give me 2 more minutes", "take 2 minutes off", "cancel it", "hold the timer".
The answers are the built-in ones. Checked on 2026-12-19 on the kitchen
satellite with a real timer (typed, not spoken): set, asked, added to, paused,
resumed, shortened and cancelled. `tests/hub-voice-timers.py` checks 110
phrases on the hub by parsing them only.

- Added phrases go live with an ordinary deploy; no restart.
- "Pause the timer" and "resume the timer" used to pause and resume the music,
  because the music controls took any words after "pause". They now take a
  room only after "in" or "on" ("pause in the living room"); "pause the living
  room" no longer works.
- Not understood: "add a minute" (say "add one minute"). The package can add
  phrases but not fixed values, and "a" is not a number. That would need a
  `custom_sentences` folder on the hub, outside the packages.
- A name without the word "timer" is understood after "for" or "how much
  longer on" ("how much longer on the pasta"), not after "left on".

## Apple Home

One HomeKit Bridge, configured in `homeassistant/packages/apple_home.yaml`. Lights,
switches, fans, covers, climate, locks, scenes and scripts are in by default; the
house mode selector and the living room radar's presence, CO2, light level and
temperature are added by name. Config and diagnostic entities, hidden entities,
media players (already native in Apple Home over AirPlay) and internal plumbing
are left out. So are the single bulbs of a room's ceiling group
(`light.<room>_ceiling_<n>`): each room is one light, `light.<room>_ceiling`.
Anything people should start by hand is a scene or a script, since
HomeKit shows an automation only as an enable/disable switch.

Apple Home's "carbon dioxide detected" alert for the living room fires above
2000 ppm (`co2_threshold`), not the bridge's default 1000, which cooking on the
gas hob passes most evenings.

Apple Home does not take rooms from the hub: accessories land in the bridge's
room and are moved by hand in the Home app.

## Christmas trees

`homeassistant/packages/christmas_trees.yaml`. Three Kasa plugs, one per tree,
and "Christmas Trees" (`switch.christmas_trees_show`), which switches all three
and reads on when any is on. All four are outlets in Apple Home.

"Christmas Trees" is the one to use by voice or in the Home app. In season it
starts the song first and switches the plugs when the song is heard, so the
lights change several seconds after the command, together with the music. If
the song has not started after 20 seconds the lights change anyway. Switching a
single plug works as before: lights at once, jingle a few seconds later.
`switch.christmas_trees` is the plain group of plugs that the scripts act on;
it is not in Apple Home.

From December 1 to January 6, when the group goes from off to on, about ten
seconds of a random Christmas song plays on the KEF at volume 45; when it goes
from on to off, something grinchy or a sad trombone. One tree coming on while
another is already on plays nothing. The jingles follow
`binary_sensor.christmas_trees_lit`, which is unavailable while any plug is
unreachable, so a plug dropping off Wi-Fi and coming back plays nothing. The speaker is then put back:

| KEF was | Jingle plays on | Afterwards |
|---|---|---|
| Off | KEF | Off again |
| TV or record player | KEF | Same input, same volume |
| Music Assistant playing or paused | KEF | Same song, same place |
| Idle on Wi-Fi | KEF | Stopped, same volume |
| Something else streaming to it (AirPlay or Spotify from a phone), Bluetooth, USB | Kitchen voice satellite | KEF untouched |
| Not reachable | Kitchen voice satellite | - |

Checked on the real speakers: TV input, Music Assistant queue, idle on Wi-Fi,
and a second start while one is running. Not yet checked: KEF off (with the TV
on, a waking KEF jumps to the TV input), the voice satellite route, and a song
that fails to start.

TV sound during a jingle or voice-requested music: when the KEF leaves the TV
input, the Samsung TV falls back to its built-in speakers. The TV is not in
Home Assistant, so the workaround is on the TV itself: the built-in speaker
volume is set to 0 (Sound Output, TV Speaker, volume 0, then back to the KEF).
It survives turning the TV off with the remote; not yet known whether it
survives a power cut. If TV sound and music ever overlap again, check that
setting first.

Known limit: the songs come from Spotify through Music Assistant, and Spotify
allows one stream per account, so a jingle pauses Spotify for anyone listening
on that account elsewhere. Also, the jingle stays in the Music Assistant queue
as its last item.

The plugs are for the trees only until the new year; when they move, rename
them in Home Assistant and remove this package.

## Zigbee bulbs (from 2026-12-19)

Third Reality colour bulbs, paired straight to the ZBT-2. The A19s and the
BR30s both report model 3RCB01057Z: colour and 2200 to 7040 K white. The bulbs on one wall switch are
one Zigbee group, so they change at the same instant.

| Light | Bulbs | Area |
|---|---|---|
| `light.kitchen_ceiling` (group) | `light.kitchen_ceiling_1` to `_6`, the BR30 cans | `kitchen` |
| `light.kitchen_cabinets` (group) | `light.kitchen_cabinets_1`, `_2`, the PAR20-size cans over the cabinets, on their own wall switch | `kitchen` |
| `light.living_room_ceiling` (group) | `light.living_room_ceiling_1` to `_7`, the BR30 cans | `living_room` |
| `light.kitchen_peninsula` (group) | `light.kitchen_peninsula_1`, `_2` | `kitchen` |
| `light.kitchen_sink` | single bulb | `kitchen` |
| `light.dining_chandelier` (group) | `light.dining_chandelier_1` to `_6` | `dining_room` |
| `light.entryway` (group) | `light.entryway_1` to `_3`, one fixture inside the front door | `entryway` |
| `light.downstairs_hallway` (group) | `light.downstairs_hallway_1` to `_3`, narrow cans; from the kitchen end the order is 1, 3, 2 | `downstairs_hallway` |

Every first-floor fixture has smart bulbs except the office, whose four cans
are on a Lutron dimmer and keep their ordinary bulbs for now. 13 of the 20
BR30s are in use; 7 are spare. Every bulb is matched to its spot in the light
layout on the hub (bulbs in a fixture told apart by colour, 2026-12-21).

- Pairing and naming are done with `zha_onboard.py`, next to the other local
  tooling (outside the repo). It names bulbs `light.<group>_<n>`, sets the
  area and the power-on default, and makes the group.
- **Power-on default, set on every bulb:** on, brightness 203 of 255, 2700 K.
  This is what a bulb does when the hub cannot be reached.
- **Rejoining the group** (`homeassistant/packages/light_recovery.yaml`): a
  bulb that comes back at the wall copies the rest of its group; a whole
  group coming back gets the daylight-following setting; after a power cut
  (two or more groups back within 20 seconds) bulbs that were off go off
  again. Checked on the peninsula pendants 2026-12-19: one bulb unscrewed and
  back, the wall switch with the group on, and the wall switch with the group
  off. Not checked: a real power cut, where the hub restarts too.
- A bulb getting power back shows its last colour for a moment, then the
  default, then what the hub sends. The first flash is the bulb's own.
- The kitchen cans, peninsula, sink and chandelier are one room for presence
  and daylight following. The hallway and the entryway follow daylight only.
- The chandelier and sink pendant have amber glass shades, so they look
  warmer than the peninsula pendants at the same setting. All were read back
  from the bulbs at the same colour temperature on 2026-12-19.
- Apple Home shows the groups and single-bulb lights, not the bulbs inside a
  group.

## Light layout (started 2026-12-19)

Scenes are on hold until every bulb is paired and placed. They will be written
against a layout: each bulb's position in feet, its room, fixture and kind.
The real layout is a floor plan of the house, so it is not in this repo. It is
one file on the hub, `/config/light_layout.yaml`, next to `secrets.yaml`, and
is in the hub's backups. `homeassistant/light_layout.example.yaml` shows the
format with made-up positions.

- On the hub (`homeassistant/packages/light_layout.yaml`):
  `shell_command.light_layout_read` returns the file and
  `shell_command.light_layout_write` replaces it, refusing anything that is
  not a layout and keeping the one it replaces as `light_layout.yaml.bak`.
  Nothing on the hub reads the layout yet.
- From a computer on the home network (`scripts/light-layout.py`): `pull` and
  `push` fetch and replace the hub's file; `inventory` lists every light on
  the hub and adds newly paired bulbs to a layout without touching what is
  placed; `check` reports what is wrong or still waiting; `render` draws it.
  Keep the fetched file outside the repo.
- Positions come from a LiDAR scan of the downstairs (Polycam, free plan, 3D
  Space, exported as GLB) taken 2026-12-19. The cans and the ceiling mounts of
  the pendants and chandelier are read off the ceiling in the scan. Hanging
  fixtures themselves do not show up in it, so their heights and the
  chandelier's ring are measured by hand. The office, the downstairs bathroom
  and the patio were not in the scan.
- A spot whose position is known but whose bulb is not (`entity: null`) is
  matched by flashing the bulbs one at a time.

## Night and late night lights (2026-12-20)

In Night mode every downstairs light that is on, or comes on, is a nightlight:
a deep amber set as a colour (hue 28, full saturation; `[255, 119, 0]`) at 5%,
in place of the 2200 K warm white. It is the Night setting of daylight
following in `homeassistant/packages/lighting.yaml`, so it covers every room
there, the hallway and entryway included. Chosen by eye on the real bulbs:
hue 24 was too red and 31 too yellow. The bulbs' floor is brightness 2 of 255;
at 1 they turn off.

`homeassistant/packages/late_night.yaml`: from the "Late night lights start"
time (`input_datetime.late_night_starts`, 23:30) until Night ends, the shared
downstairs rooms are lit by six bulbs only, in the same amber at 5%: both
peninsula pendants, the sink pendant, the can in front of the fridge and the
two corner cans at the TV wall. It starts at that time if a light is on
downstairs, by "lights on" in the kitchen after that time, or by hand
("Late night lights", `script.late_night_lights`, in Apple Home). What is
still on from it is turned off when Night ends.

Not checked yet: the automatic start at the time, and the turn-off when Night
ends.

## Light scenes (2026-12-20)

Scenes are designed from where the bulbs are, with `scripts/light-scene.py`;
how to use it is in `docs/light-scenes.md`. A scene is one file in
`homeassistant/light_scenes/` that names colours from the shared palette
(`palette.yaml` there, every colour judged by eye on the real bulbs) and aims
them by fixture, room and position. It never names a bulb. The tool reads the
light layout from the hub and turns the scene file into a moving picture of
the floor plan, a live run on the real lights, and the saved hub script
(`homeassistant/packages/scene_<id>.yaml`, generated, not edited by hand).
A test fails if a scene file changes without its script being rebuilt.

Berlin (`light_scenes/berlin.yaml`, `script.berlin`) is the first: a dim
nightclub for the shared downstairs rooms, every bulb at 2 to 5 of 255 in deep
red, violet, indigo, magenta or cyan, moving slowly (a 10 second fade every
14 seconds). It ends when one of its lights is turned off, Goodnight included,
or after three hours. Voice names "Berlin", "nightclub", "the club". It was
tuned live first and saved by hand, then moved to a scene file the same day.
The generated script was run on the hub on 2026-12-20: it moved as designed
and stopped when one of its lights was turned off.

Valor (`light_scenes/valor.yaml`, `script.valor`, 2026-12-20) is the second:
a bright, soft coffee shop after a local roaster's pink cafe. Clean white
kitchen cans at full, pink peninsula pendants, a rose sink pendant, the
chandelier turning rose, blush and white, a blush-to-rose wash over the sofa,
sage green in the two TV-wall corners and a soft blue entryway, most of it at
about 80%. It moves every 20 seconds with a 15 second fade and ends like
Berlin. Voice names "Valor", "coffee shop", "the cafe". Tuned live with
`play`; the saved script has not been run on the hub yet.

Sunset (`light_scenes/sunset.yaml`, `script.sunset`, 2026-12-20) is the
third: a dim sunset to wind down under, at about 10 to 27%. Amber on the TV
wall, an orange wash over the sofa that breathes to coral, the chandelier
turning coral and rose, rose peninsula pendants and entryway, and a dusty
purple-pink in the kitchen. It moves every 30 seconds with a 25 second fade
and ends like Berlin. Voice names "Sunset", "wind down", "golden hour". Tuned
live with `play` and kept as first tried; the saved script has not been run on
the hub yet.

Solstice (`light_scenes/solstice.yaml`, `script.solstice`, 2026-12-21) is
the fourth: a frosty woodland lake on a solstice morning, bright enough to
start the day under. Frost-white kitchen cans at full with a drift of ice
blue, pale gold peninsula pendants and a low sun over the TV, spruce green at
the sink, the entryway and the two TV-wall corners, the chandelier turning
frost, spruce, ice and lake blue, and an ice-to-glacier wash over the sofa,
most of it at about 85%. It moves every 45 seconds with a 40 second fade
(20 and 15 was "a little distracting") and ends like Berlin. Voice names
"Solstice", "winter solstice", "frozen lake". Tuned live with `play`; the
saved script has not been run on the hub yet.

Christmas (`light_scenes/christmas.yaml`, `script.christmas`, 2026-12-25) is
Christmas morning before it is light: embers drifting along the TV wall, low
candlelight on the sofa side and lowest by the tree, an evergreen, red and
gold wreath turning in the chandelier, red and white peninsula pendants that
trade places, evergreen over the cabinets, holly at the door, and a warm
kitchen to make breakfast in. It moves every 12 seconds with a 9 second fade.
Voice names "Christmas", "Christmas morning", "Christmas scene". Tuned live
with `play`: spruce read as icy blue in the chandelier and over the cabinets,
so the greens are the palette's `evergreen`.

Starting a scene takes the lights over (2026-12-21). Each saved scene first
stops every other saved scene, and clears "Late night lights are set". Found
while tuning Solstice: Valor was still running on the hub and repainted the
lights pink between Solstice's steps, and at 06:00, when Night ended, the late
night lights' turn-off took the scene's hold on the cans for its own and
turned the kitchen and living room off. `play` does the same two things.
Because each scene names the others, adding or removing a scene means
rebuilding them all; the test says which are out of date.

Daylight (`homeassistant/packages/daylight.yaml`, `script.daylight`,
2026-12-21) is the way back from a scene without turning lights off and on:
it stops every saved scene, clears "Late night lights are set", and lets
daylight following have every downstairs light again, repainting the ones
that are on over two seconds. It turns nothing on. In Night mode what
daylight following gives is the amber nightlight. In Apple Home; voice names
"Daylight", "normal lights", "regular lights". Run on the hub on 2026-12-21
over a running Solstice and a held warm white in the hallway: the scene
stopped, every hold was let go and all 28 bulbs it covers read daylight
white, though a few kitchen and chandelier bulbs kept their scene colour for
up to two minutes. It now paints twice, five seconds apart. The cabinet cans
did not follow: the hub had not been restarted since they were added to
daylight following.

Scenes cover lights they do not name (2026-12-21). The cabinet and hallway
cans, added that day, stayed bright daylight white under Sunset: scene files
named fixtures one by one, and an unnamed one was silently left alone. Now a
light in the shared rooms that no layer names copies the nearest painted bulb
(the cabinet and hallway cans go with the kitchen cans), and a test fails if a saved scene
misses a light. The hallway is kept off at its wall switch, so a light that
was already off no longer ends a scene; only one turned off after it started
does.

Scenes are set room by room (2026-12-21). Apple Home has one selector per room
(Living Room, Kitchen, Chandelier, Entryway, Hallway) and Downstairs Scene,
each opening to a list of toggles like House Mode, and `light.downstairs_lights`
for all of them as one light. A light keeps its scene until it is changed:
turning one off no longer ends the scene, dimming goes on with it, and the
three hour limit is gone. This replaces what is said above about how scenes
end and about scenes stopping each other. How it behaves is in
`docs/light-scenes.md`; the design is in
`docs/superpowers/specs/2026-12-21-room-scenes-design.md`. The engine is tested
in a real Home Assistant with made-up bulbs. On the real lights it was only
tried on the cabinet cans.

Warm White (`light_scenes/warm_white.yaml`, 2026-12-21) is the fifth scene:
every light at 40% in a white warmer than the bulbs' own 2200 K. It does not
move. Voice names "Warm white", "warm lights", "cozy lights".

The late night lights (`late_night.yaml`) are still written by hand: they have
a start time and a morning turn-off of their own.

## Goodnight (2026-12-20)

`homeassistant/packages/goodnight.yaml`: "Goodnight" (`script.goodnight`) turns
off every downstairs light at once, the entryway included, and turns nothing
on. By voice: "good night", "we're going to bed", "it's bedtime", "time for
bed", "lights out". By hand it is a script in Apple Home. The Christmas trees
go off with it, without the grinchy jingle: the jingle is skipped while the
script is running.

The first version kept the entryway light on for a minute as a path to the
stairs. It ran once by voice on 2026-12-20 and the light coming on at bedtime
was unwanted, so that was removed. The tree part has not run on the hub yet.

## Outdoor lights

`homeassistant/packages/outdoor.yaml`: `light.outdoor_string_lights` turns on at
sunset (not if the house is already in Night or Away) and off when the house mode
becomes Night, with sunrise as a backstop. It comes on at its last brightness and
colour. Manual changes are left alone until the next sunset or Night.

## Living room radar (MTR-1)

Added 2026-12-18 from the hub's discovery. The device is named "Living Room
Radar", in `living_room`. Every entity was renamed to drop the serial fragment
from its ID: the four the lighting package reads are listed above; the rest are
`*.living_room_radar_*` (CO2 calibration, pressure, UV, per-target X/Y,
per-zone counts, zone corners, status LED).

- **The living room lights do not follow presence yet.**
  `input_boolean.living_room_presence_lights` is off (owner's call,
  2026-12-19) until the radar is mounted. Daylight following still runs.
  Turn the helper on to start presence lighting there.
- **Placement is temporary.** It sits on the kitchen counter facing the living
  room until cables are run; it will be mounted higher later. Until then the
  light level reads at counter height and may not match the room, and the
  field of view is lower than it will be. Don't tune `presence_dark_below` or
  draw zones against this position.
- **Zones are off** (`select.living_room_radar_zone_type` is Disabled), so
  `binary_sensor.living_room_presence` is on for anyone in the radar's view.
  Once it is mounted, set zone type to Detection and draw zones that stop at
  the kitchen boundary (build plan, task 7 step 2). In Detection mode the
  radar ignores targets outside the zones, so presence and target count then
  mean "someone in a living room zone" with no template needed.
- **LD2450 Bluetooth is off.** It only serves the manufacturer's phone app,
  which uses a default password.
- Hold-off (`number.living_room_radar_timeout`) is the stock 5 s. The lighting
  package adds its own 2 minutes before turning lights off.
- **Firmware is ours**, built from `esphome/living_room_radar.yaml`: Apollo's
  published config pinned to the 26.3.2.1 commit, with an API encryption key
  (`living_room_radar_api_key` in `secrets.yaml`), the shared OTA password, a
  password on the fallback hotspot, and Apollo's unauthenticated web page
  removed. Hostname `living-room-radar`. Flash from this Mac like the Dial:
  `esphome run esphome/living_room_radar.yaml --device living-room-radar.local --no-logs`.
- Detection checked: a person walking and jumping about 8 ft in front of it
  turned presence on within a second and was tracked throughout, with one
  5-second loss of the target.

## Helpers

- `input_number.speaker_max_volume`: the ceiling the volume knob will not raise
  past. Set to 65.
- `input_number.voice_volume_quiet` and `input_number.voice_volume_normal`:
  the voice assistant's volume in quiet hours and in the daytime. Set to 50
  and 85. See "Voice assistant volume" below.

## Voice aliases

Extra names the voice assistant understands ("the trees" for Christmas Trees)
are kept in `homeassistant/aliases.yaml`: entities (scenes and scripts
included), areas and floors. Every deploy run makes the hub's registries match
it with `homeassistant/aliases.py` (`script.config_aliases`); a name the hub
does not have, or a failed update, raises a notification. Taking an item out
of the file clears what the file gave it; aliases set by hand on items never
in the file are left alone. The area and floor aliases already set by hand
(patio, main floor, and so on) were moved into the file on 2026-12-19.

Since 2026-12-19 the file also names every room, the floors, the patio string
lights and the room ceiling lights. The ceiling lights are not paired yet, so
they are under `not_yet` in the file: the sync reports them as WAITING and
names them on the first deploy after they appear. The tree aliases are on
`switch.christmas_trees_show`, the switch voice is meant to use.

The living room radar's status light (`light.living_room_radar_rgb_light`) is
hidden from the voice assistant (set on the hub 2026-12-19), so "the living
room lights" does not switch it. It has no aliases.

"Turn the lights on" or "off" with no room named is handled by
`homeassistant/packages/lighting.yaml` ("Lighting: voice, the lights with no
room named"). Heard by the kitchen satellite it means the living room, kitchen
and downstairs bathroom lights, not the office. Heard in another room it means
that room. From the phone app it asks for a room.

On the hub the script signs in as the long-lived access token named
"Voice aliases" in the owner's profile. It signs a five-minute access token from
that token's key in the hub's auth storage, so the token itself is never stored
anywhere. Deleting that token stops the sync; the deploy then notifies.

Checked 2026-12-19 with typed Assist commands: "turn off the trees", "turn off
the tree lights" and "are the trees on" all found the trees.

## Add-ons

- ESPHome Device Builder 2026.12.1
- Music Assistant 2.11.0

## Safety net

- Backups: automatic daily backups are on (confirmed 2026-12-18: one backup that
  day, the next one scheduled, and the hub no longer flags a missing backup).
- Commit check: `scripts/check-secrets.sh` runs before every commit on the
  owner's computer and in CI on every pull request.
- CI: the `checks` workflow must pass before a pull request can merge. It runs
  the commit check, the script tests, a YAML parse, and Home Assistant's own
  configuration check on the packages (in the official image, at the hub's
  version, failing on warnings as well as errors).

## Deploy path (live since 2026-12-18)

The hub keeps a copy of this repo at `/config/repo` and loads
`homeassistant/packages` straight from it. `configuration.yaml` holds only the
packages line and the one-off `config_bootstrap` clone command; everything else
is in this repo.

- `sensor.config_commit` shows the commit the hub is running.
- `input_button.deploy_config` deploys on demand; the hub also checks every
  15 minutes.
- A change that fails the configuration check, or fails to reload, is rolled
  back to the last version that worked, and a notification is sent.
- `shell_command.config_branch` with `name: some-branch` makes the hub follow
  that branch, to try a change before merging; `name: main` goes back.
  `sensor.config_branch` shows which branch is being followed.
- The hub's own check does not catch a wrong option inside one integration's
  section. CI's configuration check does, before the change can merge.

- The reload is run by the "Reload config for a deploy" automation, not by the
  deploy script. On 2026-12-19 a deploy that changed the deploy script
  cancelled its own reload half-way: reloading scripts stops a changed script,
  and that stopped the reload the script had started. Scripts were left half
  loaded and the HomeKit Bridge stuck "unloading" until Home Assistant was
  restarted; every later reload then failed, so the change was rolled back.
  A change to that one automation should go live with a restart
  (`shell_command.config_pull`, then restart), not a reload.

Tested on the hub 2026-12-18: a merged change went live from the button press
(commit sensor and automation description both updated). A deliberately
broken test branch failed the check, was rolled back with automations still
running, raised the notification, and was not fetched again.

Set on the hub the same day: mode times Morning 06:00 (or sunrise, whichever
is first), Day 09:00, Night 22:00;
dark threshold 60 lx; Adaptive Lighting installed from the store; the volume
ceiling helper now comes from the audio package (65).

## Community integrations

Integrations that are not in Home Assistant itself are pinned in
`homeassistant/custom_components.txt` (domain, tag, archive URL, sha256) and
installed into `/config/custom_components` by
`homeassistant/custom_components.sh`. Every deploy run checks them; a download
that does not match its hash changes nothing. New code needs a restart, which a
notification asks for. There is no HACS on the hub. To upgrade one, read the new
release's code, then change its line in a pull request.

- `birdbuddy` (jhansche/ha-birdbuddy v0.1.0): the bird feeder, signed in with a
  password account that is a member of the feeder (the family accounts use Google
  sign-in, which the integration cannot use). Members cannot see firmware
  updates, off-grid or the power profile.

## Now playing

`sensor.now_playing` (from `homeassistant/packages/now_playing.yaml`) is live:
the title, with `source`, `artist`, `album`, `artwork_url` and `playing`
attributes. Checked on the real speakers for off, Turntable, Streaming and TV.
The volume knob reads this sensor (firmware flashed 2026-12-18). The Apple TV
is set up as `media_player.apple_tv`; its rule is not yet checked with
something playing.

House mode is set from the clock and sun when Home Assistant starts, so a
restart does not leave it stale (checked by restarting with the wrong mode).

Away comes from presence: both people (each from their iPhone's Home Assistant
app) out of the home zone for 10 minutes sets Away; either one coming back sets
the clock's mode again. The second account and phone were set up 2026-12-18.

## Home Assistant Cloud

The owner has the paid Home Assistant Cloud (Home Assistant Link) subscription,
and the hub is signed in and connected. Remote control (reaching the hub from
the app away from home) was off as of 2026-12-18. It is one toggle under
Settings → Home Assistant Cloud → Remote control, so set no other remote access
up (no Tailscale, no port forwarding).

## MCP (set up 2026-12-18)

- The hub's own MCP server is on (`/api/mcp`, same sign-in as the rest of the
  API). It offers the hub's control and configuration tools.
- The hub is connected to the MCP servers of two add-ons, Music Assistant and
  ESPHome Device Builder, and passes their tools through its own server.
- Nothing uses these yet: the hub has no language-model voice agent, and no
  Claude app is pointed at the server.

The Apple TV rule in `sensor.now_playing` was checked the same day with a
live programme playing: title and channel shown, source "Apple TV". Live TV
gives no artwork.

## Doorbell

The Nest doorbell is linked through the Google Nest integration (2026-12-19),
with a Google Cloud project and a freshly created Device Access project. It is
in `front_door`: `camera.front_door_doorbell` (live view),
`event.front_door_doorbell_chime` (button, event `ring`) and
`event.front_door_doorbell_motion` (motion, person, sound). Button presses and
person events both arrive: the fresh Device Access project avoided the
Google-side fault with presses.

A press says "Someone is at the door" (`homeassistant/packages/doorbell.yaml`):

| KEF is | Said on | Afterwards |
|---|---|---|
| Off, unreachable, or playing from a phone, Bluetooth or USB | Kitchen voice satellite | KEF untouched |
| TV or record player | Kitchen voice satellite and KEF | Same input, same volume |
| Music Assistant playing, paused or idle on Wi-Fi | Kitchen voice satellite and KEF | Music Assistant carries on |

Nothing is said while the house mode is Night, or between the Night and
Morning start times whatever the mode. `tests/hub-doorbell.py` checks the
routing on the hub without making a sound.

### Doorbell on the Apple TV

The doorbell is also a HomeKit video doorbell, "Front Door"
(`homeassistant/packages/apple_home.yaml`, second entry, port 21064), so that
a press shows the live view on an Apple TV that is on. It is paired in the Home
app separately from the bridge.

The Nest streams only WebRTC, which HomeKit Bridge cannot take. The go2rtc app
(1.11.0, from `https://github.com/AlexxIT/hassio-addons`, installed 2026-12-25)
turns it into RTSP on `127.0.0.1:8554`, which only the hub can reach. The video
is passed through, not encoded again. Measured on 2026-12-25: first video after
2.9 s, 512x512 for about 3 s and then 1440x1440, go2rtc under 2% CPU.

go2rtc's settings are on the hub in `/config/go2rtc.yaml`, not in this repo.
Its page (port 1984) has a password. go2rtc's `hass:` source does not work: it
uses a camera command Home Assistant has removed. The stream uses its `nest:`
source instead, through an `echo:` command that reads the Nest credentials from
the hub's own `.storage` files when a stream starts, so there is no second copy
of them. If the video stops after a Home Assistant update, look there first.

## Voice assistant volume

The kitchen voice assistant's volume follows the house mode
(`homeassistant/packages/audio.yaml`): the quiet level in Morning and Night,
the daytime level in Day and Evening. It is set only when the mode moves
between those two groups, so a volume set on the device holds until then
(Day into Evening changes nothing). Away and Movie change nothing; coming
back from them sets the level of the mode the house comes back to. If the
voice assistant is unreachable at a change, it is set when it comes back.

The volume covers everything it says: replies, timer alarms, the doorbell
and laundry announcements.

`tests/hub-voice-volume.py` checks on the hub which level each mode change
gives, without changing a volume.

## Waiting on the owner

- Apple TV pairing (needs the PIN shown on the TV).
- Hatch sign-in.
- A separate, non-owner hub account for the agent, replacing the admin token.
- Confirm the backup encryption key is saved somewhere outside the house.

## CAST PRO-1 setup (when it arrives)

So the turntable starts the music by itself. Steps from Apollo's
[Analog In (Line In) page](https://wiki.apolloautomation.com/products/castpro1/additional-info/analog-in/).

1. Adopt it in ESPHome and update the firmware to 26.12.5.4 or newer (needed for
   auto-start).
2. In Music Assistant, add it once with "Connect unpaired with audio input". The
   input then shows up as "Sendspin Source".
3. Turn on "Line In Signal Detection" on the device page, under Configuration.
   It is off by default.
4. In the CAST PRO-1's Music Assistant player settings, set "Automatically play
   line-in on" to the KEF.
5. Tune "Line In Signal Threshold" (default -50 dBFS) against "Line In Level".
   Both are under "+N entities not shown". Check that a quiet lead-in groove
   starts it and that surface noise alone does not.
6. With the KEF in standby, drop a needle. Check that the KEF wakes and plays,
   that track gaps do not stop it, and that it stops about a minute after the
   side ends.
7. Leave "Line In Streaming" on Compressed unless it sounds poor. Changing it
   restarts the device.
8. Record the entity IDs here and fix the Dial: it currently decides "turntable"
   from the WiiM's `Line In` source.

## Not integrating

- Nanit: no integration that offers more than a re-streamed camera feed.
