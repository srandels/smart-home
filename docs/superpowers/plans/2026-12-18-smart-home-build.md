# Smart Home Build Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Take the house from "hub set up, knob working" to lights that follow daylight and presence, a toddler's room nightlight, one now-playing record, and a weekly review that proposes improvements.

**Architecture:** Behaviour lives in YAML packages in this public repo, one per feature. The hub pulls the repo, validates, and reloads only if validation passes; merging a pull request is the owner's approval. Sensors and the knob run ESPHome. Devices are renamed on the hub to the entity IDs the packages expect, so the repo never contains serials.

**Tech Stack:** Home Assistant OS on a Green, ZHA on a Connect ZBT-2, ESPHome, Adaptive Lighting (hub store), Music Assistant, HomeKit Bridge, Home Assistant Link.

**Spec:** [docs/superpowers/specs/2026-12-17-smart-home-design.md](../specs/2026-12-17-smart-home-design.md). Current hub state: [docs/as-built.md](../../as-built.md).

## Global Constraints

- Public repo: no secrets, street address, coordinates, residents' names, network details, device serials (including serial fragments in entity IDs), or usage and presence history. Children are "the toddler" and "the infant".
- An automation written by an agent goes live only through a merged pull request. Since 2026-12-18 the owner lets the agent merge its own pull requests, with auto-merge once checks pass; the owner can still close or revert any of them.
- Renting: everything plugs in or screws in. No switch or wiring changes.
- Either adult must be able to do every everyday thing from Apple Home or Siri.
- Lights must keep working with the internet down. Nothing in lighting or presence may depend on a cloud service.
- A manual change to a light wins until the room next empties or the house mode changes.
- Bedrooms never turn on automatically at night. The toddler's room gets only the red nightlight.
- Nothing that can hear the room sends audio or fingerprints to the cloud.
- The Green has 4 GB and no GPU: heavy analysis runs off the box.
- Account sign-ins, payments and accepting terms are the owner's steps, never the agent's.
- After every task, update `docs/as-built.md` in the same pull request or commit.

## Review Focus

Conditions the spec implies that are most likely to bite, each pinned to a task below.

1. **A wall switch is turned off and on.** Expected: the bulbs come back at a usable warm white and rejoin their room. Task 4, step 4.
2. **Someone sits still on the couch for an hour.** Expected: lights never go off on them. Task 7, step 5.
3. **More than three people plus the dog downstairs.** Expected: no occupied area goes dark. Task 7, step 6.
4. **A bad commit reaches the hub.** Expected: validation fails, the hub keeps running the previous config, and the owner is told. Task 2, step 5.
5. **The internet is down in the evening.** Expected: presence and daylight following carry on; only voice and remote access stop. Task 6, step 5.

## What is already done

