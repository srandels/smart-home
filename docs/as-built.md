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

The WiiM reports the turntable input as source `Line In`. It is left on that
input, so nothing switches the KEF on or to optical when a record starts. That
is done by hand until the CAST PRO-1 is set up.

Spotify is linked as a Music Assistant provider. A search from the hub returns
Spotify results. Playback through Music Assistant not yet checked.

## Helpers

- `input_number.speaker_max_volume`: the ceiling the volume knob will not raise
  past. Set to 65.

## Add-ons

- ESPHome Device Builder 2026.12.1
- Music Assistant 2.11.0

## Safety net

- Backups: automatic daily backups are on (confirmed 2026-12-18: one backup that
  day, the next one scheduled, and the hub no longer flags a missing backup).
- Commit check: `scripts/check-secrets.sh` runs before every commit on the
  owner's computer and in CI on every pull request.
- CI: the `checks` workflow must pass before a pull request can merge.

## Deploy path (built, not yet switched on)

`homeassistant/packages/deploy.yaml` and `homeassistant/deploy.sh` are in the
repo and tested off the hub. Nothing on the hub uses them until the one-time
setup below is done.

One-time setup on the hub (owner):

1. Install the "File editor" add-on (Settings, Add-ons).
2. Add this to `configuration.yaml`, then restart Home Assistant:

   ```yaml
   homeassistant:
     packages: !include_dir_named repo/homeassistant/packages

   shell_command:
     config_bootstrap: git clone --branch main https://github.com/srandels/smart-home.git /config/repo
   ```

After that the agent runs `shell_command.config_bootstrap` once, installs
Adaptive Lighting from the store (the lighting package needs it), removes the
hand-made volume ceiling helper so the package's one takes over, restarts, and
runs the two deploy tests from the build plan.

Once live: `sensor.config_commit` shows the commit the hub is running,
`input_button.deploy_config` deploys on demand, and the hub also checks every
15 minutes. A change that fails the configuration check, or fails to reload, is
rolled back to the last version that worked. Home Assistant's check does not
catch a wrong option inside one integration's section, so CI and review are
the guard for those.

## Waiting on the owner

- Apple TV pairing (needs the PIN shown on the TV).
- Hatch sign-in.
- Google Nest linking for the doorbell (Google Cloud and Device Access setup).
- Deploy path: the one-time `configuration.yaml` edit above.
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
