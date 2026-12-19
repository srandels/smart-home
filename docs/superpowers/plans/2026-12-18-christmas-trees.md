# Christmas Trees Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The three Kasa tree plugs run from Home Assistant, reach Apple Home through the bridge, and play 10 s of Christmas music (on) or something grinchy (off) on the KEF, which then goes back to what it was doing.

**Architecture:** One new package, `homeassistant/packages/christmas_trees.yaml`: a switch group, a pure routing script (what is the KEF doing, where does the jingle play, how is it restored), a jingle script that plays and restores, and two automations. `apple_home.yaml` gets names and the outlet type. Behaviour is checked on the hub by deploying the branch (`shell_command.config_branch`) and running a hub test script.

**Tech Stack:** Home Assistant 2026.12.2 packages (YAML + Jinja), TP-Link integration, Music Assistant 2.11 with Spotify, HomeKit Bridge.

**Spec:** `docs/superpowers/specs/2026-12-18-christmas-trees-design.md`

## Global Constraints

- Season: December 1 to January 6 inclusive.
- Jingle volume on the KEF: 0.30. Length: 10 s.
- "On" start point: random between 20% and 70% of the track.
- One jingle per group change all-off → on, and on → all-off.
- Config changes go through packages on `main`; never ask the user to edit hub files.
- Hub: `http://homeassistant.local` (port 80); token in `.env` as `HA_TOKEN`; helper `~/.cache/smart-home-esphome/tools/haws.py` run with the ESPHome venv's python. LAN calls need the sandbox off.
- Entities: KEF `media_player.kef` (sources `wifi`, `bluetooth`, `tv`, `optical`, `usb`; standby reads `off`), its Music Assistant player `media_player.kef_music_assistant`, Voice PE Music Assistant player `media_player.kitchen_voice_music_assistant`.

## Review Focus

1. Trees toggled again while a jingle is still playing: expect the second change ignored, never a half-restored KEF (jingle script `mode: single`, automations `mode: single`). Test: Task 4 step "double toggle".
2. Hub restart: the group goes `unavailable` → `on`; expect no jingle (triggers use explicit `from: "off"` / `from: "on"`). Test: Task 3 route test is pure, so pin it in Task 4 by setting the group state through `unavailable`.
3. Music Assistant does not start the track within 10 s (Spotify slow, KEF asleep): expect the script to give up, restore the KEF anyway and stop. Test: Task 4 "no start" case by pointing at a bad URI.
4. KEF on `tv` with the TV off: switching back to `tv` is still right; expect no error. Covered by the `tv` route case.
5. Out of season: expect nothing plays and the plugs still switch. Test: Task 4 season case with the condition evaluated for 2027-02-01 via the route script's `today` field.

---

### Task 1: Spike — what restores a Music Assistant queue (throwaway)

Run only when nobody is watching the TV; ask the user first.

- [ ] **Step 1:** With the KEF playing something from Music Assistant, record `music_assistant.get_queue` for `media_player.kef_music_assistant` (current item, elapsed).
- [ ] **Step 2:** `music_assistant.play_media` a Christmas track with `enqueue: play`, using the `https://open.spotify.com/track/<id>` form; confirm it plays and note whether the original item is before or after it in the queue.
- [ ] **Step 3:** Try `media_player.media_previous_track` then `media_player.media_seek` to the recorded position. Record whether the original track resumes at the right spot. If not, try `play_media` of the original item with `enqueue: play` then seek.
- [ ] **Step 4:** Write the working sequence (or "not reliable") into this plan under Task 3 step 3, and note `media_seek` works on the KEF's Music Assistant player. If not reliable, the `wifi_queue` route becomes `voice`.

### Task 2: Plugs in Home Assistant and Apple Home

**Files:**
- Create: `homeassistant/packages/christmas_trees.yaml` (group only for now)
- Modify: `homeassistant/packages/apple_home.yaml`
- Modify: `docs/as-built.md` (device table row, Apple Home section)

**Interfaces:**
- Produces: `switch.christmas_trees` (group, on if any tree is on), plug entity IDs as created by TP-Link (expected `switch.kasa_plug_1`, `switch.kasa_plug_2`, `switch.kasa_plug_3`; confirm on the hub).

