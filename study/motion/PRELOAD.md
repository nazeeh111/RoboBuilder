# The brake stays installed if the camera misses

**The camera rescued 26 of 38 failed simulations with zero rebuilds.**
Direct video correction rescued 22 and repeating the original time
rescued 16. The four additional rescues over direct came from only
two settings. The camera with one nominal line also rescued 26.
The interval check changed three times and no primary verdicts.

[Try the two examples](../../docs/wheel-camera.md) · [Reserve](PRELOAD_PLAN.md) · [Stock screen](preload-gate.json) · [First choices](preload-first.json) · [Restarts](preload-retry.json) · [Per case](preload.csv) · [Paired results](preload-results.json)

## What changed

The earlier [unmarked camera](BEAM.md) used a simulation deadline
when it could not find the tyre. Only nine of its 29 rescues used a
time that passed both later stock checks. This experiment asks a
different question. What can a camera do with an already installed
brake and only **screened, earlier** alternatives?

P88 and P96 are two new layouts in the same raised L-motor family.
P88 has axles at X = +40 and −48 mm, P96 at +56 and −40 mm. The
stock checks cover 12 schedules, 36 crossing trials and 36 hold
checks. Both drives qualified at 2.75, 2.85, 2.90, 3.00 and 3.05 s.
The 2.65 s option did not qualify. Hardware, inventory, drive level
and start gap stay fixed. Each arm gets at most one restart and one
live observation. No coding model, extra build or training is used
in this comparison. This is a sensor experiment, separate from the
[same-model coding replay](../archive-coder/README.md).

The hardware model starts with both motors at level 6 and a **3.05 s**
brake. A valid passage can only move that brake earlier. No command
can extend drive time. A failed reading or missed deadline keeps the
original schedule in the simulator. This mechanism does not establish
that the original schedule is safe. It failed in 38 of 72 first starts.

## Results with the same assigned starts

| Choice after failure | Rescues / 38 | Held / 72 | Unsuccessful assemblies | Crossings without hold¹ | Attempts / hold | Cost / hold |
|---|---:|---:|---:|---:|---:|---:|
| Repeat 3.05 s | 16 | 50 | 22 | 41 | 2.20 | 1.59 |
| Always 2.75 s | 20 | 54 | 18 | 34 | 2.04 | 1.47 |
| Direct adjacent time | 22 | 56 | 16 | 36 | 1.96 | 1.42 |
| First film, earliest possible time | 22 | 56 | 16 | 36 | 1.96 | 1.42 |
| One line during restart | 26 | 60 | 12 | 34 | 1.83 | 1.39 |
| All bounded positions during restart | 26 | 60 | 12 | 34 | 1.83 | 1.39 |

¹ Across all 110 attempts per arm. The score requires 501 samples at
100 Hz from crossing, five seconds with all wheel centres supported,
both brakes in time and a settled final second. Absolute centre
heights between 25 and 37 mm apply to these 31.32 mm tyres.
The stricter, separately registered check requires an entire radius
of edge margin and centre heights within 1.6 mm of that radius for
the last second. It leaves **47 of 72** for the bounded camera and
**37 of 72** for direct. Even that check is a geometric proxy.

Each initial trial costs one unit including assembly, a restart costs
0.2, and an additional camera observation costs 0.1. Every controller
has the same opportunity. The camera arms spend 83.4 units each versus
79.6 for the fixed arms. At 60 versus 56 holds, the cost per hold
breaks even if a reading costs about **0.15 unit**. These are proxy
prices. The pre-screen is common to every arm. There are 224 simulator
executions and 159 distinct start or restart program combinations.
All 175 checked pairs with the same restart time agreed on recorded
brakes, crossings, hold, support summary and available pose hashes.
These pairs include overlapping arm comparisons.

## What explains the gain

In the P88 example, a slow first run stays short. Direct correction
keeps the late brake. On the faster restart the camera sees the
leading tyre at frame 20 and advances the brake by 300 ms. The
direct alternative loses support at 3.10 s, before the simulated
brake arrives. P96 illustrates the reverse. The first film suggests
an early time, but the slower restart needs more travel. Keeping the
installed time works. The unchanged repeat also works on that case.

The 72 starts share **36** settings, six per slope and two layouts
per setting. Nineteen settings had failures. Both layouts rescued 13
of 19 for each live method. Against direct, the bounded camera gained
four and lost none, **+10.5 percentage points**, with a 95% paired
range of **0.0 to 26.3**. Against repeat the gain was ten, **+26.3
points**, range **9.1 to 45.5**. The 4,096 resamples keep both frames
together within slope. Neither new families nor physical trials are
resampled. There is no evidence here that the more conservative
placement check improves task success over the single-line reader.

The [subsequent complete timing audit](UNUSED.md) found no hold at
any of the five eligible times for the other twelve cases. Four
initial simulations diverged. These counted as failures with retry
eligibility. The direct arm had no further divergence, repeat had
three and neither live arm had any. The [timing audit](unused.csv)
contains seven divergent combinations including the later probes.

## What the pixels guarantee

The strip centres interpolate between the two landing marks.
Every horizontal centre is a convex combination of their positions.
A two-pixel error on each endpoint therefore moves each centre at
most two pixels. Scale can change by at most four pixels over 352 mm.
Apply this bound to the projected hub height and row spacing. Include
all integer roundings between the extreme values. The Cartesian
product can include impossible combinations. Requiring **every**
covered detector to confirm arrival before advancing is conservative
within this declared camera model. It does not cover lens or timing
error, motion blur, a moving camera, occlusion or a bad drawing.

An [isolated process](../../checks/motion/preload_worker.py) gets
only the approved times, mode, two marks, span and one RGB frame at
a time. No results enter it. It stops on a decision. The
[Python reader](../../forge/repair/preload.py) reuses overlapping
samples. The [browser implementation](../../forge/viewer/repair/preload-reader.js)
runs the ordinary detector independently at each position. Both
replay all 148 logged events. The project also checks their common
pre-decision samples, every actuator receipt, target identity and
available support window. The first launch had no graphics context
and failed before taking a frame. Enabling the existing software
renderer left the policy and assignment untouched.

## Provenance of the films

The six demonstration clips were rendered **after** scoring. One
attempt to rerender the P88 direct run disagreed with the saved
record. That job stopped without saving the differing fields. Its
cause is unresolved. A separate [instrumented rerun](https://github.com/nazeeh111/RoboBuilder/actions/runs/53061875803)
matched all six saved trial records, including every available 501-row
pose hash. Only the matching films are published. Video encoding,
graphics backends and floating point execution can vary across
machines. The reproducible metric is computed from the locked
recordings and pose tables. It does not require arbitrary fresh
renderings to be bit-identical.

[Physical evidence and limits](../../docs/transfer.md) · [Reproduce](../../docs/reproduce.md#replay-the-preloaded-camera)
