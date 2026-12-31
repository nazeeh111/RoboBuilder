# Did measuring the ramp explain 67 rescues?

**The camera with access to earlier brakes matched all 67, without
running any drawing qualification.** In a fresh, more demanding test
it rescued 60 of 62. Requiring three crossings on the measured drawing
rescued 59. Both rules still need a measured crest to locate the trigger
and both use a synthetic red axle-midpoint marker. The extra simulation
screen has no demonstrated advantage over allowing all eleven times.

[Plan](CLOCK_PLAN.md) · [Original comparison](SLOPE.md) · [New starts](clock-first.json) · [New restarts](clock-retry.json) · [Counts and uncertainty](clock-retry-results.json) · [Case table](clock-retry.csv)

## Fresh test on familiar layouts and drawings

Use both G104 and J96, six known slopes and 48 new settings, eight
per slope. There are 96 starts, including 62 failures from 31 settings.
Paired layouts see the same perturbations. The new power multiplier
is 0.85–1.20, delay up to 200 ms, sideways error up to 3 mm, origin
error up to two pixels and scale error up to 2.5%. These are stress
ranges. Their frequency in the field is unknown.

| Rule | Rescues / 62 | Holds / 96 | Unsuccessful chassis | Trials | Crossings without hold / all | Trials per hold | Cost per hold with readings |
|---|---:|---:|---:|---:|---:|---:|---:|
| Repeat 3.05 s | 24 | 58 | 38 | 158 | 93 / 151 | 2.724 | 1.869 |
| Adjacent timer from first film | 33 | 67 | 29 | 158 | 82 / 149 | 2.358 | 1.618 |
| Centre of the measured hold times | 34 | 68 | 28 | 158 | 76 / 144 | 2.324 | 1.594 |
| First film and measured hold times | 39 | 73 | 23 | 156 | 62 / 135 | 2.137 | 1.479 |
| Live, stock crossing required | 36 | 70 | 26 | 158 | 81 / 151 | 2.257 | 1.637 |
| Live, measured crossing required | 59 | 93 | 3 | 158 | 58 / 151 | 1.699 | 1.232 |
| Live, measured hold required | 54 | 88 | 8 | 158 | 63 / 151 | 1.795 | 1.302 |
| **Live, all times** | **60** | **94** | **2** | **158** | **57 / 151** | **1.681** | **1.219** |

Each policy started with 96 virtual assemblies. No policy paid for a
new chassis. Costs assume 0.8 per assembly, 0.2 per attempt and 0.1
per live observation. Live rules paid 114.6 total including 62 extra
observations. At zero marginal camera cost the all-times rule costs
1.153 per hold. The first-film hold rule withheld two restarts and
paid 108.0 total. Other fixed arms paid 108.4. Two initial detections
timed out. One initial solver divergence remains a failure. The centre
arm also diverged once during a retry.

All 62 live retry triggers were observed. Five left no time that
satisfied the measured hold screen. Those attempts incur the full
retry and observation charges. Their 4.05 s simulation deadline earns
no credit. In the raw ledger `event.frame` describes the camera reading,
`event.brake_ms` is the original reader's default, `ms` is the actual
chosen command or null and `brakes` contains motor arrival times.
The case table uses the chosen command.

### Did the extra screen pay for itself?

The two primary policies issued the same time in 46 of 62 cases.
Measured crossing admission won none exclusively. The unrestricted
camera won one, a difference of **−1.61 percentage points** for adding
the drawing screen with a paired 95% range [−5.00, 0.00]. On
`295/00/J96` both read frame 19. The all-times camera commanded 2.50 s,
delivered at 2.668 s, leaving 10.05 mm minimum wheel-centre clearance.
The measured screen forced 2.75 s. Its brake arrived at 2.918 s, after
the robot ran off. This case does not establish that skipping a screen
is generally safer. It shows what an unconditional admission rule
can exclude when speed changes.

The all-times clock rescued 30 of 31 failures on each chassis. Both
misses came from `245/02`. The two layouts detected the marker on
frame 17. Neither earned crossing credit on that restart. Preserve
both in the denominator. Of the unrestricted camera's selected times,
38 would have failed stock admission. None is an approved hardware
change. The stronger measured hold screen lost five more rescues
relative to measured crossing admission and gained none.

