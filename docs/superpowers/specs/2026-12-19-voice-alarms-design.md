# Voice alarms: "set an alarm for 3"

## Intent

Timers already work on the kitchen voice unit ("set a timer for 10 minutes").
Alarms do not: Home Assistant's voice assistant has no "set an alarm for 3"
command. Add one, for daytime "don't forget" moments around the kitchen (leave
for pickup at 3, check the oven at 6:15). Approved by the owner on 2026-12-19.

## Goals

- **Setting.** "set an alarm for 7", "for 7:30 am", "for quarter past 3", "for
  tomorrow at 6". A bare hour means the next time the clock shows it, morning
  or evening. An optional name: "set a pickup alarm for 3". The answer says
  what was understood: "Alarm set for 3 pm today."
- **Several at once.** One-off alarms only.
- **Ringing.** On the kitchen voice unit: a chime, then "It's 3 o'clock, pickup
  alarm", repeating until someone says "Okay Nabu, stop" or presses its button.
  It gives up after 5 minutes. Both adults' phones get a notification as well.
- **Any hour.** An alarm rings when it was set for. The midnight to 7 am quiet
  rule that laundry and the doorbell follow does not apply to it.
- **Managing.** "what alarms are set?", "cancel my alarm", "cancel the pickup
  alarm", "cancel all alarms".
- **Restarts.** Alarms survive a hub restart. One that came due while the hub
  was down rings if it is less than 5 minutes late; an older one is dropped
  and the phones are told.

## Non-goals

- Not a wake-up alarm. Nothing upstairs rings.
- No repeating alarms ("every weekday at 7").
- The KEF does not ring. It would cut into the TV or music.
- Siri is untouched: "Hey Siri, set an alarm" stays an iPhone alarm.
- No snooze.

## Anti-goals

- An alarm that was accepted out loud and then never rings.
- An alarm heard as the wrong time without the answer making that obvious.
- A ring that cannot be stopped from the kitchen.

## Constraints

- One package, `homeassistant/packages/voice_alarms.yaml`, through a pull
  request. Nothing is edited by hand on the hub.
- The repo is public: no residents' names, including inside phone notify
  action names.
- Internal scripts are named `script.voice_alarm_*`, which the Apple Home
  package already leaves out (`script.voice_*`).
- The phrases must not take over the built-in timer phrases or the music
  phrases in `voice_music.yaml`.
- Works when asked from the phone app too; it still rings in the kitchen.

## Approaches

1. **A long timer on the voice unit.** "Alarm for 3" becomes a named timer for
   however long is left (`timer_list.create_timer`). The unit rings and stops
   by itself. But the light ring counts down for hours, "what timers are set"
   mixes alarms with pasta, the unit says "timer" not the time, and whether it
   survives a restart or a power blip is unknown.
2. **The hub keeps the alarms and rings with announcements.** The list lives on
   the hub and survives restarts; when one is due the hub plays chime and
   words on the unit in a loop. The hub has to find out that someone said
   "stop".
3. **The hub keeps the alarms; the unit does the ringing.** As 2 for the list,
   but when one is due the hub speaks the line and then starts a one-second
   named timer on the unit, so the unit's own ring, "Okay Nabu, stop" and
   button handling are used as they are.

Picked: the hub keeps the alarms (2 and 3 agree on that; it is what makes
listing, cancelling and restarts work). For the ring, 3 if a check on the real
unit shows the hub can end the ring after 5 minutes and the spoken line can be
repeated; otherwise 2, where a spoken "stop the alarm" and the button end it.
The choice between 2 and 3 was made by Claude, not the owner.

## Calls made by Claude

- The alarm list is kept in a template sensor's attributes that is restored on
  restart, changed only through one script. A to-do list or calendar would
  need an integration added by hand on the hub.
- Reading the spoken time is one script that only returns what it understood
  (like `script.voice_music_pick`), so it can be checked against a list of
  phrases with nothing ringing.
- A time that cannot be read gets "I didn't catch the time" and sets nothing.
- "cancel my alarm" with more than one set cancels nothing and says which are
  set.

## Left to the builder

- How the phones are notified without names in the repo.
- The chime sound and the exact wording of answers.
- The phrase list for the check, and a hub test alongside
  `tests/hub-doorbell.py`.
- Updating `docs/as-built.md`.
