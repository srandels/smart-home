# Laundry reminders

## Intent

Wet laundry gets forgotten in the washer and has to be washed again. Remind
the household, without nagging someone who is already on it. In the first
three washes recorded, the wait for the dryer was 28 min, 1 h 40 and 3 h 33.

## What the machines report

Stage, finish time, a "done" event and fault events. Neither reports its door,
so nothing shows a load being taken out. The dryer starting stands in for "the
washer was emptied". The household has practically no loads that skip the
dryer (owner, 2026-12-22).

## Behaviour

- A finished wash waits from the moment the dryer is free. If the dryer is
  running, the wait starts when it finishes, and its "done" message becomes
  "The dryer is done, and there's a wet load waiting in the washer."
- Reminders on both phones and the voice satellite at 45 minutes and 2 hours,
  and at the next 7 am if the load is still there. Then no more.
- None from midnight to 7 am. Any that fell due then become one at 7.
- None while nobody is home, by phone presence (`zone.home`). Any that fell
  due meanwhile become one when someone gets back, or at 7 am if that is in
  the quiet hours. Finished loads and faults still go to the phones at once.
- Cleared by the dryer starting, a new wash starting, or telling the voice
  satellite "the laundry is moved".
- A fault on either machine is announced at once: phones at any hour, spoken
  from 7 am to midnight.
- A hub restart loses neither the waiting load nor its reminders.

## Non-goals

- Dry clothes left in the dryer: nothing shows when it is emptied.
- Loads that are hung up to dry.

## Known limit

Running the dryer again on the same clothes while a wet load waits looks like
the wet load being moved, and clears its reminders.

## Approaches

1. **Follow the dryer.** Picked: needs nothing new, and matches how the
   household does laundry.
2. Door sensor on the washer: exact, but hardware for a case that hardly
   happens.
3. A plain timer after each wash: nags about loads already moved, and a hub
   restart loses it.
