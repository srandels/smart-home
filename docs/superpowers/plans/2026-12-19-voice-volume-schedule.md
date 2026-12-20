# Voice Volume Schedule Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The kitchen voice assistant's volume is 50% in Morning and Night and 85% in Day and Evening, following the house mode.

**Architecture:** One script decides which level (if any) a mode change calls for and returns it without touching anything, so it can be checked on the hub silently. One automation calls it on a house mode change, or when the voice assistant comes back from unavailable, and sets the volume.

**Tech Stack:** Home Assistant packages (YAML, Jinja), Python 3 standard library for the hub check.

**Spec:** `docs/superpowers/specs/2026-12-19-voice-volume-schedule-design.md`

## Global Constraints

- Everything goes in `homeassistant/packages/audio.yaml`; no new package.
- The repo is public: no family names, neutral entity IDs.
- Helpers have no `initial`, like `input_number.speaker_max_volume`.
- Work in the worktree `voice-volume-schedule`; merge by pull request.

## Review Focus

- Voice assistant unavailable at 23:00: the volume is set when it comes back, not lost.
- A helper that has never been set (sits at its minimum) or is not a number: nothing is set below the helper's minimum, and a non-number sets nothing.
- Away across 09:00: coming home in Day sets normal.
- Day to Evening at sunset: a hand-set volume is left alone.
- Mode set to Away or Movie: nothing is set.

---

### Task 1: Level script, automation and helpers

**Files:**
- Modify: `homeassistant/packages/audio.yaml`
- Create: `tests/hub-voice-volume.py`
- Modify: `docs/as-built.md` (Helpers section, and a short "Voice assistant volume" section)

**Interfaces:**
- Produces: `input_number.voice_volume_quiet`, `input_number.voice_volume_normal` (min 10, max 100, step 5, `%`).
- Produces: `script.voice_volume_level`, fields `mode` and `from_mode` (house mode names; `from_mode` empty means "no mode was left"), response `{"level": "quiet" | "normal" | ""}`.
- Produces: automation `voice_volume_follow_mode`.

- [ ] **Step 1: Write the hub check** `tests/hub-voice-volume.py`, in the shape of `tests/hub-doorbell.py` (calls the script over the REST API with `?return_response`, prints each failing case, exits 1 on any). Cases, as `(mode, from_mode, level)`:

```python
CASES = [
    ("Morning", "Night", ""),       # quiet to quiet
    ("Day", "Morning", "normal"),
    ("Evening", "Day", ""),         # normal to normal: hand-set volume holds
    ("Night", "Evening", "quiet"),
    ("Night", "Day", "quiet"),      # midsummer: Night before sunset
    ("Evening", "Morning", "normal"),  # restart that spans Day
    ("Away", "Day", ""),
    ("Movie", "Evening", ""),
    ("Day", "Away", "normal"),      # home again
    ("Night", "Movie", "quiet"),
    ("Night", "", "quiet"),         # device came back
    ("Day", "", "normal"),
    ("Away", "", ""),
    ("", "", ""),                   # mode unknown
]
```

- [ ] **Step 2: Add the helpers and `script.voice_volume_level`** to `audio.yaml`. Level of a mode: Morning, Night = quiet; Day, Evening = normal; anything else = none. Returns the level of `mode` when it has one and it differs from the level of `from_mode`; otherwise `""`.

- [ ] **Step 3: Add automation `voice_volume_follow_mode`** (`mode: queued`). Triggers: any state change of `input_select.house_mode`; `media_player.home_assistant_voice_0b060d_media_player` leaving `unavailable`. Calls the script with the current mode and, for the mode trigger only, `trigger.from_state.state`. When a level comes back and its helper's state is a number, `media_player.volume_set` on that media player to helper / 100, with `continue_on_error: true`.

- [ ] **Step 4: Check locally.** Run: `python3 tests/check-yaml.py` and `bash tests/test-ha-check-config.sh`. Expected: no failures.

- [ ] **Step 5: Update `docs/as-built.md`**, commit, push, open the pull request, merge when checks are green.

- [ ] **Step 6: On the hub after the deploy.** Set the helpers to 50 and 85. Run `tests/hub-voice-volume.py`: expected all cases pass. Trigger the automation by hand and read the media player's `volume_level` back: expected the level of the current mode.
