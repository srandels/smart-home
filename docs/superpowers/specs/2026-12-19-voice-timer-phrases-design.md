# Voice timer phrases

## Why

Asking the satellite "how much time is left" with a timer running got "I don't
understand"; only "how much time is left on the timer" worked. The goal is to
speak naturally about a running timer without remembering the wording.

## Goals and non-goals

- Time left, more time, less time, cancel, pause and resume all work without
  the word "timer" where the meaning is clear.
- Music phrases keep going to music.
- The spoken answers stay the built-in ones.
- Not a goal: a language model, new kinds of timer, timers on other devices.

## Approaches

1. **More phrases for the built-in timer commands (chosen).** Fast,
   predictable, nothing outside the hub. Knows only the phrases written down.
2. A language model for whatever the fixed phrases miss. Handles nearly any
   wording, but needs an account and a key, is slower on a miss and can do the
   wrong thing.
3. Automations with sentence triggers, as the music commands use. Ruled out:
   an automation cannot reach the satellite's own timers.

## Design

- `homeassistant/packages/voice_timers.yaml` adds phrases under
  `conversation: intents:` for the six built-in timer commands. A deploy
  reloads them; no restart.
- In `voice_music.yaml`, pause and resume take a room only after "in" or "on",
  so "pause the timer" reaches the timer instead of the music.
- `tests/hub-voice-timers.py` parses every phrase on the hub and checks what
  it is read as, including the phrases that must stay music.

## Limits

See "Timers" in `docs/as-built.md`.
