# Which failures are worth another build?

[Try the offline desk](../../builds/repair/RepairDesk.zip) · [Read the builder's guide](../../docs/repair.md) · [Download the timing audit and method tables](../../builds/repair/MotionStudy.zip) · [Physical evidence](../RESULTS.md)

**All new repair scores come from simulation.** Some are cuts of the
same cases. The movies in the desk are generated. The separate image
checks on historical films cannot establish a physical improvement.

**Inspect a failure side by side.** Open `Approach.html` in the
[offline study](../../builds/repair/MotionStudy.zip). In a [new paired
test](APPROACH.md) the camera rescued 53 of 92 simulated failures with
screened programs. Testing earlier times raised that count to 76.
Those early commands failed the stock screen. The [V96 player](APPROACH.md#what-a-builder-can-use)
withholds them. Use the comparison to check where the joint or timing
failed.

Start with [the preloaded camera](PRELOAD.md) and the [five-time audit](UNUSED.md).
The camera recovered 26 of 38 failures. No tested time held in the
other 12. [Run and verify the studies](REPLAY.md).

There are two decisions. With just the first video, decide whether a
different program or a small parts change is worth trying. If another
camera measurement is available on the retry, ask whether the brake can
respond to what the robot is doing now. These are different information
budgets. Each comparison below stays within one budget.

If you have yet to build, try [choosing a drive from a measured ramp](../../docs/commission.md).
In [a separate comparison](COMMISSION.md), two new settings exposed
a weakness of preferring the simpler timer when both options passed.
Every figure there includes the unserved drawing in the assignment count
or explicitly restricts the comparison to selected frames.

## Which measurement would change the decision?

* [Measure a different ramp](SLOPE.md). The drawing improved the
  eligible times, but [a simpler test](CLOCK.md) traced the main gain
  to earlier brake times. A measured drawing alone adds no proven gain.
* [Check a track from just two clicks](LOCATE.md). Compare two
  forward readers. See where one recovers a missing measurement
  and where it matches the wrong point.
* [Look back at a stall](RETURN.md). A second anchor recovers some
  unmarked positions at the price of additional wrong correspondences.
* [Watch a tyre](BEAM.md). A single arrival can be easier to read than
  a full path. Keep the [motor-name correction](BEAM_CLOCKS.md) separate
  from score improvements.
* [Inspect a missed arrival](MOUNT.md). Different wheel sizes need
  independent height checks. A [fresh test of one additional ruler
  measurement](RISE.md) saved exchanges but also lost rescues.

* [Keep the camera on or use the first film](WINDOW.md). On six new
  ramps, selectively requesting another measurement after a timeout
  saved 51 readings at the cost of three missed holds. The measured
  losses all share one setting. [Per-case data](window.csv)
* [Transfer the brake across axle spans](LANDMARK.md). Separate the
  geometry used to place the line from the speed of the next attempt.
* [Work without a marker](UNMARKED.md). See where a two-point tracker
  lost correspondence on simulated and published physical videos.
  The physical annotations evaluate image measurements only.

These follow-ups have their own numeric records. The original 15,084
method rows are preserved separately in the download above.

## Transfer to new frames and obstacles

For the [camera test](CAMERA_PLAN.md), freeze the rule from the shorter
frames before constructing K88 and K96. Hold back all combinations of
two layouts, three drawn obstacles, 12 settings per profile and wheel size
and three repeats. This gives 432 starts in 72 setting blocks. Of these,
82 held without help. The remaining 350 include every failure, even if the
camera could not recover a usable track or no change was recommended.

The two drives are previously unused layouts in a related family. The
small-wheel group has 216 valid mechanical builds whose first programs
failed stock Ramp 1. It tests the case of a builder who already has a
failed robot. The separately drawn 216 large-wheel starts passed that
reference. Only an exact reference pass may be issued as a target.

| Frozen rule | Rescued / 350 | Holds / 432 | Retries | Swaps | Failed swaps | Unsuccessful assemblies | Trials per success | Cost per success |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Direct video correction | 87 | 169 | 293 | 160 | 97 | 423 | 4.290 | 3.660 |
| Timing only | 101 | 183 | 133 | 0 | 0 | 249 | 3.087 | 2.506 |
| Always allow the matching wheel set | 228 | 310 | 293 | 160 | 33 | 282 | 2.339 | 1.995 |
| Require a powered contact for a swap | 217 | 299 | 286 | 153 | 37 | 286 | 2.401 | 2.045 |
| **Check predicted clearance and travel** | **226** | **308** | **281** | **148** | **23** | **272** | **2.315** | **1.969** |

The primary paired gain over direct correction was **39.71 percentage
points** among failures. The 95% interval was 31.22 to 48.08. Of 350
pairs, 82 succeeded under both methods, 144 only with clearance and
travel, 5 only with direct correction and 119 with neither. Per 100
assigned starts the paired differences were −34.95 unsuccessful
assemblies (interval −42.13 to −27.31) and −2.78 exchanges (−6.25 to
−0.23). The gain costs **more builds than timing alone**. The
unconditional rule gets two more successes while spending 12 more
exchanges. There is no claim of dominating every baseline.

| Held-out slice | First failures | Direct rescues | Clearance and travel rescues |
|---|---:|---:|---:|
| K88 small | 102 | 32 | 63 |
| K96 small | 103 | 31 | 62 |
| K88 large | 72 | 12 | 50 |
| K96 large | 73 | 12 | 51 |
| Cut | 120 | 38 | 76 |
| Joint | 120 | 31 | 85 |
| Pass | 110 | 18 | 65 |

The last three rows regroup the same cases. On approved large-wheel
starts alone the result is 101 of 145 versus 24 of 145 without any
wheel changes. In the small-wheel group it is 125 of 205 versus 63.
Among attempts that had cleared stock Ramp 1, 200 of 497 missed the
custom endpoint under the conditional rule and 351 of 509 under direct
correction. This measures a **simulation mismatch between courses**.
It cannot estimate the rate of failures on hardware.

### What the controller knew

It received the starting hardware, parts counts, motor program, drawing
and a horizontal marker track in 5 mm bins at 8 Hz. The motion was
decoded from 640 × 360, 24 Hz H.264 side views rendered from the
simulated trajectory. Interpolation creates additional video frames,
not additional measurements. The camera varied direction, scale, pre-roll,
compression, noise, brightness, background and marker size. Of 432
recordings, 396 were readable within 5 mm of the rendered position. All
36 deliberately obscured starts withheld changes. A second calibration
with origin off by one pixel and scale rounded to 2 pixels per metre
changed 10 choices. It rescued 225 instead of 226.

[Direct correction](../../forge/repair/salvage.py) picks a nearby allowed
duration using the direction of the travel error and wheel radius.
The full rule estimates speed from initial travel, checks for a half-second
plateau under power, sweeps the placed part profiles over the drawing,
then matches expected travel to the landing window. It can reject a
larger wheel set if a powered obstruction would leave less than 1 mm
clearance, or if the predicted stop is more than 15 mm outside that
window. It must preserve the frame. The four-wheel exchange is the only
permitted mechanical edit in this study. A wider mechanism search could
find other repairs.

The test reran 936 of 2,808 available program and scenario combinations
at half the integration step. One changed from failure to success and
one the other way. None of the 78 rechecked retries chosen by the full
rule changed. Keep the original step for the primary analysis.

## What separated the two requested examples?

The [older short-deck sample](../agreement/README.md) was visible before
the feature design. Every result on this slice is retrospective. It has
60 starts, including 50 failures. In the original 12-program menu the
short label and first arrival at 200 mm are identical for the named pair.
The actual shortened deck lengths remain hidden. Both controllers receive
the same nominal drawing. Only the measured track can distinguish the two.

| Input | deck02/283 | deck07/283 |
|---|---|---|
| Short label and frame 15 | Stop | Stop |
| Six approach samples through 2 s | Stop | Stop |
| Peak, end and rollback | Longer rails and 3.15 s brake | Stop |
| Full motion | Longer rails and 3.15 s brake | Stop |
| Separately proposed timer edit | 3.50 s | 3.85 s |

Peak and final position were 480 and 480 mm for Deck 02, compared with
425 and 380 mm for Deck 07. **End motion was sufficient here.** In the
older fixed menu only the longer d3 robot passed Deck 02 and no
replacement passed Deck 07. Allowing a new timer changes the question.
Both timer edits passed those particular reduced simulations. The
separate stock multibody check below rejects both for handoff.

Across the 50 failures the full fixed-menu policy rescued 7. Coarse
timing and approach alone also rescued 7 each. End motion alone rescued
8. A fixed 300 ms edit rescued 20 while adaptive timing rescued 14.
Do not extrapolate from the named examples.

## Did full motion always help?

No. These tests expose the cost of model assumptions. They also provide
the development sequence for the later transfer test.

| Recorded set | Starts | Failures | Direct | Proposed rule | Finding |
|---|---:|---:|---:|---:|---|
| [F104, R104, M112](PLAN.md) | 432 | 345 | 53 | Full motion 140 | 35 additional assemblies, all successful. Coarse timing rescued 134. |
| [Same starts, part contacts](RESOLVED.md) | 432 | 292 | 76 | Full motion 122 | Coarse timing rescued **135**. |
| [SF104 and SR104](CONTACT_PLAN.md) | 216 | 136 | 24 | Clearance 60 | Timing alone also rescued 60 and used 31 more retries. |
| [L80 and L88 supplement](SALVAGE_PLAN.md) | 576 | 461 | 107 | Clearance and travel 196 | 120 swaps versus 152 direct. Unconditional matching rescued 211 with 152 swaps. |

In the first study the full-motion gain over the coarse signal had an
interval of −2.10 to +5.73 percentage points. The result was stronger
against direct correction, +16.67 to +33.87. The full rule combines six
early samples (40%) and three end features (60%) against a bank of C++
forecasts. A [development-only fit](fit.json) sets bandwidths. The
[additional rebuild guard](EDIT_PLAN.md) was informed by the two named
cases. They cannot estimate its generalization. A separate [open timing
edit](EDIT_PLAN.md) rescued 103 versus 81 for the 300 ms change. The
stock gate rejected 104 of 225 requested adaptive programs and 29 of
327 fixed ones. The desk's combined timing-first policy rescued 176 in
an exploratory replay. It was not a registered primary arm.

[Changing collision geometry alone](CONTACT_PLAN.md) changed 53 M112
failures into passes, including 18 for which the first policy would
have built a replacement. At midspan the parts leave 16 mm under the
body. The solid box assumes 8.64 mm throughout. Mass, inertia and
actuators stayed fixed. These 53 are **model disagreements**, excluded
from rescues. The two named examples kept the same verdicts. Neither
contact approximation has been validated on independent physical trials.

None of the ten original large-wheel M-drive programs or [16 gentler
ones](GENTLE.md) passed qualification. The [strict compact
study](COMPACT_PLAN.md) also had no eligible small-wheel starts.
Keep those negative gates. The [supplement](SALVAGE_PLAN.md) explicitly
allows failed starts as evidence and still requires qualified outputs.

## When the crossing score hides a fall

[Eight fixed proposals](HOLD_PLAN.md) were tested for ten seconds in
the original multibody engine on stock Ramp 1. After the official goal,
check all four wheel centres at 100 Hz for five seconds, final height
and motion and both brake events. Nominal, offset, delay, slower and
faster conditions overlap earlier diagnostics. This is an engineering
audit. It checks wheel centres, leaving tyre overhang unresolved.

| Program | Crossed | Held 5 seconds |
|---|---:|---:|
| Original d2, 3.05 s | 5 | 4 |
| Fixed +300 ms | 5 | 4 |
| Longer rails d3, 3.15 s | 5 | 4 |
| d2, 3.50 s | 5 | 1 |
| d2, 3.85 s | 5 | 0 |

At nominal drive the last two lost wheel support at 3.49 s. The
delivered brakes occurred at 3.535 and 3.885 s. The desk reports this
evidence **after** selecting a proposal. It cannot use this table to
pick an alternate.

## A camera on the retry

The [d2 rule](BRAKE_PLAN.md) observes the axle midpoint at 8 Hz. Using
the first sample at 470 mm or farther, it allows 125 ms processing time
and rounds up to a 50 ms slot. It can fire at 12 discrete times. It
has no post-trigger state input. A separate optical observation is
required on every retry. The earlier first-clip policy did not have it.

| Fresh settings | 3.05 s | 3.35 s | 3.50 s | 3.85 s | Camera | Paired change from 3.05 s |
|---|---:|---:|---:|---:|---:|---|
| Reduced short decks, 48 | 13 | 12 | 12 | 6 | **38** | +52.08 points [37.50, 66.67] |
| Full stock model, 12 | 9 | 4 | 2 | 0 | **12** | +25 points [0, 50] |
| [Online RGB](ONLINE_PLAN.md), 16 | 11 | — | — | — | **16** | +31.25 points [12.50, 56.25] |

The first two rows used decoded prefixes followed by a fresh simulation
of the chosen branch from GO. All 67 prefixes, including the older
diagnostics, matched through the decision sample. Five new short-deck
timeouts failed. None of the 68 reduced half-step rechecks changed.
Two incomplete full simulations of long timers count as failures.
Do not combine the rows. They have different models, observation budgets
and support tests.

The last row delivered one rendered RGB frame at a time to an isolated
process as the multibody simulation stepped. The sensor got calibration
and pixels. The harness alone could update the unissued brake. The 17
earlier trials replayed. Masking frame 3 blocked the trigger. Of 16 fresh
pairs five improved and none regressed. The two-sided exact paired sign
test is 0.0625, a reminder of how little data there is. The
[3.85 s film](timer-SIM.mp4) and [nominal camera film](nominal-SIM.mp4)
illustrate a separate stop comparison. The registered comparator was
3.05 s. Idealized marked images and fixed simulated latency leave
physical reliability open.

## New full-model starts with changing conditions

In [a further paired trial](LANDMARK.md), two new raised layouts and
four new ramp settings produced 64 initial failures among 128 starts.
On the same restarts, an unchanged 3.05 s timer rescued 29. Taking
a timer from the failed film rescued 50. Observing the same landmark
on the retry rescued 54. No replacement was permitted. Four gains
and no losses give a paired interval from 0.00 to 14.09 percentage
points versus the first film. Every outstanding live failure hit the
2.85 s lower time bound.

## Time, measurements and unmarked video

On [six further held-out ramps](WINDOW.md), allowing a separately
qualified 2.75 s brake rescued 64 of 76 failures with live feedback.
A rule fitted on the earlier experiment requested a second measurement
25 times and rescued 61. The same change in drive explained all three
losses at one setting. No additional robot was built.

[Two clicks on an unmarked video](UNMARKED.md) can measure displacement
and pitch for review. In four physical gallery clips, only four of ten
visible manual checkpoints were recovered automatically. These traces
are never used as a calibrated motor input.

## Trial accounting and what remains unknown

A success on the stress courses requires crossing with the rear beyond
the crest and five seconds of support, according to that model. The
official qualification measures a different endpoint. A rescue is a
failed first attempt followed by a credited success. Initial successes,
abstentions and unreadable films stay in the assigned set. The primary
clock allows a single retry. The comparison is on identical first inputs
within each cohort. The custom-course studies use the same parts bin,
40-piece and 400 g limits, no prints, the same deterministic compiler and
zero extra model calls. The [clock fix](TICKS.md) resolved an upstream
10 ms timestamp discrepancy without looking at any new retry result.

Charge 0.8 units per assembly and 0.2 per attempt. Count a four-wheel
exchange as a complete extra assembly even if 27 pieces are reused.
A retry on unchanged hardware costs one attempt. Unsuccessful assemblies
equal assemblies used minus tasks solved. An extra build can rescue one
case while leaving one unsuccessful assembly. A timing rescue leaves
none. The proxy omits operator time, camera purchase, calibration,
compute and checks against stock Ramp 1. Fixed menus share all reference
checks. For the timing edits, count requests and rejected schedules
separately. Identical qualifications may be cached. These are equal
opportunity limits, not identical realized resource use or measured prices.

The reported two-sided percentile intervals use 4,096 paired resamples
of complete settings, keeping all layouts and repeats in the same block.
They describe these generated settings conditional on models, parameter
ranges and controller. They do not account for model error or selection
among many secondary comparisons.

The [earlier matched coding comparison](../archive-coder/README.md)
uses Qwen3 with a common first choice. On the same 40 ordered historical
cases the fitted policy solved 36, direct feedback 35, upstream control
37 and a simpler hint 39. These are order replays of eight tasks,
not fresh model draws on 40 robots. The new tests above isolate the
repair layer. No claim is made that a new live coding agent beat
unmodified RoboBuilder on real hardware.

The [physical trial audit](../trials/README.md) found nine recordings
of three reserved designs in the early collection. The complete use of
these or related observations in upstream calibration is unknown.
Neither absence from a list nor a new simulation establishes physical
independence. On different physical builds the [shared discrepancy
correction](../RESULTS.md#does-an-error-predict-a-failure-on-a-different-build)
had a mean squared forecast error change of −0.0010 with an interval
crossing zero. It was not promoted. Each historical video applies only
to its own robot and motor schedule. See the [remaining physical tests](../../docs/transfer.md).

## Reproduction and separation of information

Use a full Git clone, Python 3.12 and the [runtime instructions](../../docs/reproduce.md).
The compact path needs NumPy, imageio-ffmpeg and C++17. Use Node 22 or
later for `--node`. Run all commands at the repository root. Choose fresh
destination folders. The standard replay performs no hardware actuation,
external requests or model inference.

```sh
python checks/pin.py
python -m checks.motion.replay --scores-only --out out/quick
python -m checks.motion.replay --node --all-films --out out/everything
python -m checks.motion.distribution
```

- The first replay rejoins the evidence, checks chronological order and
  matches the [expected CSV and JSON digests](expected.json). Read
  `attempts.csv`, `scores.json`, `braking.json`, `streaming.json` and
  `verified.json` in the output. The downloadable study ZIP contains the
  four data files. Do not give them to a controller.
- The longer replay also refits the development bandwidths, reconstructs
  the menus, checks design identities and gates, regenerates 1,716
  distinct first-attempt recordings from stored poses, and checks
  JavaScript decisions against Python. The alternate part-contact replays
  reuse the same assignments. The optional `--no-history` skips ancestry
  on a shallow checkout and weakens the audit.
- [Distribution verification](../../checks/motion/distribution.py)
  inspects the actual published ZIP members, rebuilds their public inputs,
  decodes the six films, verifies the proposed and original files, tests
  all five dry brake examples and enforces the published inventory of
  files and hashes. Regenerate with `--build out/new-release`.
- The offline page imports first clips, known designs, a development
  forecast bank, nominal drawings and stock checks. The JS policy
  receives the anonymous problem and marker values. The page separately
  displays completed stop audits and aggregate lab comparisons. These
  do not rank candidates. In the scored tests, isolated clients have no
  path to the grade files. The harness can use the first verdict only to
  decide whether the paid retry is needed.

### Deposits before scoring

[The history check](../../checks/motion/replay.py) verifies ancestry,
exact proposal bytes, unchanged decision code and absence of the
corresponding grade path at deposit. Git chronology documents what was
committed. It cannot establish what every researcher previously knew.

| Comparison | Reservation or fixed policy | Choices committed | Grade committed |
|---|---|---|---|
| F104, R104, M112 | `d30f715`, model `0b24e2c` | `e9d3947` | `2f6d87e`, open edits `d8e822e` |
| Short-deck retrospective | `0b24e2c` | `0b24e2c` | New timing edits `bfc00c4` |
| Part-contact sensitivity | `38cfe83` | `41d4604` | `c5c8930` |
| M-drive wheel study | `d99e7bc`, model `0b5d46b` | `d565d10` | `bfc00c4` |
| Short L drives | `953bd4b` | `45f168a` | `0ce10ba` |
| K88 and K96 cameras | `c27e13f`, model `953bd4b` | `3f8ffd4` | `1467b8b` |
| Brake prefixes | `1d069a1` | `e262b70` | `78b4968` |
| Online feedback | `2f3f97e` | During stepping | `49710fe` |

For fresh simulation use the pinned Linux dependencies, FFmpeg and the
steps in [motion.yml](../../.github/workflows/motion.yml). The historical
data stay in place. For example, the following commands regenerate C++
forecasts and run the stock full-model stop test and camera callback.
They are additional computation beyond replay. The stock simulator
source is unchanged. The new harness adds a camera and post-goal
recording, and applies the declared perturbations.

```sh
python -m checks.motion.forecasts --out out/new-forecasts
MUJOCO_GL=disable python -m checks.motion.full_hold --simulate --out out/new-hold
MUJOCO_GL=glfw LIBGL_ALWAYS_SOFTWARE=1 xvfb-run -a \
  python -m checks.motion.online grade --out out/new-online
```

The original online harness is pinned through its grade. A later
experiment added selection of an optical reader in two constructors.
The replay checks both versions, unchanged computation outside the
constructors, the two original controller files and both original films.
