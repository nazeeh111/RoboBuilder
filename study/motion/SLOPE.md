# The reference ramp was screening out useful brakes

A nominal 30° reference ramp admits no time before 2.75 s on either
drive. Some shallower ramps require an earlier stop. With the same
camera, controller, robot and simulator, screening against the **measured
drawing** rescued 67 of 67 failures. Screening against the reference
rescued 45. Both counts are simulations. All 22 differences came from
**11 settings** shared by the two chassis.

[Plan](SLOPE_PLAN.md) · [462 qualification runs](slope-gate.json) · [Sealed first records](slope-first.json) · [Restarts](slope-retry.json) · [Case table](slope.csv) · [Intervals and costs](slope.json) · [Simpler explanation to test](CLOCK_PLAN.md)

## Inspect one disagreement

On `180/02/J96` the retry's marker reached its line at frame 17,
2.125 s after GO. One frame for processing leaves a first possible
command at 2.25 s. The reference drawing delayed that command until
2.75 s. The most exposed wheel centre then went 179.3 mm outside
the landing during observation. The 2.25 s command held for five seconds
with at least 12.94 mm of wheel-centre clearance. The two retries had
identical measurements before the first possible brake.

![The J96 clock at a measured 147.2 mm rise and the stock rejection](../../docs/figures/ramp.jpg)

**Try it in Check a ramp.** Select **Same distance**. A ruler reading of
439 ± 1 mm fits two drawings with rises of 147.2 and 160 mm. The desk
asks for the rise. Select **Early brake** for a hypothetical frame 16
trigger, then enter frame 17 to check this replay. Increase timing
uncertainty to ±1 frame to see why a different time becomes possible.
A projected crossing frame is information specific to a given run.

![A 3.05 second program earns crossing credit yet loses support on the shallower ramp](../../docs/figures/ramp-check.jpg)

Each cell counts full stops. Select the 3.05 s cell in the 18.02° row.
The first loss occurred at 3.000 s in all three reference tests on
that drawing. The scheduled brake itself came too late. On stock the
very same J96 file held in all three. Timers here are diagnostic.
Rejecting a stock crossing still blocks all stock-qualified proposals.

## Six slopes and two frames

The 31-piece G104 was observed earlier. J96 is a newly reserved relative
with a shorter axle span. In this experiment the early library, geometry
and two drives are public. Test draws are never available to the
camera process. The line is calculated from the **actual** drawing
for every live method. Only admission to the time menu changes.

Of 96 starts, 95 earned crossing credit. Only **29 held**. All methods
used 96 initial builds, 163 attempts and zero new assemblies. They all
received the same 67 paired restarts across 34 settings. No reading was missing.
The unchanged repeat had one solver divergence, counted as a failure.

| Screen or rule | Rescues / 67 | Final holds / 96 | Unsuccessful chassis | Crossings without hold / all crossings | Trials per hold | Cost per hold | Including live reading |
|---|---:|---:|---:|---:|---:|---:|---:|
| Unchanged 3.05 s | 13 | 42 | 54 | 119 / 161 | 3.881 | 2.605 | 2.605 |
| Direct from first film | 43 | 72 | 24 | 88 / 160 | 2.264 | 1.519 | 1.519 |
| Live, stock crossing | 45 | 74 | 22 | 88 / 162 | 2.203 | 1.478 | 1.569 |
| Live, measured crossing | 67 | 96 | 0 | 66 / 162 | 1.698 | 1.140 | 1.209 |
| Live, stock hold | 45 | 74 | 22 | 88 / 162 | 2.203 | 1.478 | 1.569 |
| Live, measured hold | 67 | 96 | 0 | 66 / 162 | 1.698 | 1.140 | 1.209 |

Crossings and attempts include original failures. Count a chassis as
unsuccessful if neither program held. A reused chassis costs 0.8 proxy
units at assembly and 0.2 per trial. Add 0.1 for each live observation
in the last column. Totals are 109.4 without the live reading and
116.1 with it. No real costs were observed.

