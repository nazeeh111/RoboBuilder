# Can three good simulations pick a reliable build?

**Four of the twelve selected runs missed the full stop test.** On
one drawing a simple timer and a camera both passed every design check.
The timer won the tie. In the later comparison it stopped too soon
twice. In both cases the camera kept the original time and held.
[Try the selector](../../docs/commission.md) · [Plan](COMMISSION_PLAN.md) ·
[Locked choices](commission-choices.json) · [All 108 tests](commission.csv) ·
[Paired scores](commission-results.json)

This is a simulation test of choosing before the first build. The
separate [camera rescue experiment](PRELOAD.md) starts after a failure.
The two studies have different denominators.

## What a builder would receive

Each nominal drawing gets six new matched settings. A strict success
requires a crossing and a five-second hold, including the brake and
settling checks. In the last second every wheel centre also needs at
least 31.32 mm to each landing edge and a height within 1.6 mm of that
radius. This geometry check does not measure tyre pressure or contact.

| Nominal drawing | Decision before new tests | Crossed | Held | Strict |
|---|---|---:|---:|---:|
| 22.4° | No plan passed every design check | — | — | — |
| 27.8° | P88 with 2.75 s fixed | 4/6 | 3/6 | 3/6 |
| 30.6° | P88 with the camera | 6/6 | 6/6 | 5/6 |

The rule serves **2 of 3 drawings**. Count **8 strict successes in 18
assignments** when including six with no issued plan. On the twelve
attempts it proposed, it needs **1.50 tests per strict success**.
It produced four false passes against the later *simulated* criterion.
No simulator-to-hardware rate can be estimated here.

### Reconstruct the four misses

Filter [the CSV](commission.csv) on `selected = 1` and `extra_margin = 0`.
Setting numbers start at zero. `angle_tenths` is ten times the nominal angle.

| Drawing and setting | Issued program | What failed | Same P88 with camera |
|---|---|---|---|
| 278 / 0 | 2.75 s | Stuck before crossing | Kept 3.05 s. Held with 94.5 mm of final clearance. |
| 278 / 5 | 2.75 s | Stuck before crossing | Kept 3.05 s. Held with 36.0 mm. |
| 278 / 4 | 2.75 s | Crossed, then lost support | Also used 2.75 s and lost support. |
| 306 / 2 | Camera kept 3.05 s | Held but had only 18.0 mm of final clearance | Already using the camera. |

Clearance is the smallest distance of any wheel centre to any edge
during the final second. A value below zero places a centre beyond
an edge. A missing interval has no clearance value. Do not infer what
a new physical robot would have done from these examples.

## Same chassis and start, different program

The comparison uses only the issued chassis on its matched settings.
The 3.05 s and 2.75 s rows are fixed programs. The camera may advance
the installed 3.05 s brake to a stock-screened time. Each program
receives one simulated attempt. A camera requires the extra observation.

| Program on the selected frames | Crossed | Held | Strict | Tests per strict success |
|---|---:|---:|---:|---:|
| Unchanged 3.05 s | 12 | 7 | 6 | 2.00 |
| Always 2.75 s | 7 | 6 | 6 | 2.00 |
| Original selector | 10 | 9 | 8 | 1.50 |
| Always camera | 12 | 11 | 10 | 1.20 |

Against 3.05 s the selector gained four and lost two strict stops,
a difference of +16.7 percentage points. Its paired 95% interval
runs from −16.7 to +50.0 points. Against 2.75 s it gained two and
lost none, with an interval from 0 to +33.3 points. Against the camera
it gained none and lost two, from −33.3 to 0 points. These descriptive
percentile intervals use 4,096 resamples of matched settings within
each of the two served drawings. They do not capture uncertainty about
a new family, camera, engine or course distribution.

The complete audit also ran unselected options. Five layout, drawing
and program combinations qualified at design time. Across their 30
later tests there were 27 crossings, 24 holds and 22 strict successes.
The withheld drawing had individual successes too, between two and
three in six for each choice. A stop means there was insufficient
evidence to issue the plan. An untested plan could still work.
Numerical failures stay in the denominator. No future score changes
the committed choices.

## How to check the order and budget

1. At `3252932` the [selector](../../forge/repair/commission.py), [input generator](../../checks/motion/commission_bank.py), [task](../../examples/landing.json) and plan were recorded. The two staggered layouts and camera were already known.
2. The [design screen](commission-screen.json) used 54 simulations. For each of three drawings, both layouts and all three programs got the same three settings. The choice required every check, preferred an eligible installed frame and then a simpler fixed timer. The [seven nonempty drawing subsets](commission-choices.json) were fixed at `4f885e0`.
3. The [challenge](commission-challenge.json) used six new stratified settings per drawing. Each layout and program saw the same power, timing, offset, calibration and viewing conditions for a given setting. Odd settings mirror the view. The total audit costs 108 further runs. [All centre traces](commission-centres/) and results were deposited by `82a23d6`. A tuple versus JSON array comparison in the scorer was corrected on replay. The settings and choices stayed fixed.

From a full clone, run `python -m checks.motion.commission_challenge`
to regenerate the CSV and summary in `out/commission-report`. Run
`python -m checks.motion.after` for the chronological and byte checks.
The [replay guide](REPLAY.md) covers fresh acquisitions.

These are different settings on three declared drawings. They provide
no blind test of an unseen chassis family, physical trial, monetary
estimate or new simulator calibration. A separate [fourth panel](../../docs/commission.md#simulate-a-different-drawing)
exercises the fresh-simulation path only.
