# Would a motor edit alone have saved Rope 1?

[Download the offline investigation](https://github.com/nazeeh111/RoboBuilder/raw/main/study/cause/Investigation.zip) · [Plan](PLAN.md) · [Input and output identities](designs.csv) · [Detailed results](results.json)

**The available film cannot tell us.** Open `index.html` and switch
between the cord model and the motor and axle model. Both reproduce
the recorded crossing counts. For the same unbuilt motor-only edit,
one predicts three failures, the other three crossings. Changing the
motor on the strength of that fit would be a guess.

The [original file](../../reference_results/designs/sonnet-5.5/rope_L1/cross.json)
failed on all three recorded tries. The [authors' redesign](../../examples/rope-retest.json)
crossed on all three. It changed the mechanism and the entire motor
program. The released simulator predicts success for both. The plain
replay times are 5.639 s and 5.099 s. The [six individual trials](../trials/README.md)
belong only to their exact files. The unnumbered gallery clip is a
separate view. The original uses three chain loops and is outside
today's two-loop limit.

## What the camera can establish

The original simulated camera follows the robot. The public field
camera has a different viewpoint. For a coarse comparison we track the
midpoint of two visible drum features along the horizontal axis,
relative to their initial spacing. The simulated traces use the two
axle centres in world space. Each view has its own scale. The physical
start signal is unknown. Subtracting the curves point by point would
overstate what we know.

Two [fixed readers](../motion/LOCATE.md) shared the same initial
clicks. They supplied an agreed pair within four pixels at 66 of
84 samples. The last 18 are missing. With an allowance of two pixels
on each coordinate, the largest upper bound on the *observed samples*
is 0.6501 spacings. Even that exceeds the predeclared half-spacing
criterion. No bound covers the missing segment or motion between
samples. The complete result stays **inconclusive**.

The released plain simulation travels as far as 7.25 spacings in
its first 66 samples. Even the least mobile plain alternative reaches
4.68. These partial windows are descriptive. The [original-only
selection](nomination.json) uses the three full simulated windows,
including the lateral and delayed cases. Four changes can reproduce
three simulated failures for the original. None keeps travel within
half a spacing. The predeclared fallback chooses the 0.60 motor scale
as a stress test. Its worst simulated travel is 5.85 spacings. These
multipliers are hypothetical. They do not identify battery voltage,
material properties or physical friction.

## Exchange one thing at a time in simulation

The original command uses level 6 until a 7.30 s brake. The redesign
uses level 7 until 16.00 s. We exchanged only `motor_program` and
retained the body's own course rules. No hybrid gets a physical label.
Each cell below counts simulated crossings out of three conditions,
the original setup, a 1 mm offset, and commands after launch delayed by
50 ms. The three checks perturb a single solver.

| Model assumption | Both original | Program only | Body only | Both revised |
|---|---:|---:|---:|---:|
| Released | 3 | 3 | 3 | 3 |
| Motor scale 0.80 | 0 | 3 | 0 | 3 |
| Twice axle friction | 3 | 3 | 2 | 3 |
| Cord tension 0.60 | 0 | 0 | 1 | 3 |
| Motor scale 0.60 | 0 | 3 | 0 | 2 of 2 known |
| Four times axle friction | 3 | 3 | 0 | 3 |
| Motor scale 0.80 and twice axle friction | 0 | 3 | 0 | 3 |
| **Recorded physical crossings** | **0 / 3** | **Unknown** | **Unknown** | **3 / 3** |

We chose the contrasting pair for display after scoring. The selection
function never sees the redesign or swapped results. Tests reproduce
its choice with all three columns removed.

Of the [84 initial trajectories](rope-grid.json), ten reached the
300 s elapsed-time limit. We allowed 1,500 s for those same cases.
[Nine](reruns.json) finished with every one of the 84 sampled times
and both axle coordinates unchanged. This checks the recorded prefix
only. The [first attempt](https://github.com/nazeeh111/RoboBuilder/actions/runs/53161997022/job/164624438127)
on the plain 0.60 redesign reported 14.61 s and failed the exact
prefix check before exporting the samples. A [diagnostic replay](https://github.com/nazeeh111/RoboBuilder/actions/runs/53164064726)
reported 14.55 s with a matching prefix. We preserve the earlier
mismatch and leave the primary entry unknown. There were 84 original
executions and 11 additional executions, including the aborted check.

## What happened on 23 other designs?

We froze the original-only choice before running [the comparison](separate.json)
on Bridge, Bumps, Seesaw and Steps. These are the existing reserved
obstacle groups. Each of the 23 unprinted designs has an exact byte
match and a numbered trial zero. Twelve crossed on that attempt. No
known early duplicate is present. The [overlap audit](../trials/README.md#prior-exposure)
found nine duplicated recordings in the wider reserved set. The authors'
exact fitting list is unknown. These are separate hardware observations
for testing the probe. They are public and have been seen in earlier
analyses.

Both models got the same files, rules, equipment and solver budget.
One released-model prediction for `seesaw-l2-sonnet` hit the wall
clock. It receives no grade. This leaves 22 comparable cases, including
11 recorded crossings. The other model's prediction on the omitted case
was correct. Below, a false pass means predicting a crossing for a robot
that failed its first recorded attempt.

| First-trial predictions on the same 22 designs | Correct | False passes / predicted passes | Missed / observed crossings |
|---|---:|---:|---:|
| Released simulator | 10 | 11 / 21 | 1 / 11 |
| Motor scale 0.60 | 12 | 0 / 1 | 10 / 11 |

The probe removed 11 false passes and lost nine correct crossings.
It predicted only one pass on the common sample. The change in accuracy
was +9.09 percentage points. The descriptive 95% interval runs from
−35.29 to +59.09 points, taking all 256 ordered resamples of four
whole obstacle groups. Excluding Steps after scoring reverses the
difference from +2 to −3 correct predictions. The viewer lets you
leave out each group without changing the primary table.

| Group | Paired | Recorded crossings | Correct with released model | Correct with probe |
|---|---:|---:|---:|---:|
| Bridge | 7 | 4 | 4 | 3 |
| Bumps | 5 | 3 | 2 | 2 |
| Seesaw | 4 | 3 | 3 | 1 |
| Steps | 6 | 1 | 1 | 6 |

Using every available prediction, the probe scored 13 of 23. The
released model has 10 known correct predictions and one unknown.
The range of differences over all 23 is +8.70 to +13.04 points
depending on that one unknown. This is a missing-result bound,
separate from the group interval.

### Longer paired check

The fifth seesaw pair received a [separate check](LIMITS.md) with
1,500 s available per model. [Both predicted the recorded pass](long.json).
The released simulation reached the goal at 5.799 s on this repeat.
Its earlier run still had no goal at 17.5 s of simulated time.
The motor probe reached the goal at 9.42 s on both tries, with
different termination times. A repeat can take a different path.
The earlier results stay in place.

Using both fresh predictions for just this pair and both original
predictions for the others gives 11 correct out of 23 for the released
model and 13 for the probe. The change is +8.70 points with a descriptive
95% interval from −30.00 to +56.52. The [sensitivity table](sensitivity.json)
retains the same 11 versus zero false passes and one versus ten missed
crossings. Reproduce it with `python -m checks.motion.cause_limit_report`.
The [manual workflow](../../.github/workflows/limits.yml) selects cases
only by their numerical cutoff and runs both predictions. The 46
primary predictions and two additional runs are separate from the
rope grid.

## Decision and next measurement

Keep the published simulator parameters and withhold a new build.
Request synchronized evidence on a rule-compliant setup. Mark the
motor shaft, driven drum and a fixed point on the course in the same
view. Align the command receipt and camera clock. Record cord sag,
roller contact and chassis motion under load. A stationary shaft calls
for checking the command path and binding. A turning shaft with a
stationary drum calls for inspecting the transmission. A rotating drum
with little travel calls for checking contact and slip. The current
footage cannot distinguish those cases.

No robot was operated. The alternatives here cannot establish the
effect of a new mechanism, program or simulator correction in the
field. See the [remaining tests](../../docs/transfer.md).

## Reproduce

Use the [checkout instructions](../../docs/reproduce.md). For the first
command the stored readings suffice. The other two fetch the authors'
pinned gallery into a fresh local directory and check the actual decoded
pixels against [the deposited readings](launch.json). They need FFmpeg
and Node. The resulting web pages run offline. No source film or frame
is redistributed.

```sh
python -m forge investigate --out out/Inquiry --zip out/Inquiry.zip
python -m forge replay --gallery out/gallery --out out/rope-replay.json
python -m forge investigate --gallery out/gallery --out out/Remeasured
cmp out/Inquiry/results.json out/Remeasured/results.json
cmp out/Inquiry/designs.csv out/Remeasured/designs.csv
cmp out/Inquiry/sensitivity.json out/Remeasured/sensitivity.json
python -m unittest -v checks.test_cause
```

The [read-only acquisition workflow](../../.github/workflows/cause.yml)
runs fresh MuJoCo 3.12.0 on Linux. To run one grid row and the frozen
independent nomination on one group use the commands below. They print
numerical records and hashes. They do not edit the published tables.

```sh
export OPENBLAS_NUM_THREADS=1 MUJOCO_GL=disable
python -u -m checks.motion.cause_probe --model cord60
python -u -m checks.motion.cause_probe --bench bridge
CSIM_WALL_S=1500 python -u -m checks.motion.cause_recover --job power60
```

The [plan and selector](https://github.com/nazeeh111/RoboBuilder/commit/3c902b2)
preceded the acquisition code (`27eb5ec`). We recorded the original
image sequence (`f57f54b`), then fixed the [nomination](nomination.json),
[separate assignments](separate-inputs.json) and original grid at
`eb8087c`. The timeout rule was committed at `dfae229`. After a mismatch,
`ef840b8` kept the extra numerical evidence available for inspection.
The [numerical cutoff plan](LIMITS.md) at `34b7d73` preceded
the original comparison table (`d73cea1`). Both follow-up predictions
are stored at `b18aeee`. This history establishes deposit order. Past exposure
to the public outcomes and to the upstream simulator's training data
remains possible. [Source and reuse terms](../../NOTICE.md)