- [ ] **Step 1:** After the user has added the TP-Link integration, list `switch.*` entities from the hub and confirm the three IDs and that the EP25 extras (LED etc.) are config/diagnostic.
- [ ] **Step 2:** Add a `switch: - platform: group` named `Christmas Trees`, `unique_id: christmas_trees`, over the three plugs.
- [ ] **Step 3:** In `apple_home.yaml`, `entity_config` for each plug with `type: outlet`; `switch.christmas_trees` named "Christmas Trees". Exclude `script.tree_jingle*` in `exclude_entity_globs`.
- [ ] **Step 4:** Run `python3 tests/check-yaml.py` (expect `0 failed`) and `bash tests/test-ha-check-config.sh` (expect pass).
- [ ] **Step 5:** Commit.

### Task 3: Routing and jingle scripts

**Files:**
- Modify: `homeassistant/packages/christmas_trees.yaml`
- Create: `tests/hub-christmas-trees.py` (runs against the hub, not in CI)

**Interfaces:**
- Produces: `script.tree_jingle_route`, fields `kef_state`, `kef_source`, `ma_state`, `today` (ISO date, optional; default today) → response `{"play": "none"|"kef"|"voice", "restore": "off"|"input"|"queue"|"none"}`.
- Produces: `script.tree_jingle`, field `kind` (`on`|`off`), `mode: single`.

Route table (exact):

| Input | play | restore |
|---|---|---|
| out of season | none | none |
| `kef_state` `off` | kef | off |
| `kef_source` `tv` or `optical` | kef | input |
| `kef_source` `wifi` and `ma_state` `playing`/`paused` | kef | queue (or voice/none if Task 1 says not reliable) |
| `kef_source` `wifi` and `ma_state` idle/off, KEF idle | kef | none |
| anything else (`wifi` from a phone, `bluetooth`, `usb`) | voice | none |

"Wifi from a phone" = `kef_source` `wifi`, `kef_state` `playing`, `ma_state` not `playing`/`paused`.

- [ ] **Step 1: Write the failing hub test** `tests/hub-christmas-trees.py`: calls `script.tree_jingle_route` with `return_response` for one case per table row plus `today: 2027-02-01`, `2026-12-01`, `2027-01-06`, `2027-01-07`, and asserts the exact response.
- [ ] **Step 2:** Push the branch, call `shell_command.config_branch` `name: christmas-trees`, press deploy, run the test. Expect failure (script not found).
- [ ] **Step 3:** Implement `script.tree_jingle_route` as a `variables` + `stop: response_variable` script.
- [ ] **Step 4:** Implement `script.tree_jingle`. Track lists as variables in the script: `on_tracks` (about 30 classic Christmas Spotify track URLs, chosen with the Spotify search) and `off_tracks` (Grinch versions and a sad trombone, each `{url, start}` with start in seconds). Sequence: snapshot KEF (state, source, volume) and queue (`music_assistant.get_queue`); call the route; if `kef`: turn KEF on and select `wifi` if needed, set volume 0.30, `play_media` with `enqueue: play`; wait up to 10 s for the MA player to play with a `media_duration`; seek (on: random 20–70%; off: the entry's `start`); wait 10 s; step volume down over about 1.5 s; then restore per `restore` (off: `turn_off`; input: `select_source` back; queue: the Task 1 sequence; none: `media_stop`); finally set the saved volume. If `voice`: same play/seek/wait on the Voice PE player at its own volume, then `media_stop`. If the wait times out, skip to restore.
- [ ] **Step 5:** Deploy, run the hub test. Expect all cases pass.
- [ ] **Step 6:** Commit.

### Task 4: Automations and end-to-end check

**Files:**
- Modify: `homeassistant/packages/christmas_trees.yaml`
- Modify: `docs/as-built.md` (what the trees do)

- [ ] **Step 1:** Two automations, `mode: single`: `switch.christmas_trees` `from: "off"` `to: "on"` → `script.tree_jingle` `kind: on`; `from: "on"` `to: "off"` → `kind: off`. Use `script.turn_on` so the automation does not wait.
- [ ] **Step 2:** Deploy the branch. With the user's OK, run on the hub and listen/watch states for: KEF off; KEF on `tv`; KEF playing Music Assistant; double toggle within 5 s (one jingle, KEF restored); bad track URL (KEF restored, no hang).
- [ ] **Step 3:** Set the hub back to `main` with `shell_command.config_branch`.
- [ ] **Step 4:** Commit, PR, merge when checks are green, deploy, confirm `sensor.config_commit`.
- [ ] **Step 5:** Tell the user to remove the three plugs from Apple Home; confirm the bridge's outlets and "Christmas Trees" appear.
