# Laundry Reminders Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remind the household about wet laundry left in the washer, and announce washer and dryer faults.

**Architecture:** Stored helpers hold where the load is and when it was washed, became ready and was last mentioned. One automation moves the load between states; a template binary sensor decides when a reminder is due by comparing the reminder times with the last reminder, so restarts and quiet hours need no special handling.

**Tech Stack:** Home Assistant package YAML, Jinja templates, a Python test that renders the package's own templates with a fake clock.

**Spec:** `docs/superpowers/specs/2026-12-22-laundry-reminders-design.md`

## Global Constraints

- Everything lives in `homeassistant/packages/laundry.yaml`; no family names.
- Reminders at 45 minutes, 2 hours and the next 7 am; none from midnight to 7 am.
- No reminders while `zone.home` is 0; those held come as one on return, same quiet hours.
- Helpers have no initial value, so they survive a restart.

## Review Focus

- The dryer still running when the wash ends: that must not count as moving the load.
- A machine going unavailable and back: must not clear or restart anything.
- Wrinkle care after a dryer load: the dryer counts as free, not as started.
- Several reminders falling due overnight: one at 7 am, not three.
- A load finished just before 7 am: no reminder before its 45 minutes.

---

### Task 1: Load tracking, reminders and faults

**Files:** Modify `homeassistant/packages/laundry.yaml`, `.github/workflows/checks.yml` (jinja2). Test: `tests/laundry-logic.py`, `tests/test-laundry.sh`.

**Produces:** `input_select.laundry_load` (`empty`, `waiting_for_dryer`, `ready`); `input_datetime.laundry_washed`, `_ready`, `_reminded`; `binary_sensor.laundry_reminder_due`; `script.laundry_say(message)`; automations `laundry_track`, `laundry_load_done`, `laundry_reminder`, `laundry_fault`.

- [x] Write `tests/laundry-logic.py` covering the behaviour and every Review Focus line
- [x] Run `bash tests/test-laundry.sh`; expect failure, the helpers do not exist
- [x] Write the package
- [x] Run it again; expect all passed. Run `python3 tests/check-yaml.py`
- [x] Commit

### Task 2: Docs and going live

**Files:** Modify `docs/as-built.md` (LG row).

- [ ] Update the row, commit, push, open the pull request
- [ ] Try the branch on the hub: helpers exist, the voice phrase is matched, no errors logged
- [ ] Merge when checks are green; confirm `sensor.config_commit`