| Nominal slope | Failures | Repeat | Direct | Stock live | Measured live |
|---|---:|---:|---:|---:|---:|
| 18° | 16 | 2 | 10 | 10 | 16 |
| 20° | 14 | 2 | 8 | 8 | 14 |
| 22° | 12 | 2 | 8 | 8 | 12 |
| 24.5° | 10 | 1 | 6 | 6 | 10 |
| 26.5° | 10 | 4 | 8 | 8 | 10 |
| 29.5° | 5 | 2 | 3 | 5 | 5 |
| G104 | 34 | 6 | 22 | 23 | 34 |
| J96 | 33 | 7 | 21 | 22 | 33 |

The primary paired change is **+32.84 percentage points** of failed
starts, 95% interval [+17.24, +49.18]. J96 alone gained 11 and lost
none, +33.33 points [+17.65, +50.00]. Use 4,096 resamples of the eight
settings within each slope, retaining both frames and any empty failure
blocks. Each input column used stratified sampling without replacement.
These ranges describe the represented settings on six drawings.
Zero observed failures gives no guarantee about other conditions.

Of 67 successful measured times, **57 would have been excluded** by the
stock test. Only 22 changed the final result. Different allowed sets can
both solve the same case. Requiring a three-hold screen left the selected
times unchanged on all 67 measured restarts. The experiment therefore
cannot establish that this stricter screen caused a gain.

## Computation and release

Each frame and drawing allowed 33 runs, 11 times under three conditions.
Caching the stock drawing used 66 unique runs. Screening six measured
drawings used 396. The budget per drawing is equal, the aggregate
computation is higher for the measured approach. The 462 trajectories
completed, with 392 crossings and 300 holds. All 11 G104 stock crossing
decisions agree with the previous reference approvals. Add 96 starts and
365 retry simulations after sharing identical policies, for **923
simulation executions**. Different policies can select the same command.
There were 193 distinct retry outcomes when counted once per case and
recorded result. No simulator parameter, component, fabrication limit,
coding model or earlier stock approval changed in this comparison.

The screen uses the public custom course interface and a separate
100 Hz recorder. It checks wheel centres rather than tyre contact.
The program keeps a full five seconds of support and a stable final
second. Read [the criterion](HOLD_PLAN.md) and [the independent scorer](../../checks/containment.py).
For an unresolved trigger the simulation may continue to 4.05 s
without credit. Such a fallback is never issued as an action.

The [screening job](https://github.com/nazeeh111/RoboBuilder/actions/runs/52819641795),
[first acquisition](https://github.com/nazeeh111/RoboBuilder/actions/runs/52837207155)
and [retry job](https://github.com/nazeeh111/RoboBuilder/actions/runs/52843336912)
used the pinned simulator. The 24.5° drawing's unrounded angle on one
Mac differed from Linux by two floating-point steps. The verifier checks
the complete original record against the independent stud equation
if the native bisection differs. The proof includes every dimension.

```sh
python -m checks.motion.slope_report --out out/slope-report
cmp study/motion/slope.csv out/slope-report/slope.csv
cmp study/motion/slope.json out/slope-report/slope.json
```

For fresh generation on Linux use `checks.motion.slope_gate --grade 180`,
then the `first` and `retry` stages of `checks.motion.slope_test` with
the same grade, as in [the workflow](../../.github/workflows/motion.yml).
The grade is in tenths of a degree. Both camera stages require the
software graphics context. The first ledger must match the committed
source. Keep rerun outputs separate and compare the JSON objects.

These data do not show that screening is necessary. On 60 failures
a camera with **all** slots would have selected the same time. The
[separate challenge](CLOCK_PLAN.md) tests those alternatives, including
whether a single fixed timer with no live camera would be sufficient.
There is no new physical outcome here.
