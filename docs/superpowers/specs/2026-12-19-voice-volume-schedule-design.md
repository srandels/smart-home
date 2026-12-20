# Voice assistant volume follows the time of day

## Intent

The kitchen voice assistant sits at 100% all day. Early in the morning and
late at night usually one person is up and the rest of the house is asleep,
so it should be quieter then and at a normal level through the day.

## Goals

- 50% when the house mode becomes Morning, 85% when it becomes Day, 50% when
  it becomes Night (23:00 as set today). Evening stays at 85%.
- Both levels are helpers on the hub, changeable without a pull request.
- A volume set by hand on the device holds until the next change of level.
- The right level after a hub restart or after the device comes back from
  being unreachable.

## Non-goals

- No separate quiet-hours clock: the quiet hours are the house mode's Night
  and Morning, and move when those times are changed.
- No change to the KEF or any other speaker.
- No per-announcement volume. Timer alarms, the doorbell and laundry
  announcements are as loud as the volume of the hour.

## Anti-goals

- Undoing a hand-set volume in the middle of a period (for example at
  sunset, when Day becomes Evening).
- Changing the volume because the house went to Away or Movie.

## Approaches

1. **Follow the house mode.** Picked: the modes already mark these times,
   restart handling comes with them, and changing a mode time moves the
   volume with it.
2. Own time triggers at fixed hours: a second set of clocks to keep in step
   with the modes. Rejected.
3. Set the volume before each announcement: does not cover replies to voice
   commands or timers, which the device speaks on its own. Rejected.

## Behaviour

Each mode has a level: Morning and Night are quiet, Day and Evening are
normal, Away and Movie have none.

- When the house mode changes to a mode whose level differs from the level of
  the mode it left, the volume is set. Day to Evening sets nothing. Coming
  back from Away or Movie sets the level of the mode it comes back to (the
  house may have been away across a change).
- When the voice assistant comes back from unavailable, the level of the
  current mode is set, in case a change was missed. Nothing in Away or Movie.
- A hub restart that spans a change is covered by the first rule: the mode
  itself is corrected at start.

Helpers: `input_number.voice_volume_quiet` and
`input_number.voice_volume_normal`, in percent, no initial value (same as
`speaker_max_volume`); set to 50 and 85 on the hub after the first deploy.

Lives in `homeassistant/packages/audio.yaml`.

## Checking

`tests/check-yaml.py` and the config check before merge. After deploy:
run the automation by hand on the hub and read the volume back.
