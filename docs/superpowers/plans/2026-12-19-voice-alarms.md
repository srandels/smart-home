# Voice Alarms Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** "Okay Nabu, set an alarm for 3" sets a one-off alarm that rings on the kitchen voice unit at that time, and can be listed and cancelled by voice.

**Architecture:** One Home Assistant package. The hub keeps the alarm list in a restored template sensor that only one script changes. A second script turns spoken words into a time and plays nothing, so it can be checked against phrases. A due-check automation runs each minute and at start-up and hands due alarms to a ring script, which uses the unit's own ring if Task 1 shows that works, otherwise a loop of announcements.

**Tech Stack:** Home Assistant 2026.12 YAML packages (conversation triggers, trigger-based template sensor, scripts with `response_variable`), Jinja, the `assist_satellite` and `timer_list` actions on the Voice Preview Edition, Python 3 standard library for the hub test.

**Spec:** `docs/superpowers/specs/2026-12-19-voice-alarms-design.md`

## Global Constraints

- All config in `homeassistant/packages/voice_alarms.yaml`; nothing edited by hand on the hub.
- Public repo: no residents' names anywhere, including inside notify action names. `scripts/check-secrets.sh --all` must pass.
- Every script is named `script.voice_alarm_*` (already left out of Apple Home by `script.voice_*` in `apple_home.yaml`). Add nothing to Apple Home.
- Every phrase contains the word "alarm" or "alarms", so the built-in timer phrases and `voice_music.yaml` phrases are untouched.
- Voice unit: `assist_satellite.home_assistant_voice_0b060d_assist_satellite`, timers `timer_list.home_assistant_voice_0b060d_timers`, button `event.home_assistant_voice_0b060d_button_press`. Alarms always ring there, whichever device heard the request.
- Ring gives up after 5 minutes. An alarm more than 5 minutes late is dropped and the phones are told.
- No quiet hours for alarms. No KEF. No repeat alarms. No snooze.
- Work in this worktree (`.claude/worktrees/voice-alarms`, branch `voice-alarms`). Try on the hub with `shell_command.config_branch` (`name: voice-alarms`) then `input_button.deploy_config`; confirm `sensor.config_commit`; set the branch back to `main` afterwards. Hub access: `set -a && . ./.env && set +a`, helper `~/.cache/smart-home-esphome/tools/haws.py` (run with the venv python beside it), sandbox off for LAN, `git push` and `gh`.
- The unit's volume is at 100% (owner's request, 2026-12-19). Anything that makes it ring is loud: tell the owner before Task 1 and Task 5 ring tests, and keep each ring as short as the check allows.

## Review Focus

1. **How the time arrives from speech-to-text.** "7 p.m.", "7:30pm", "seven thirty", "3 o'clock", "half past 3", "noon", "1530": each is read as the time a person meant, or refused with "I didn't catch the time", never set to something else. (Task 2 phrase table.)
2. **A stated time that has already passed.** "for 9 am" said at 10 am means tomorrow, and the answer says "tomorrow". (Task 2.)
3. **Two alarms in the same minute.** Both are spoken in one ring and both leave the list; neither is lost or rung twice. (Task 5.)
4. **The unit cannot be reached at ring time.** The phones are still notified and the alarm leaves the list; nothing retries forever. (Task 5.)
5. **The unit is busy when an alarm is due** (a timer ringing, a reply being spoken). The alarm still rings within the 5 minutes rather than being dropped silently. (Task 5.)

---

### Task 1: Find out how the unit rings and how phones are reached

A check on the real hub; it writes no package code. Its results decide Task 5.

**Files:**
- Modify: this plan, section "Task 1 results" below.

