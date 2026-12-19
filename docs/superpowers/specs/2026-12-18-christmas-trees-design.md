# Christmas trees: Kasa plugs in Home Assistant, with a jingle

## Intent

Three Kasa EP25 plugs run the living-room Christmas trees ("Julia Tree", "Nora
Tree", "That's A Big Tree"). Bring them into Home Assistant so the hub owns them,
and make switching the trees on and off fun: a random 10 seconds of Christmas
music when they come on, something grinchy when they go off. The plugs get other
jobs after the new year, so the fun is seasonal and the plugs are plain plugs the
rest of the year.

## Goals

- The three plugs are controlled locally by the hub (TP-Link integration), with
  their Kasa names.
- Apple Home gets them from the HomeKit Bridge, not paired directly: one source
  of names and rooms (the repo). A "Christmas Trees" group stands in for the Kasa
  app's tree group.
- Trees go from all off to any on: a random 10 s from a random classic Christmas
  song on the KEF at volume 30.
- Trees go from any on to all off: 10 s of something grinchy (a "You're a Mean
  One, Mr. Grinch" or a sad trombone), same rules.
- Afterwards the KEF goes back to what it was doing.

## Non-goals

- No jingle per tree; one per all-off to on (or on to all-off) change.
- No telling a person's switch-on apart from a Kasa schedule; any switch-on
  counts.

## Anti-goals

- Leaving the KEF on the wrong input or at volume 30 after the jingle.
- Duplicate plugs in Apple Home.
- Jingles in February.

## Constraints

- The TP-Link integration needs the Kasa account login once; the user types it
  in the hub's own screen.
- The user removes the plugs from Apple Home by hand (there is no API for that).
- Config lives in packages on `main` (hub deploys from the repo).

## Approaches

1. **Music Assistant plays a Spotify track on the KEF and seeks to a random
   spot; Home Assistant restores the KEF by what it was doing.** Picked: uses
   what already works on the KEF and covers the TV and record-player inputs.
2. Music Assistant announcements: they resume only Music Assistant's own queue,
   need audio files, and can't restore the TV or a phone. Rejected.
3. Always on the Voice PE: no restore problem, but sounds poor every time.
   Rejected; kept only as the fallback.

## Behaviour

Season: December 1 to January 6 inclusive.

What the KEF is doing when the trees change, and what happens:

| KEF | Jingle on | Afterwards |
|---|---|---|
| Off / standby | KEF | back off |
| `tv` or `optical` input (TV, record player) | KEF | that input and its volume back. The record keeps spinning |
| Wi-Fi, Music Assistant queue playing or paused | KEF | the same track at the same spot, playing or paused as before (to be proven by a spike; if it isn't reliable this row moves to the Voice PE) |
| Wi-Fi from a phone (AirPlay, Spotify Connect), Bluetooth, USB | Voice PE | KEF untouched |

The music: a list of about 30 classic Christmas tracks (Spotify URIs) for "on",
and a short list of grinchy ones for "off", each with where its 10 s may start.
"On" tracks start at a random point between 20% and 70% of the track. The jingle
fades out rather than cutting off, if the player allows.

## Left to the builder

- Entity IDs the TP-Link integration creates; entity names; the group entity.
- How the queue restore is done (insert and step back, or replay and seek),
  decided by the spike.
- The exact track lists.
