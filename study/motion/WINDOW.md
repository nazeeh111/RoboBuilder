# Is it worth filming the retry?

**64 of 76 failed starts recovered with a fresh reading. The learned
rule recovered 61 with only 25 fresh readings.** It traded three
successful stops for 51 fewer measurements. All three losses were on
the same 32° setting. A fresh reading is the better choice here if a
successful stop matters more than saving setup time.

[Original plan](WINDOW_PLAN.md) · [Every method and case](window.csv) · [Summary and intervals](window.json) · [Earlier transfer study](LANDMARK.md)

## The decision before GO

In the previous study every remaining live failure hit the 2.85 s lower
limit. We tried five earlier times on an unchanged reference course,
including a new rear-biased layout. Only **2.75 s** passed at all
three layouts. The 2.25, 2.40, 2.50 and 2.65 s files remain in the
[gate record](window-gate.json) as rejections. The expanded clock
waits for the first allowed slot at least 125 ms after measuring the
line. Of the 13 approved camera slots per frame, 11 are reachable by
a crossing and one by timeout. The previous 2.85 s slot remains in the
library for comparison. With the expanded rule, consecutive observations
lead directly from 2.75 to 2.90 s.

The [measurement rule](window-fit.json) was learned on the earlier
64 failures. For every possible cutoff on the arrival frame, count
successful retries on that earlier bank, then break ties in favour of
fewer measurements. It chose to seek another reading only when the
first film timed out. The selected threshold was the same when any
one development angle was left out. A missing or inconsistent marker
blocks the proposal. The rule gets the camera trace, approved clock,
wheelbase and measured landing position. It never gets the restart
parameters, label, program identity of a winner or future frames.

## Six new slopes, 144 starts and one retry at most

The [test plan](WINDOW_PLAN.md) reserved nominal angles 23, 26, 28,
32, 33 and 35 degrees. Each has eight settings, shared across two known
layouts (E104 and T112) and the new G104. The physical drive factors in
the model, timing, lateral offset, calibration and camera direction vary.
The 68 first successes are retained. The 76 failures have the same
restart draws across methods. The recorded first-film policy and
selective policy both withheld one proposal on an invalid initial
marker at 26/03/T112. A control that always observes the retry gets a
new reading independent of that first observation. Every camera
measurement here uses an isolated RGB reader during simulation.

| Policy | Rescued / 76 | Holds / 144 | Extra measurements | Unsuccessful assemblies | Crossings without a hold | Tries / success | Cost / success with camera |
|---|---:|---:|---:|---:|---:|---:|---:|
| Repeat 3.05 s | 26 | 94 | 0 | 50 | 85 / 179 | 2.340 | 1.694 |
| First film | 51 | 119 | 0 | 25 | 66 / 185 | 1.840 | 1.336 |
| Prior live brake | 56 | 124 | 76 | 20 | 69 / 193 | 1.774 | 1.345 |
| **Expanded live brake** | **64** | **132** | 76 | **12** | 62 / 194 | **1.667** | 1.264 |
| **Selective** | 61 | 129 | **25** | 15 | 61 / 190 | 1.698 | **1.252** |

The first, third and fourth methods each used 220 total attempts, the
others 219. All had 144 initial builds, **no replacement assemblies**,
one camera opportunity per attempt, no new model calls and a shared
57-file stock qualification bank with 45 passes. This includes 28
cached gate submissions. The selective arm uses the already measured
static or live trajectory chosen before scoring, charging it separately.
These are simulation counts. The 0.8 assembly, 0.2 attempt and optional
0.1 live measurement prices are proxies. At zero marginal camera price
the expanded live policy costs 1.206 per success versus 1.233 selective.
The proxy cost ordering changes at roughly 0.069 per extra reading. A
measured cost comparison requires physical trials.

| Slice | First failures | Repeat | First film | Prior live | Expanded live | Selective | Selective readings |
|---|---:|---:|---:|---:|---:|---:|---:|
| 23° | 18 | 3 | 9 | 9 | 9 | 9 | 0 |
| 26° | 17 | 5 | 14 | 9 | 14 | 14 | 0 |
| 28° | 12 | 7 | 12 | 9 | 12 | 12 | 0 |
| 32° | 6 | 0 | 0 | 6 | 6 | 3 | 3 |
| 33° | 8 | 7 | 6 | 8 | 8 | 8 | 7 |
| 35° | 15 | 4 | 10 | 15 | 15 | 15 | 15 |
| E104 | 26 | 9 | 18 | 20 | 22 | 21 | 10 |
| G104 | 25 | 8 | 16 | 18 | 21 | 20 | 8 |
| T112 | 25 | 9 | 17 | 18 | 21 | 20 | 7 |

The expanded live brake gained 8 and lost 0 versus prior live, a
10.53 percentage point gain with a 95% interval of 0 to 22.08. The
selective arm lost 3 and gained 0 versus expanded live, −3.95 points
[−12.16, 0]. The interval includes zero and does not demonstrate
equivalence. Versus first film, selective gained 10 and lost 0, +13.16
points [2.82, 25.00]. Versus unchanged, it gained 35 and lost 0, +46.05
points [29.07, 64.47]. Intervals use 4,096 paired resamples within slope,
keeping all three frames together. A single prior-live solver divergence
counts as failure. There were no missing brake events.

## A failure worth inspecting

On 32/06, all three first films reached their respective lines at
frame 21. Reusing that observation suggested 2.75 s. At the restart,
the line was reached at frame 27. Responding to the new view gave a
3.50 s command. On every layout this made the difference between a
failed and a credited hold. **The first video can be perfectly readable
and still be wrong about the next run.** A threshold based only on a
missing first trigger cannot protect against all changes in drive.

On 23/00/G104 even the earliest approved 2.75 s time failed. That case
is deliberately included in the portable kit. A file passing the
qualification must never be interpreted as a guaranteed fix. The
control is a dry proposal. Nine of the twelve expanded live failures
were on the shallowest slope.

## Reproduce

```sh
python -m checks.motion.window_fit
python -m checks.motion.window_report --out out/replicate
cmp out/replicate/window.json study/motion/window.json
cmp out/replicate/window.csv study/motion/window.csv
```

[The qualification](https://github.com/nazeeh111/RoboBuilder/actions/runs/52731060295)
followed the [reservation](https://github.com/nazeeh111/RoboBuilder/commit/c44e4d6).
[The fitted policy and gates](https://github.com/nazeeh111/RoboBuilder/commit/f883687)
preceded [the first films](https://github.com/nazeeh111/RoboBuilder/actions/runs/52739784476).
We deposited [all first decisions](https://github.com/nazeeh111/RoboBuilder/commit/6ce13b0)
before [the paired restarts](https://github.com/nazeeh111/RoboBuilder/actions/runs/52746697796).
[First prefixes](window-first.json) · [Full restart ledger](window-retry.json)

The fresh Linux sequence mirrors the [earlier experiment](LANDMARK.md#reproduce).
Replace `landmark_gate` with `window_gate` and `landmark_test` with
`window_test`. An optional `--angle` selects one of the six nominal slopes.
The recorded starts and retries retain every solver failure and missing
measurement. No new physical result is known.