| Nominal slope | Failures | Original timer | Direct | First film with hold screen | Live stock | Live measured crossing | Live measured hold | Live all times |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 18° | 12 | 4 | 4 | 8 | 4 | 12 | 10 | 12 |
| 20° | 10 | 2 | 6 | 8 | 6 | 10 | 10 | 10 |
| 22° | 12 | 4 | 6 | 7 | 6 | 12 | 10 | 12 |
| 24.5° | 10 | 6 | 6 | 4 | 8 | 8 | 7 | 8 |
| 26.5° | 8 | 2 | 5 | 6 | 5 | 8 | 8 | 8 |
| 29.5° | 10 | 6 | 6 | 6 | 7 | 9 | 9 | 10 |

A descriptive contrast added after scoring compares all times with
direct feedback. It gained 43.55 points [27.27, 61.43]. Compared with
the stronger first-film hold rule, the gain was 33.87 points [18.52,
50.00]. Each reported range uses 4,096 paired resamples of settings
within slope, keeping both frames together. Inputs were stratified
within columns without replacement. The ranges describe the observed
groups. They do not represent independent hardware replicates.

## The original 67 failures, revisited after grading

[Locked retrospective options](clock-retro-options.json) · [Reruns](clock-retro.json) · [Full audit](clock-retro-results.json) · [Case table](clock-retro.csv)

On the earlier 96 starts, 29 held initially. The unrestricted live
clock held all 67 retries. The camera using measured crossings also
held all 67, with matching schedules in 60. A central fixed timer
rescued 53. Using the first film with the measured hold screen rescued
62. The last comparison matters when a camera is expensive. Each extra
reading at 0.1 gives the first-film rule 1.202 per hold versus 1.209
for live. The ordering changed in the fresh stress experiment.

All 110 logical matches to an earlier timer passed the independent
comparison of camera readings, commands, motor times and verdicts.
They correspond to 107 executions of the added policies and 77
distinct case and timer combinations. Of these 110 comparisons, 95
records match exactly, 12 differ at the last printed 0.00001 mm and
three have larger post-loss discrepancies. The latter compare the
centre time with the earlier direct rule, both 2.75 s.

| Case | Same support loss | First different stored edge sample |
|---|---:|---:|
| 245/03/J96 | 2.90 s | 3.42 s |
| 245/06/J96 | 2.78 s | 3.42 s |
| 265/05/G104 | 2.81 s | 3.37 s |

Final coordinates differed by up to 9.41909 mm. The stored edge trace
is 10 Hz. The support test used 100 Hz. Only the stored samples,
summaries and detected times can be compared without a fresh rerun.
The [verifier](../../checks/motion/clock_report.py) checks all matching
schedules and records every difference. An altered trigger, support-loss
time or credited outcome fails verification.

## Resources and reproducibility

No new coding-model call was used. The timing strategy, drawing and
initial 3.05 s program were fixed before acquisition. The direct rule
changes the timer by 300 ms. The other camera methods choose the first
slot that leaves at least 125 ms after the observed crossing. The centre
and first-film alternatives use the measured three-hold bank. Repeat,
direct and all-times require no prior qualification simulations. Stock
uses 66 cached runs and each measured policy uses 396 cached runs
shared across policies. Physical prices and compute cost are excluded.

The retrospective check ran 195 additional simulations with 165 distinct
per-case outputs. The stress check ran 96 new starts and 446 retry
simulations with 274 distinct per-case outputs. Byte-identical policies
within a restart reuse one trajectory. Different policies that arrive at
the same time can produce identical outputs. Every arm pays for its use.

```sh
python -m checks.motion.clock_report --out out/clock-report
cmp out/clock-report/clock-retry-results.json study/motion/clock-retry-results.json
cmp out/clock-report/clock-retro-results.json study/motion/clock-retro-results.json
```

The [first runs](https://github.com/nazeeh111/RoboBuilder/actions/runs/52860976080)
preceded the [new alternatives](https://github.com/nazeeh111/RoboBuilder/actions/runs/52865019477)
and the separate [retrospective controls](https://github.com/nazeeh111/RoboBuilder/actions/runs/52865032809).
For new rendering see `checks.motion.clock_test` in
[the manual workflow](../../.github/workflows/motion.yml). The controller
cannot access final outcomes during selection. No physical robot ran.
