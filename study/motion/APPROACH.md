# When the earliest screened brake arrives too late

[Open Approach.html in the offline study](../../builds/repair/MotionStudy.zip) · [Reserved test](APPROACH_PLAN.md) · [All decisions](approach.csv) · [Grouped results](approach-results.json)

![One simulated restart with two different brake requests and a shared clock](../../docs/figures/approach.jpg)

Choose **A faster approach**. In both simulations the tyre reaches the
line at frame 17. The 2.75 s request reaches the motors at 2.789 s.
The first sample without support is at 2.790 s. Both times matter.
There is no evidence that one millisecond would have been enough.
The 2.40 s request holds here, but fails on the stock ramp. The kit
stops and asks for a timing check.

## What a builder can use

[Download V88](../../builds/repair/V88.zip) or [V96](../../builds/repair/V96.zip).
Open `viewer.html` for the assembly order. Compare `MOVE.md` and
`relocation.json` for the one-stud move between frames. Retain all
31 pieces. Only the front group moves, 11 entries by 8 mm. No printing
is required. The full destination sequence was checked. If access is
blocked, follow the full sequence with power isolated.

In **A loose joint**, two timings lose the same front joint on V88.
In **One stud forward**, V96 holds at the earlier time under the
same disturbance. This is a simulation comparison involving an
ineligible program. Inspect the joint before considering a change.
There is no evidence this move repairs a real failure.

Run the dry player from the [checkout](../../docs/reproduce.md).
The first clip yields a screened 2.75 s request. The second gets a
stop. The input gives the two initial points, in image pixels, in the
order shown by the example. The player has no motor output.

```sh
python -m forge preload --frame V96 --out out/V96 --zip out/V96.zip
python -m forge check-preload out/V96
python out/V96/control.py --dry-run --video study/motion/steady-stock-SIM.mp4 \
  --points 132.72997 68.32437 49.03753 68.32437
python out/V96/control.py --dry-run --video study/motion/fast-stock-SIM.mp4 \
  --points 128.8655 92.16917 52.3867 92.16917
```

## What the simulation tested

We reserved two new axle placements in a familiar family. V88 puts
the axles at +32 and −56 mm. V96 uses +40 and −56 mm. Both have
a 25 mm gap, two L motors at level 6 and a 3.05 s initial brake.
Six different panels at 18.7°, 20.7°, 22.6°, 30.8°, 31.8° and
34.7° each had 12 settings, shared by both layouts. The first 144
starts gave 52 five-second holds and 92 failures in 47 settings.
All 92 get one matched restart per method, with no changes to the
parts. The first and second disturbances can differ.

The [stock screen](approach-gate.json) tried nine times per frame,
each with three official crossings and three longer stop tests.
Only 2.75, 2.85, 2.90, 3.00 and 3.05 s passed on both frames.
The [first decisions](approach-first.json) were committed before
the [restarts](approach-retry.json). The two camera methods see the
same stream of strip brightness measurements. Neither gets the trial
identity, powers, delivery delay, future frames, poses or outcome.
The [rule](../../forge/repair/approach.py) requires agreement across
the ±2 pixel placements and 125 ms lead. The experimental branch
requests 2.25 s through frame 16, 2.40 s at frame 17 and 2.50 s at
frame 18. All later decisions match the screened camera.

| Simulation method | Rescues / 92 | Holds / 144 | Unsolved | Crossed without holding / crossings | Extra margin | Attempts per hold | Cost per hold |
|---|---:|---:|---:|---:|---:|---:|---:|
| Repeat 3.05 s | 30 | 82 | 62 | 112 / 194 | 70 | 2.88 | 1.98 |
| Direct first video | 47 | 99 | 45 | 91 / 190 | 84 | 2.38 | 1.64 |
| Fixed 2.40 s, research | 51 | 103 | 41 | 68 / 171 | 88 | 2.29 | 1.58 |
| Screened camera | 53 | 105 | 39 | 89 / 194 | 91 | 2.25 | 1.63 |
| Early camera, research | 76 | 128 | 16 | 66 / 194 | 115 | 1.84 | 1.34 |

Every method uses 236 attempts and zero rebuilds. Proxy costs charge
1 for a start, 0.2 for a restart and 0.1 for a fresh camera reading.
The first three spend 162.4 units each. Both camera arms spend 171.6.
Every arm keeps the common numerical failure. See the [hold and
extra-margin definitions](PRELOAD.md). Crossings here come from
simulation and can occur before a later fall.

**At equal camera cost** the experimental branch gained 23 rescues and
lost none, a gain of 25 percentage points. The paired 95% interval was
13.75 to 36.91 points from 4,096 resamples of settings within drawing,
keeping both layouts together. Against direct correction the gain was
29 rescues, with an interval of 19.15 to 44.58 points and 92 extra
readings. We executed 579 trajectories covering 433 distinct case and
program combinations. All 222 checks of matching interventions agreed.
The extra stock screen and later diagnostic are outside the comparison.

**The experimental score is unavailable to the builder.** Of 28 early
requests, 27 held with a schedule that failed the stock screen. Withhold
those 28 changes and only 49 rescues remain if stops count as failures.
That is four fewer than the ordinary screened camera. The player makes
the stop explicit. It never chooses an alternative by peeking at its
result.

## A narrower change after the comparison

The separate [diagnostic plan](TICK_PLAN.md) tested the intervening
2.70 s step after the 92 outcomes were known. It passed the six stock
checks on each layout. On the 28 fast approaches, 2.70 s held eight
times against four at 2.75 s. There were no losses. Only two of those
eight met the extra margin. None of the four new holds did. Substituting
these results would give 57 rescues on the same cases. That estimate
requires a new test before it can guide a builder.

In 36 other closed-loop stock checks both cameras selected 3.00 s
at frame 23 and held with the extra margin every time. They never
exercised the fast branch. Passing that test alone could conceal the
problem. [Raw checks](tick.json) · [Results](tick-results.json) ·
[Eight rendered film identities](approach-films.json)

No physical result applies to these new layouts or commands.
[Required measurements](../../docs/transfer.md) include actual joint
retention, the receiver clock and the full tyre footprint at rest.