**Interfaces:**
- Produces: the three facts recorded under "Task 1 results": `ring_mode` (`unit` or `announce`), `stop_signal` (how the hub learns a ring was stopped), `notify_call` (the exact action and target that reaches both adults' phones with no names in the repo).

- [ ] **Step 1: Tell the owner a loud test is coming** and wait for a moment that suits (the unit is at 100%).
- [ ] **Step 2: Unit ring.** Call `timer_list.create_timer` on the timers entity with `name: test alarm`, `duration: "00:00:01"`. Record: does it ring; does "Okay Nabu, stop" end it; does the button end it; what `timer_list.get_timers` returns while ringing and after a stop; whether `timer_list.remove_timer` or `cancel_timer` from the hub silences a ringing unit; how the list entity's state changes when the ring is stopped by voice.
- [ ] **Step 3: Announcement ring.** Call `assist_satellite.announce` with `message: "It's 3 o'clock. Test alarm."` and `preannounce: true`. Record: seconds until the action returns when left alone; seconds when "Okay Nabu, stop" is said part-way; whether the button press shows as a new state on the button event entity.
- [ ] **Step 4: Phones.** List `notify.*` entities and services on the hub. Pick, in this order: (a) `notify.send_message` to every notify entity in `integration_entities('mobile_app')`; (b) an existing hub-side notify group with a neutral name; (c) `notify.notify`. Send one test notification with the chosen call and confirm with the owner that both phones got it.
- [ ] **Step 5: Decide and record.** `ring_mode: unit` only if the hub can end a ring from Step 2 and the stop is visible to the hub; otherwise `announce`, where stop = the announce action returning early, the button event, or the phrase "stop the alarm". Write the three facts and the observations under "Task 1 results".
- [ ] **Step 6: Commit** the plan with its results: `git commit -m "Voice alarms: how the unit rings" -- docs/superpowers/plans/2026-12-19-voice-alarms.md`

#### Task 1 results

_(filled in by Step 5)_

---

### Task 2: Reading a spoken time

**Files:**
- Create: `homeassistant/packages/voice_alarms.yaml` (header comment in the style of `voice_music.yaml`: the phrases, then the rules)
- Create: `tests/hub-voice-alarms.py` (shape and usage text as `tests/hub-doorbell.py`; not run in CI)

**Interfaces:**
- Produces: `script.voice_alarm_time`, `mode: parallel`, fields `words` (what was said after "for"/"at") and `now` (ISO local time; empty means the real now). Plays and changes nothing. Returns `{}` when unreadable, otherwise `{at: "<ISO local, seconds 00, with offset>", label: "<3 pm today | 7:30 am tomorrow>", clock: "<H:MM, 12-hour, no am/pm>"}`.

Rules the tests pin:
- Lower-cased, trailing `.!?` dropped, "o'clock" and "sharp" dropped, "a.m."/"p.m." and "am"/"pm" with or without a space treated alike.
- Digits: `7`, `7:30`, `730`, `1530`, `15:30`. Words: one to twelve, then optional "oh five", "fifteen", "thirty", "forty five" and the like. "quarter past X", "quarter to X", "half past X", "noon", "midday", "midnight".
- "in the morning" = am; "in the afternoon", "in the evening", "tonight", "this evening" = pm.
- "tomorrow" (before or after the time, with or without "at") = tomorrow's date. "today" is allowed and ignored.
- No am/pm and an hour from 1 to 12: the next time the clock shows it, counting from `now`. With am/pm or a 24-hour time: today if still ahead, otherwise tomorrow.
- "in N minutes", "in N hours", "N minutes", "an hour": `now` plus that, seconds zeroed. More than 24 hours is unreadable.
- Hour over 23, minute over 59, or anything else left over: unreadable.
- `label`: `"3 pm"`, `"7:30 am"`, `"noon"`, `"midnight"`, then `" today"` or `" tomorrow"`.

- [ ] **Step 1: Write the failing test.** In `tests/hub-voice-alarms.py`, a `time_cases()` table run through `script.voice_alarm_time` with `return_response`, each as `(words, now, expected label or None)`:

```python
MON_10 = "2026-12-21T10:00:00"   # a Monday, 10 am local
MON_16 = "2026-12-21T16:20:00"
TIME_CASES = [
    ("3", MON_10, "3 pm today"), ("3", MON_16, "3 am tomorrow"),
    ("7", MON_10, "7 pm today"), ("11", MON_10, "11 am today"),
    ("10", MON_10, "10 pm today"), ("12", MON_10, "noon today"),
    ("7:30 am", MON_10, "7:30 am tomorrow"), ("9 am", MON_10, "9 am tomorrow"),
    ("7 p.m.", MON_10, "7 pm today"), ("7:30pm", MON_10, "7:30 pm today"),
    ("3 o'clock", MON_10, "3 pm today"), ("seven thirty", MON_10, "7:30 pm today"),
    ("three fifteen", MON_10, "3:15 pm today"), ("six oh five", MON_10, "6:05 pm today"),
    ("quarter past 3", MON_10, "3:15 pm today"), ("quarter to four", MON_10, "3:45 pm today"),
    ("half past 3", MON_10, "3:30 pm today"), ("noon", MON_10, "noon today"),
    ("noon", MON_16, "noon tomorrow"), ("midnight", MON_10, "midnight tomorrow"),
    ("1530", MON_10, "3:30 pm today"), ("15:30", MON_16, "3:30 pm tomorrow"),
    ("tomorrow at 6", MON_10, "6 am tomorrow"), ("6 tomorrow", MON_10, "6 am tomorrow"),
    ("6 in the evening", MON_10, "6 pm today"), ("8 tonight", MON_10, "8 pm today"),
    ("in 20 minutes", MON_10, "10:20 am today"), ("an hour", MON_10, "11 am today"),
    ("in 2 hours", MON_16, "6:20 pm today"),
    ("25", MON_10, None), ("7:75", MON_10, None), ("pickup", MON_10, None),
    ("", MON_10, None), ("in 30 hours", MON_10, None),
]
```

  Also assert, for `("3", MON_10)`, that `at` starts with `2026-12-21T15:00:00` and `clock == "3:00"`. ("tomorrow at 6" with no am/pm: tomorrow's first 6, so 6 am.)
- [ ] **Step 2: Run it to see it fail.** `set -a && . ./.env && set +a && python3 tests/hub-voice-alarms.py` → fails: script not found.
- [ ] **Step 3: Write `script.voice_alarm_time`** in the package, following `voice_music_pick`'s shape (a `variables` block, then `stop:` with `response_variable`).
- [ ] **Step 4: Deploy the branch to the hub and run the test.** Expected: every time case passes.
- [ ] **Step 5: Local checks.** `python3 tests/check-yaml.py && bash tests/test-ha-check-config.sh && scripts/check-secrets.sh --all` → all pass.
- [ ] **Step 6: Commit.** `git add homeassistant/packages/voice_alarms.yaml tests/hub-voice-alarms.py && git commit -m "Voice alarms: read a spoken time"`

---

### Task 3: Keeping the list

**Files:**
- Modify: `homeassistant/packages/voice_alarms.yaml`
- Modify: `tests/hub-voice-alarms.py`

**Interfaces:**
- Produces: `sensor.voice_alarms` (trigger-based template sensor, trigger `event: voice_alarms_changed`; state = how many; attribute `alarms` = list of `{id, at, name, label_clock}` sorted by `at`; restored on restart).
- Produces: `script.voice_alarm_store`, `mode: queued`, fields `op` (`add` | `remove` | `clear`), `at`, `name`, `clock` (for add), `ids` (list, for remove). Fires `voice_alarms_changed` with the new list and returns `{ok: bool, reason: "" | "full", alarms: [...]}`. `id` is the `at` timestamp plus a random suffix. At most 10 alarms: the 11th returns `ok: false, reason: full` and changes nothing. `name` is stored lower-cased and trimmed, `""` when none.

- [ ] **Step 1: Write the failing test** `store_cases()`: save the current list; `clear` → sensor state `0`; `add` two (4 pm "pickup", 2 pm "") → state `2`, first item is the 2 pm one, names as given; `remove` the first by id → state `1`; add until 10 → eleventh returns `reason == "full"` and state stays `10`; `clear`; restore the saved list. Wait up to 5 s for the sensor after each call.
- [ ] **Step 2: Run to see it fail** (script not found).
- [ ] **Step 3: Write the sensor and the script.**
- [ ] **Step 4: Deploy, run the test** → passes. Then restart Home Assistant once with two alarms stored (ask first if people may be mid-use) and confirm `sensor.voice_alarms` still lists both; clear them.
- [ ] **Step 5: Local checks** as Task 2 Step 5.
- [ ] **Step 6: Commit.** `git commit -am "Voice alarms: the list"`

---

### Task 4: Setting, listing and cancelling by voice

**Files:**
- Modify: `homeassistant/packages/voice_alarms.yaml`
- Modify: `tests/hub-voice-alarms.py`

**Interfaces:**
- Consumes: `script.voice_alarm_time` (Task 2), `script.voice_alarm_store` (Task 3), `sensor.voice_alarms`.
- Produces: automation `voice_alarm_set` and automation `voice_alarm_manage` (ids and aliases "Voice - set an alarm", "Voice - list and cancel alarms").

Phrases (conversation triggers):
- set: `"(set|add|make|create) [an] alarm (for|at|in) {when}"`, `"(set|add|make|create) (a|an) {name} alarm (for|at|in) {when}"`, `"alarm (for|at) {when}"`
- list: `"(what|which) alarms (are set|do I have|are there)"`, `"(list|show) [my|the] alarms"`, `"(are there|do I have) any alarms [set]"`
- cancel all: `"(cancel|delete|remove|clear) (all|every) [my|the] alarm[s]"`
- cancel one: `"(cancel|delete|remove) (my|the) alarm"`, `"(cancel|delete|remove) (my|the) {which} alarm"`, `"(cancel|delete|remove) (my|the) alarm (for|at) {which}"`

Answers, exactly:
- set: `Alarm set for {label}.` / `{Name} alarm set for {label}.` (name with a capital first letter)
- time not read: `I didn't catch the time.` List full: `You already have 10 alarms.`
- list: `No alarms are set.` / `One alarm: 3 pm today, pickup.` / `2 alarms: 2 pm today; 3 pm today, pickup.` (label from `at` against the real now; name only when there is one)
- cancel one: `Cancelled the {label} alarm.` Nothing set: `No alarms are set.` More than one and none named: `You have 2 alarms: …. Say which one.` and nothing is cancelled.
- `{which}` is matched first against names (exact, lower-cased), then read with `script.voice_alarm_time` and matched on `clock`. No match: `There's no {which} alarm.` Several match: cancelled together, `Cancelled 2 alarms.`
- cancel all: `Cancelled {n} alarms.` / `Cancelled the {label} alarm.` / `No alarms are set.`

- [ ] **Step 1: Write the failing test** `phrase_cases()` using the hub's conversation API (`POST /api/conversation/process`, `{"text": ..., "language": "en"}`), asserting on `response.speech.plain.speech`. Start from an empty list (save and restore as in Task 3). Use times built from the real now so labels are known: `T1` = next full hour + 2 h, `T2` = `T1` + 1 h, spoken as 24-hour `"HH:00"`.

```python
[("set an alarm for {T1}",            "Alarm set for {L1}."),
 ("set a pickup alarm for {T2}",      "Pickup alarm set for {L2}."),
 ("what alarms are set",              "2 alarms: {L1}; {L2}, pickup."),
 ("cancel my alarm",                  "You have 2 alarms: {L1}; {L2}, pickup. Say which one."),
 ("cancel the dentist alarm",         "There's no dentist alarm."),
 ("cancel the pickup alarm",          "Cancelled the {L2} alarm."),
 ("cancel my alarm",                  "Cancelled the {L1} alarm."),
 ("what alarms are set",              "No alarms are set."),
 ("set an alarm for banana",          "I didn't catch the time."),
 ("cancel all alarms",                "No alarms are set.")]
```

  Then: set two, `"cancel the alarm for {T1}"` → `Cancelled the {L1} alarm.`; `"cancel all alarms"` → `Cancelled the {L2} alarm.` And two that must not be ours: `"set a timer for 5 minutes"` and `"play alarm clock radio"` get answers that do not start with "Alarm" and leave `sensor.voice_alarms` at `0`... the second starts music on the living room speakers, so send it only with the owner's OK, and pause straight after.
- [ ] **Step 2: Run to see it fail** (answers come from the built-in assistant).
- [ ] **Step 3: Write the two automations.** `mode: queued`. Each ends in `set_conversation_response`.
- [ ] **Step 4: Deploy, run the test** → passes.
- [ ] **Step 5: Local checks** as Task 2 Step 5.
- [ ] **Step 6: Commit.** `git commit -am "Voice alarms: set, list and cancel by voice"`

---

### Task 5: Ringing

**Files:**
- Modify: `homeassistant/packages/voice_alarms.yaml`
- Modify: `tests/hub-voice-alarms.py`

**Interfaces:**
- Consumes: `sensor.voice_alarms`, `script.voice_alarm_store`, and `ring_mode`, `stop_signal`, `notify_call` from "Task 1 results".
- Produces: `script.voice_alarm_due` (fields `now`, `dry_run`; returns `{ring: [...], late: [...]}`: alarms with `at <= now` split at 5 minutes late; unless `dry_run`, removes both groups from the list, notifies the phones about `late`, and starts the ring for `ring`). `script.voice_alarm_ring` (field `alarms`; `mode: queued`). `script.voice_alarm_stop`. `input_boolean.voice_alarm_ringing`. Automations `voice_alarm_check` ("Voice - alarms due": `time_pattern` every minute at second 0, and Home Assistant start) and `voice_alarm_stop` ("Voice - stop the alarm": the unit's button event, the phrases `"(stop|silence|dismiss) [the] alarm"`, `"alarm off"`, `"turn off the alarm"`, answer `Alarm off.`, and the `stop_signal` from Task 1).

Behaviour:
- Spoken line: `It's 3 o'clock.` or `It's 3:15.` (12-hour, no am/pm; `It's noon.` / `It's midnight.`), then for each alarm with a name `Pickup alarm.` Alarms due in the same minute share one ring and one line.
- Phone notification for a ring: title `Alarm`, message = the spoken line. For a late drop: title `Alarm missed`, message `The 3 pm alarm did not ring: the hub was restarting.`
- The phones are notified before the unit is asked to ring, with `continue_on_error`, and so is every action on the unit: an unreachable unit ends the ring script cleanly.
- `ring_mode: unit`: say the line with `assist_satellite.announce`, then `timer_list.create_timer` (`name` = the alarm's name or `alarm`, `duration: "00:00:01"`); end it from the hub after 5 minutes if still ringing.
- `ring_mode: announce`: loop `assist_satellite.announce` (`preannounce: true`, the line) with 5 s between, until stopped or 5 minutes have passed.
- `input_boolean.voice_alarm_ringing` is on for the length of a ring; `script.voice_alarm_stop` turns it off and silences the unit.
- If the unit is not `idle` when a ring starts, wait up to 60 s for it, then ring anyway.

- [ ] **Step 1: Write the failing test** `due_cases()` with `dry_run: true` against a list set up through the store (saved and restored): alarms at 14:00, 14:00 ("pickup") and 15:00; `now` 14:00:00 → `ring` has the two, `late` empty; `now` 14:04:59 → same; `now` 14:05:01 → `ring` empty, `late` has the two; `now` 13:59:59 → both empty. The 15:00 alarm is in neither every time, and with `dry_run` the sensor still shows 3.
- [ ] **Step 2: Run to see it fail.**
- [ ] **Step 3: Write `script.voice_alarm_due`,** deploy, run → passes.
- [ ] **Step 4: Write the ring and stop scripts, the helper and the two automations.** Commit: `git commit -am "Voice alarms: ringing"`
- [ ] **Step 5: Ring checks on the real unit** (tell the owner first; it is loud). Record each result in `docs/as-built.md` in Task 6:
  1. Set an alarm two minutes ahead by voice. It rings on the minute, says the time, the phones are notified, "Okay Nabu, stop" ends it, the list is empty.
  2. Again; the button ends it.
  3. Again; left alone it stops by itself after 5 minutes.
  4. Two alarms in the same minute, one named: one ring, both spoken, list empty. (Review Focus 3)
  5. Start a one-minute timer so that it is ringing when an alarm comes due: the alarm is heard once the timer is stopped, or after the 60 s wait. (Review Focus 5)
  6. Disable the unit's device in Home Assistant, let an alarm come due: phones notified, list empty, no error loop in the log; enable it again. (Review Focus 4)
  7. Set an alarm three minutes ahead, restart Home Assistant so it comes back after the minute: it rings on start. Set one, stop Home Assistant core for six minutes past it: "Alarm missed" on the phones.
- [ ] **Step 6: Local checks** as Task 2 Step 5, then commit any fixes from Step 5.

---

### Task 6: Write it down and ship

**Files:**
- Modify: `docs/as-built.md` (new "Voice alarms" section after "Voice aliases": phrases, where it rings, the 5-minute rules, how to stop, what was checked on the unit and what was not; add the unit's volume, 100%, set 2026-12-19, under "Helpers")
- Modify: `README.md` only if its layout list needs the new test named (it does not list tests today: leave it)

- [ ] **Step 1: Write the as-built section** from what Tasks 1 and 5 actually showed.
- [ ] **Step 2: Run everything.** `for t in tests/test-*.sh; do bash "$t" || break; done && python3 tests/check-yaml.py && scripts/check-secrets.sh --all`, then `python3 tests/hub-voice-alarms.py` against the deployed branch → all pass, list left as it was found.
- [ ] **Step 3: Commit, push, open the pull request** (`git push -u origin voice-alarms`; ready for review, not draft).
- [ ] **Step 4: When checks are green, merge;** set the hub's branch back to `main`, press `input_button.deploy_config`, confirm `sensor.config_commit` is the merge commit.
- [ ] **Step 5: One real alarm from `main`** two minutes ahead, by voice, stopped by voice.
- [ ] **Step 6: Clean up.** `scripts/worktree.sh --done voice-alarms`
