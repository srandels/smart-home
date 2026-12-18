# As built

What is actually set up on the hub. Updated as things change. Dated 2026-12-18.

## Hub

- Home Assistant Green on Home Assistant OS 18.4, core 2026.12.2.
- The web interface is on port 80, not 8123.
- Signed in to Home Assistant Link.
- No backups configured yet.

## Radios

- Connect ZBT-2 runs Zigbee firmware with a new network formed (ZHA). Nothing
  paired yet.

## Floors and rooms

| Floor | Area IDs |
|---|---|
| Downstairs | `living_room`, `kitchen`, `office`, `downstairs_bathroom` |
| Upstairs | `bedroom` (primary bedroom), `primary_bathroom`, `primary_closet`, `upstairs_bathroom`, `toddler_room`, `infant_room` |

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
| HP printer | IPP (built in) | Status and ink levels only |
| Hatch sound machine | Hatch 2.0.6 (store) | Installed, waiting for the owner to sign in |

Checked on the KEF: volume set and read-back within a second, mute state and
track title, artist and album are all reported while streaming. Not yet checked
on the TV input.

The WiiM reports the turntable input as source `Line In`.

Spotify is linked as a Music Assistant provider. A search from the hub returns
Spotify results. Playback through Music Assistant not yet checked.

## Helpers

- `input_number.speaker_max_volume`: the ceiling the volume knob will not raise
  past. Set to 65.

## Add-ons

- ESPHome Device Builder 2026.12.1
- Music Assistant 2.11.0

## Waiting on the owner

- Apple TV pairing (needs the PIN shown on the TV).
- Hatch sign-in.
- Google Nest linking for the doorbell (Google Cloud and Device Access setup).
- Backups.

## Not integrating

- Nanit: no integration that offers more than a re-streamed camera feed.
