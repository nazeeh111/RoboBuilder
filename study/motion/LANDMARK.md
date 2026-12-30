# When does the retry need its own camera?

**The first video rescued 50 of 64 failures. A camera during the retry
rescued 54.** Four paired gains, no losses. The paired interval for the
difference includes zero. A change in response to the first film did
most of the work in this simulation.

[Reservation](LANDMARK_PLAN.md) · [First observations and choices](landmark-first.json) · [Retry results](landmark-retry.json) · [Summary](landmark.json) · [Case table](landmark.csv)

## A fresh start can change the right answer

The starter program drove at level 6 and braked at 3.05 s. The first
128 runs on two previously unused raised drives produced 64 controlled
stops and 64 failures. We retained each initial success. Every failure
got one retry per method, with identical matched restarts across
methods. The drive, delay, lateral offset, ruler and scale were redrawn
between attempts. See the [actual ranges](LANDMARK_PLAN.md). Every
other setting uses mirrored RGB. A single record gives the same initial
hardware and the same budget to all three arms.

| Method | Rescues | Total holds | Unsuccessful assemblies | Crossings without a credited hold | Tries per success | Cost per success |
|---|---:|---:|---:|---:|---:|---:|
| Repeat the 3.05 s brake | 29 / 64 | 93 / 128 | 35 | 71 / 164 | 2.065 | 1.514 |
| Reuse the trigger time from the first film | 50 / 64 | 114 / 128 | 14 | 55 / 169 | 1.684 | 1.235 |
| Observe the trigger again on the retry | 54 / 64 | 118 / 128 | 10 | 53 / 171 | 1.627 | 1.193 |

Each arm has 128 logical assemblies and 192 attempts. **Zero replacement
builds.** The standard 0.8 per assembly and 0.2 per attempt sum to 140.8
units in every arm. This excludes actual measurement time, computation
and the common 28 three-run reference submissions. All 28 passed. The
camera produced 4,450, 4,432 and 4,430 samples respectively including
initial attempts. Only the last policy used the retry pixels to change
the program. Each arm had two divergent simulations, both counted as
failures. The simulations use wheel-centre support, not a full footprint.

| Nominal ramp | First failures | Unchanged | First film | Live |
|---|---:|---:|---:|---:|
| 24° | 21 | 9 | 12 | 12 |
| 27° | 21 | 7 | 20 | 20 |
| 31° | 9 | 6 | 8 | 9 |
| 34° | 13 | 7 | 10 | 13 |
| E104, all angles | 33 | 14 | 27 | 29 |
| T112, all angles | 31 | 15 | 23 | 25 |

Relative to reusing the first film, observing the retry improved rescue
rate by 6.25 percentage points, paired 95% interval 0.00 to 14.09. Versus
the unchanged timer the difference was 39.06 points, 23.91 to 53.57.
Intervals resample 16 settings within each of four angles, keeping both
frames together, 4,096 times. They condition on this small set of slopes
and simulated variation. They do not estimate physical transfer.

## How it works

The controller has no lookup by course name or outcome. The drawing
gives the horizontal coordinate of the landing's near edge. Add half
the axle spacing and 16 mm, rounded to 5 mm. Read the horizontal
midpoint of the camera-facing wheel hubs every 125 ms. The brake has
one sample of processing allowance and a 50 ms command clock. A first
film without a crossing by 3.875 s gets a 3.35 s comparison timer. The
live rule has a 4.05 s deadline and no credit on timeout.

The two cases below explain why a simple decision rule is worth testing
next. They were identified **after scoring**.

- All four live-only successes followed a first film with no trigger by
  the deadline. On 34/11 the retry was still slow. Both layouts needed
  a 3.90 s command and the earlier 3.35 s comparison failed.
- All ten remaining live failures hit the 2.85 s minimum, nine on the
  shallowest ramp. In 24/05/E104 the front overran at 2.81 s and the
  simulated motor braked at 2.978 s. There is no justification for moving
  the timer earlier until the new bytes pass the stock check and face
  fresh evaluation.

## Reproduce

The [family and controller](https://github.com/nazeeh111/RoboBuilder/commit/ab84182)
precede [reference qualification](landmark-gate.json). The
[RGB experiment](https://github.com/nazeeh111/RoboBuilder/commit/90b0e1c)
was fixed before any new run. We committed [all first observations and
decisions](https://github.com/nazeeh111/RoboBuilder/commit/2b00635)
before the first retry. The recorder knows the verdict. The isolated
reader receives calibration, drawing, axle spacing and a single RGB
sample at a time. The choice function receives only the track and two
dimensions. No future positions, grade tables or trial names enter it.

```sh
python -m checks.motion.landmark_report --out out/restarts
cmp out/restarts/landmark.csv study/motion/landmark.csv
cmp out/restarts/landmark.json study/motion/landmark.json
```

This verifies the reference branches, draws, recorded observation
prefixes, latching times, clock limits, pre-brake agreement, stops,
all denominators and intervals. Full regeneration needs the pinned
Linux stack with software OpenGL. The second stage uses the committed
first observations. Each simulation writes to a new output directory.
You can add `--angle 24` to either camera experiment for one block.

```sh
MUJOCO_GL=disable python -m checks.motion.landmark_gate --simulate
MUJOCO_GL=glfw LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a python -m checks.motion.landmark_test first
MUJOCO_GL=glfw LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a python -m checks.motion.landmark_test retry
```

[Reference runs](https://github.com/nazeeh111/RoboBuilder/actions/runs/52696647334) · [First runs](https://github.com/nazeeh111/RoboBuilder/actions/runs/52703644417) · [Matched retries](https://github.com/nazeeh111/RoboBuilder/actions/runs/52710962567)