Hub setup, Zigbee network, floors and rooms, speakers, printer, voice satellite, Music Assistant with Spotify, and the volume knob (Phase 0b). See the as-built record. Open pull requests: now-playing screen on the knob (#2), lighting and house mode (#3).

## File map

| File | Responsibility |
|---|---|
| `homeassistant/packages/deploy.yaml` | Pulling this repo onto the hub, validating, reloading, rolling back |
| `homeassistant/packages/modes.yaml` | House mode (PR #3) |
| `homeassistant/packages/lighting.yaml` | Daylight following, night profile, presence lights (PR #3) |
| `homeassistant/packages/presence.yaml` | Home and away from phones; combining sensors per room |
| `homeassistant/packages/toddler_room.yaml` | Out-of-bed nightlight, sleep window, games |
| `homeassistant/packages/now_playing.yaml` | One now-playing record for KEF, WiiM, Apple TV, turntable |
| `homeassistant/packages/media.yaml` | Movie scene, album-art accents |
| `homeassistant/packages/starters.yaml` | Doorbell announcement, outdoor lights at sunset, Goodnight |
| `homeassistant/packages/air_plants.yaml` | CO2 and plant-watering notifications |
| `esphome/living_room_radar.yaml`, `toddler_room_radar.yaml`, `kitchen_presence.yaml`, `office_presence.yaml`, `plant.yaml` | Sensor firmware |
| `scripts/check-secrets.sh`, `.githooks/pre-commit` | Blocks secret patterns before a commit |
| `learning/` | Weekly review job and prompts |

---

### Task 1: Safety net (owner and agent, no hardware needed)

**Files:** Create `scripts/check-secrets.sh`, `.githooks/pre-commit`. Modify `README.md`, `docs/as-built.md`.

- [x] **Step 1 (owner):** In Settings → System → Backups, turn on automatic daily backups to Home Assistant Link storage and save the encryption key somewhere outside the house.
- [x] **Step 2:** Verify: `backup/info` over the websocket lists a backup dated today and the `no_current_backup` issue is gone.
- [x] **Step 3:** Write `scripts/check-secrets.sh`: exits non-zero if staged changes contain a long-lived token shape (`eyJ` followed by 100+ base64 characters), a private IPv4 address, a 32-byte base64 key outside `secrets.example.yaml`, or a filename `secrets.yaml` or `.env`. `.githooks/pre-commit` calls it; `git config core.hooksPath .githooks`.
- [x] **Step 4:** Test: stage a scratch file containing a private network address and confirm the commit is refused; unstage it and confirm a clean commit passes.
- [ ] **Step 5 (owner):** Create a second hub user for the agent that is not an owner account, issue its token, replace `HA_TOKEN` in `.env`, and delete the original admin token. Verify: the old token returns 401.
- [x] **Step 6:** Commit.

### Task 2: Deploy path from this repo to the hub

**Files:** Create `homeassistant/packages/deploy.yaml`. One-time edit of the hub's `configuration.yaml`.

**Decision:** the hub clones this public repo to `/config/repo` and loads packages straight from it. No add-on does the pulling; a `shell_command` and one automation do.

**Interfaces — Produces:** `script.deploy_config` (pull, validate, reload or roll back); `sensor.config_commit` (short commit hash now live); packages directory `/config/repo/homeassistant/packages`.

- [x] **Step 1 (owner, once):** Install the "File editor" add-on. In `configuration.yaml` add `homeassistant: packages: !include_dir_named repo/homeassistant/packages`. This is the only hand edit on the hub.
- [x] **Step 2:** `deploy.yaml` defines `shell_command.config_pull` (`git clone` on first run, otherwise `git -C /config/repo pull --ff-only`), `shell_command.config_rollback` (`git -C /config/repo reset --hard ORIG_HEAD`), a `command_line` sensor `sensor.config_commit`, and `script.deploy_config`: pull → `homeassistant.check_config` → if a `homeassistant.check_config` persistent notification appeared, roll back and notify the owner's phone; otherwise `homeassistant.reload_all`.
- [x] **Step 3:** An automation runs `script.deploy_config` every 15 minutes and from a dashboard button. A change to an `adaptive_lighting:` section needs a restart, which the script announces rather than performs.
Changes made while building (2026-12-18): the pull and rollback logic lives in `homeassistant/deploy.sh` so it can be tested off the hub; rollback returns to the last confirmed commit rather than `ORIG_HEAD`, which goes stale when a pull finds nothing; a pull stays pending until the reload succeeds and is confirmed, so an interrupted run is checked again; a failed reload is rolled back as well as a failed check; pull uses a hard reset so rewritten history or a stray edit on the hub cannot block it; a rejected commit is remembered and not pulled again; the check result is read from `input_boolean.config_check_passed`, because `homeassistant.check_config` raises an error on a bad config; the first clone is a `config_bootstrap` shell command in `configuration.yaml`, since the package cannot load before the repo exists. CI (`checks`) was added with Task 1 and is required on `main`. Known limit: `homeassistant.check_config` only warns about a wrong option inside one integration's section, so those are not rolled back automatically; CI now runs Home Assistant's own config check on every pull request (`scripts/ha-check-config.sh`), which fails on those warnings before merge.

- [x] **Step 4:** Test the happy path: merge a pull request that changes an automation's description, press the button, confirm `sensor.config_commit` matches `git rev-parse --short origin/main` and the description changed on the hub.
- [x] **Step 5 (Review Focus 4):** Test the failure path: on a throwaway branch pulled manually into `/config/repo`, break a package's YAML, run the script, confirm the hub still runs the previous automations, `sensor.config_commit` shows the previous hash, and a notification arrived.
- [x] **Step 6:** Commit. Remove `homeassistant/packages/audio.yaml`'s duplicate helper from the hub UI so the package version owns it; re-set the ceiling to 65.

Done 2026-12-18. Step 5 ran on a throwaway branch through `shell_command.config_branch` rather than a manual pull. Adaptive Lighting was installed at the same time, because the lighting package was already merged and needs it.

### Task 3: Apple Home and phones (Phase 0 remainder)

**Files:** Create `homeassistant/packages/presence.yaml` (home and away only for now).

**Interfaces — Produces:** `person.adult_1`, `person.adult_2` (display names are real on the hub, IDs neutral); `binary_sensor.anyone_home`.

- [ ] **Step 1 (owner):** Create the partner's hub account. Install the Home Assistant app on both phones with location allowed.
- [ ] **Step 2 (owner):** Add HomeKit Bridge and scan its code in Apple Home. Agent sets the bridge's filter to lights, scenes, the house-mode selector and smart plugs.
- [ ] **Step 3:** `presence.yaml`: `binary_sensor.anyone_home` is on when either person is home. Entering Away (off for 10 minutes) sets `input_select.house_mode` to Away and turns every light off once; the first arrival restores the mode the clock would have set.
- [ ] **Step 4:** Test: with developer tools, set both persons `not_home` and confirm mode becomes Away after the delay; set one `home` and confirm the mode matches the time of day.
- [ ] **Step 5 (owner):** Apple TV pairing (PIN on the TV), Hatch sign-in, Google Nest linking. Agent then places each device in its room and renames entities to neutral IDs.
- [ ] **Step 6:** Pull request, as-built update.

### Task 4: Bulb check (Phase 1, when the bulbs arrive)

- [ ] **Step 1 (owner):** Screw one bulb into a living room fixture. Agent opens pairing for 60 seconds (`zha.permit`).
- [ ] **Step 2:** Verify it joined: a `light.*` entity with `color_temp` and `xy` or `hs` colour modes. Record its supported colour temperature range in the as-built record.
- [ ] **Step 3:** Run the judging sequence with the owner in the room: 100% at 5000 K, 100% at 2700 K, 5% at the warmest setting, saturated red, a 45-second fade. Owner judges brightness (650 lm against the old bulb), flicker at 5%, and colour.
- [ ] **Step 4 (Review Focus 1):** Set the bulb's start-up behaviour to on, 2700 K, 80%. Flip the wall switch off and on; confirm it returns at that setting and is controllable within 30 seconds.
- [ ] **Step 5:** Decision recorded in `docs/inventory.md`: keep the 20, or return and fall back to WiZ. If 5% at the bulb's warmest white is not warm enough, change `sleep_rgb_or_color_temp` in `lighting.yaml` to `rgb_color`.

### Task 5: First-floor bulbs and groups (Phase 2a)

**Interfaces — Produces:** `light.living_room_ceiling`, `light.kitchen_ceiling`, `light.office_ceiling`, `light.downstairs_bathroom` (Zigbee groups created in ZHA, not Home Assistant light groups).

- [ ] **Step 1 (owner):** Count BR30 fixtures per first-floor room (open question 2) and fit bulbs one room at a time. Pair nearest-to-hub rooms first so the mesh grows outward.
- [ ] **Step 2:** Agent names each bulb `light.<room>_ceiling_<n>`, assigns its area, sets start-up behaviour as in Task 4, and creates one ZHA group per room with the IDs above.
- [ ] **Step 3:** Test per room: one `light.turn_on` to the group changes every bulb at the same instant; no bulb is unavailable; the ZHA map shows no bulb with link quality below 60.
- [ ] **Step 4:** Spare Hue bulbs: pair to ZHA for the downstairs bathroom and the living room lamps (`light.living_room_accent`).
- [ ] **Step 5:** As-built update.

### Task 6: Daylight following live (Phase 2b)

**Files:** `homeassistant/packages/modes.yaml`, `lighting.yaml` (PR #3).

- [ ] **Step 1:** Install Adaptive Lighting from the hub store; restart.
- [ ] **Step 2:** PR #3 is merged; deploy it. Set the three mode times and `input_number.presence_dark_below` (start at 60 lx). Restart once for the `adaptive_lighting:` section.
- [ ] **Step 3:** Test: four `switch.adaptive_lighting_<room>` entities exist. With a room on, `adaptive_lighting.apply` moves it to the expected colour temperature for the sun's position.
- [ ] **Step 4:** Test manual-wins: set the living room to 30% from Apple Home; over the next 5 minutes it does not drift back. Turn it off and on; it returns to the daylight setting.
- [ ] **Step 5 (Review Focus 5):** Unplug the router's fibre connection for 10 minutes in the evening. Confirm a mode change and a light adaptation still happen.
- [ ] **Step 6:** Test Night: set house mode to Night, turn a room on, confirm 5% warm. Record tuned values in the package via pull request.

### Task 7: Presence downstairs (Phase 3, when the Apollo order arrives)

**Files:** Create `esphome/living_room_radar.yaml`, `kitchen_presence.yaml`, `office_presence.yaml`. Modify `lighting.yaml` only if tuning requires.

**Interfaces — Produces:** `binary_sensor.living_room_presence`, `sensor.living_room_target_count`, `sensor.living_room_illuminance`, `binary_sensor.kitchen_presence`, `binary_sensor.office_presence`, `binary_sensor.downstairs_bathroom_motion`.

- [ ] **Step 1:** Adopt each Apollo device in ESPHome from Apollo's published config, commit it with secrets by reference only, and rename entities to the IDs above. The living room presence sensor is a template: on when any zone is occupied.
- [ ] **Step 2 (owner):** Mount the living room MTR-1 and send a floor sketch. Agent draws zones (couch, floor, entry) that stop at the kitchen boundary.
- [ ] **Step 3:** Pair the Third Reality motion sensor for the downstairs bathroom.
- [ ] **Step 4:** Test on: walk into each dark room; lights are on within 1 second. With lights already on and adjusted, re-entering does not change them.
- [ ] **Step 5 (Review Focus 2):** One person sits still on the couch for 20 minutes. Presence stays on throughout. If it drops, raise the radar's still-target sensitivity before touching the 2-minute delay.
- [ ] **Step 6 (Review Focus 3):** With three or more people downstairs, confirm from history that neither room turned off while `sensor.living_room_target_count` was 3.
- [ ] **Step 7:** Test off: leave each room; fade starts at 2 minutes (bathroom 8) and takes 8 seconds.
- [ ] **Step 8:** Pull request with any tuning, as-built update.

### Task 8: Toddler's room (Phase 3b)

**Files:** Create `esphome/toddler_room_radar.yaml`, `homeassistant/packages/toddler_room.yaml`.

**Needs from the owner first:** sleep window times and whether the alert makes a sound (open question 1).

**Interfaces — Produces:** `binary_sensor.toddler_room_floor_occupied`, `input_datetime.toddler_sleep_start` / `_end`, `binary_sensor.toddler_sleep_window`, `light.toddler_room`, `script.toddler_game_red_light_green_light`, `script.toddler_game_floor_is_lava`, `script.toddler_game_stop`.

- [ ] **Step 1:** Adopt the second MTR-1, turn its status LED off, draw a bed zone and floor zones after mounting. Pair a colour bulb as `light.toddler_room`.
- [ ] **Step 2:** Out of bed: during the sleep window, `floor_occupied` turning on (for 3 seconds, to ignore flicker) sets the light to red at 3% and notifies both phones. The light goes off 10 minutes after the floor clears. Nothing else may turn this light on during the window.
- [ ] **Step 3:** Test with an adult walking the floor zones inside a temporary sleep window: red light within 4 seconds, one notification per event, none while lying in the bed zone.
- [ ] **Step 4:** Games: both scripts refuse to start inside the sleep window and stop themselves after 10 minutes. Red light, green light alternates colour on random 3 to 8 second intervals and flashes when a moving target is seen during red. The floor is lava pulses orange when a floor zone is entered.
- [ ] **Step 5:** Expose the two game scripts and stop to Apple Home. Test: start from Apple Home, play a round, confirm the start is refused in the sleep window.
- [ ] **Step 6:** CO2 above 1200 ppm for 30 minutes notifies the adults. Pull request. The pull request text describes the logic only, never observed sleep times.

### Task 9: Walk-in closet

- [ ] **Step 1:** Pair a motion sensor as `binary_sensor.primary_closet_motion` and a smart bulb as `light.primary_closet`.
- [ ] **Step 2:** Add the closet to `lighting.yaml`: on with motion at any hour (at the night profile in Night mode), off 5 minutes after the last movement. It is a closet, not a bedroom, so the no-automatic-bedroom-lights rule does not apply; confirm that reading with the owner in the pull request.
- [ ] **Step 3:** Test on, off and the Night level. Pull request.

### Task 10: Now playing (Phase 4a)

**Files:** Create `homeassistant/packages/now_playing.yaml`. Modify `esphome/dial.yaml`.

**Interfaces — Produces:** `sensor.now_playing` with state `title` and attributes `artist`, `album`, `source` (one of `Streaming`, `WiiM`, `Apple TV`, `Turntable`, `TV`), `artwork_url`, `playing` (bool).

- [x] **Step 1:** Template sensor choosing in order: KEF on optical with WiiM on `Line In` → Turntable ("Vinyl" until Task 12 names the record); KEF on optical → WiiM's track; KEF on tv → Apple TV's track if it reports one, else TV; otherwise the KEF's own track.
- [ ] **Step 2:** Test each row by switching sources and comparing the sensor with what is audibly playing.
- [ ] **Step 3:** Change the Dial to read `sensor.now_playing` instead of working the source out itself; delete that logic from `dial.yaml`. Flash and confirm the screen matches the sensor.
- [ ] **Step 4 (owner):** Choose the room display: LED pixel matrix or small screen (open question 4). It gets its own plan.

Progress 2026-12-18: step 1 is live. It is a trigger-based template sensor, because a state-based one with variables did not update when a player changed. Step 2 is partly done: off, Turntable, Streaming (idle) and TV were checked by switching the real speakers; a real track through the streamer or over Wi-Fi, and the Apple TV rule, are not checked yet. Step 3 is flashed and merged (pull request #12): the Dial's log shows it reading `sensor.now_playing` with no errors. The Apple TV is now set up in Home Assistant as `media_player.apple_tv`; its rule was checked with a live programme playing.

### Task 11: Turntable over the network (when the CAST PRO-1 arrives)

- [ ] **Step 1:** Adopt the CAST PRO-1; connect preamp line-out to its line-in with the RCA-to-3.5 mm cable. Confirm it appears in Music Assistant as a source.
- [ ] **Step 2:** Listening test with the owner: record to KEF through Music Assistant. Judge delay after needle drop, dropouts over one full side, and sound against the optical chain.
- [ ] **Step 3:** Check whether its firmware can report input signal level. Record the answer; it decides whether Task 12's track following needs a separate board.
- [ ] **Step 4:** Decision in `docs/inventory.md`: move the turntable and keep this path, or stay on WiiM and optical. Update `sensor.now_playing`'s Turntable rule to match.

### Task 12: Record tags (Phase 4b)

**Files:** Modify `now_playing.yaml`. Create `homeassistant/packages/records.yaml`.

- [ ] **Step 1 (owner):** Buy NTAG213 stickers; put one per side on a few sleeves.
- [ ] **Step 2:** A tag scan on the Dial looks the tag up in a local JSON store (`/config/records.json`, not in this repo). A known tag sets album, artist, side and artwork on `sensor.now_playing`. An unknown tag sends a phone notification asking for the album; the answer is searched in MusicBrainz and saved.
- [ ] **Step 3:** Test: tag an album, tap it, confirm the Dial shows the album within 2 seconds; tap an unknown tag and complete the naming flow.
- [ ] **Step 4:** The record is cleared when the WiiM leaves `Line In` or the speaker turns off.

Track following from the cable signal (Phase 4c) gets its own plan after Task 11, step 3.

### Task 13: Media lighting (Phase 4)

**Files:** Create `homeassistant/packages/media.yaml`.

- [ ] **Step 1:** Movie: Apple TV playing while mode is Evening or Night sets mode to Movie and the living room to a scene (ceiling 10% warm, accents 20%). Pause raises the ceiling to 30%. Stopped for 2 minutes restores the mode the clock would have set.
- [ ] **Step 2:** Album-art accents: `input_boolean.album_art_accents_living_room` (off by default). When on and `sensor.now_playing` has artwork, `light.living_room_accent` takes the artwork's dominant colour with a 3-second fade. Never in Night mode.
- [ ] **Step 3:** Test Movie start, pause, stop; test accents with three albums of clearly different colour. Pull request.

### Task 14: Day-one starters, air and plants

**Files:** Create `homeassistant/packages/starters.yaml`, `air_plants.yaml`, `esphome/plant.yaml`.

- [ ] **Step 1:** Doorbell: a press announces "Someone is at the door" on the kitchen voice satellite, and on the KEF if it is already on, restoring volume afterwards. Not between Night start and Morning start. Test by pressing; if no press event arrives, the Google-side fault noted in the inventory applies and the trigger falls back to a person event at the door.
- [x] **Step 2 (owner):** Name the Govee outdoor models (open question 3). Outdoor lights on at sunset, off at Night start. Done 2026-12-18: one H8025, `homeassistant/packages/outdoor.yaml`.
- [ ] **Step 3:** Goodnight scene, exposed to Apple Home: everything downstairs off, mode Night.
- [ ] **Step 4:** Living room CO2 above 1200 ppm for 30 minutes suggests fresh air. Plant soil moisture below the PLT-1's calibrated dry point for 6 hours asks for water. Both notify once per episode.
- [ ] **Step 5:** Test each by forcing the trigger state. Pull request.

### Task 15: Voice with Claude (Phase 6)

- [ ] **Step 1 (owner):** Decide whether to add an Anthropic API key. If yes, the owner enters it in the Anthropic integration.
- [ ] **Step 2:** New Assist pipeline: Home Assistant Link speech in and out, Claude as the conversation agent, local handling of simple commands first. Expose only lights, scenes, modes, speakers and Music Assistant.
- [ ] **Step 3:** Test five phrases by voice, including "play Miles Davis in the living room" and a light command with the internet down (expected: voice fails, Siri and switches still work).

### Task 16: Learning loop (Phase 5, after Tasks 6 and 7 have run two weeks)

**Files:** Create `learning/weekly-review.md` (the prompt), `learning/run.sh`, `learning/closed-proposals.md`.

- [ ] **Step 1:** `run.sh` runs on the owner's Mac weekly, reads the last 7 days through the hub API over the local network, and writes its report to a folder outside the repo.
- [ ] **Step 2:** The prompt looks for the three patterns in the spec (repeated manual actions, automations overridden shortly after running, lights on in empty rooms) and opens at most three pull requests, each stating its evidence in general terms with no times or dates.
- [ ] **Step 3:** Closed pull requests are appended to `closed-proposals.md` by title so they are not proposed again.
- [ ] **Step 4:** Create the read-only hub user for Muse and confirm it cannot call a service.
- [ ] **Step 5:** Test: a dry run against one week produces a report and no pull request text contains a time of day or a name.

## Order and what unblocks what

| Can start now | Waiting on |
|---|---|
| Tasks 1, 2, 3, 10 | Owner steps only |
| Tasks 4, 5, 6 | Bulbs arriving |
| Tasks 7, 9, 11 | Apollo order and motion sensors arriving |
| Task 8 | Sleep window answer, radar mounted |
| Tasks 12, 13, 14, 15 | Tasks above them |
| Task 16 | Two weeks of real use |
